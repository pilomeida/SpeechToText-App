#!/usr/bin/env python3
"""
Transcription script that runs on the VPS.
Called by the laptop via SSH:
  python3 vps_transcribe.py call /tmp/stt_audio/call_xyz.wav
  python3 vps_transcribe.py dump /tmp/stt_audio/dump_xyz.wav

Reads HF_TOKEN from ~/stt/.env
Prints JSON result to stdout.
"""
import json
import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
load_dotenv(Path.home() / 'stt' / '.env')

# Redirect all library logging to stderr so stdout is clean JSON only
logging.basicConfig(stream=sys.stderr, force=True)

import whisperx

HF_TOKEN = os.environ.get('HF_TOKEN', '')
DEVICE = 'cpu'
COMPUTE_TYPE = 'int8'
MODEL_NAME = 'medium'
BATCH_SIZE = 4  # keeps peak RSS under ~2 GB on 3.7 GB VPS


def transcribe_call(audio_path: Path) -> dict:
    model = whisperx.load_model(MODEL_NAME, DEVICE, compute_type=COMPUTE_TYPE)
    audio = whisperx.load_audio(str(audio_path))
    result = model.transcribe(audio, batch_size=BATCH_SIZE)
    language = result['language']

    model_a, metadata = whisperx.load_align_model(language_code=language, device=DEVICE)
    aligned = whisperx.align(
        result['segments'], model_a, metadata, audio, DEVICE,
        return_char_alignments=False,
    )
    try:
        diarize_model = whisperx.diarize.DiarizationPipeline(token=HF_TOKEN, device=DEVICE)
        diarize_segments = diarize_model(audio)
        final = whisperx.assign_word_speakers(diarize_segments, aligned)
        return {'segments': final['segments'], 'language': language}
    except Exception:
        return {'segments': aligned['segments'], 'language': language}


def transcribe_dump(audio_path: Path) -> dict:
    model = whisperx.load_model(MODEL_NAME, DEVICE, compute_type=COMPUTE_TYPE)
    audio = whisperx.load_audio(str(audio_path))
    result = model.transcribe(audio, batch_size=BATCH_SIZE)
    text = ' '.join(seg['text'].strip() for seg in result['segments'] if seg['text'].strip())
    return {'text': text, 'language': result['language']}


if __name__ == '__main__':
    if len(sys.argv) < 3:
        print(json.dumps({'error': 'Usage: vps_transcribe.py <call|dump> <audio_path>'}))
        sys.exit(1)

    mode = sys.argv[1]
    path = Path(sys.argv[2])

    if not path.exists():
        print(json.dumps({'error': f'Audio file not found: {path}'}))
        sys.exit(1)

    try:
        if mode == 'call':
            print(json.dumps(transcribe_call(path)))
        elif mode == 'dump':
            print(json.dumps(transcribe_dump(path)))
        else:
            print(json.dumps({'error': f'Unknown mode: {mode}'}))
            sys.exit(1)
    except Exception as e:
        print(json.dumps({'error': str(e)}), file=sys.stderr)
        sys.exit(1)
