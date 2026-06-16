import json
import subprocess
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent / '.env')

import whisperx

VPS_HOST = os.environ.get('VPS_HOST', '')
VPS_USER = os.environ.get('VPS_USER', 'root')
VPS_SCRIPT = os.environ.get('VPS_SCRIPT', '/root/stt/vps_transcribe.py')
VPS_AUDIO_DIR = os.environ.get('VPS_AUDIO_DIR', '/tmp/stt_audio')


def transcribe_call(audio_path: Path, hf_token: str) -> dict[str, Any]:
    if VPS_HOST:
        return _remote_transcribe(audio_path, 'call')
    return _local_transcribe_call(audio_path, hf_token)


def transcribe_dump(audio_path: Path) -> dict[str, Any]:
    if VPS_HOST:
        return _remote_transcribe(audio_path, 'dump')
    return _local_transcribe_dump(audio_path)


def _remote_transcribe(audio_path: Path, mode: str) -> dict[str, Any]:
    target = f'{VPS_USER}@{VPS_HOST}'
    remote_path = f'{VPS_AUDIO_DIR}/{audio_path.name}'

    subprocess.run(
        ['ssh', target, f'mkdir -p {VPS_AUDIO_DIR}'],
        check=True, timeout=15,
    )
    subprocess.run(
        ['rsync', '-az', str(audio_path), f'{target}:{remote_path}'],
        check=True,
    )
    result = subprocess.run(
        ['ssh', target, f'python3 {VPS_SCRIPT} {mode} {remote_path}'],
        capture_output=True, text=True, check=True,
    )
    subprocess.run(
        ['ssh', target, f'rm -f {remote_path}'],
        check=False,
    )
    return json.loads(result.stdout)


def _local_transcribe_call(audio_path: Path, hf_token: str) -> dict[str, Any]:
    device, compute_type = 'cpu', 'int8'
    model = whisperx.load_model('small', device, compute_type=compute_type)
    audio = whisperx.load_audio(str(audio_path))
    result = model.transcribe(audio, batch_size=8)
    language = result['language']

    model_a, metadata = whisperx.load_align_model(language_code=language, device=device)
    aligned = whisperx.align(
        result['segments'], model_a, metadata, audio, device,
        return_char_alignments=False,
    )
    diarize_model = whisperx.DiarizationPipeline(use_auth_token=hf_token, device=device)
    diarize_segments = diarize_model(audio)
    final = whisperx.assign_word_speakers(diarize_segments, aligned)

    return {'segments': final['segments'], 'language': language}


def _local_transcribe_dump(audio_path: Path) -> dict[str, Any]:
    device, compute_type = 'cpu', 'int8'
    model = whisperx.load_model('small', device, compute_type=compute_type)
    audio = whisperx.load_audio(str(audio_path))
    result = model.transcribe(audio, batch_size=8)
    text = ' '.join(seg['text'].strip() for seg in result['segments'] if seg['text'].strip())
    return {'text': text, 'language': result['language']}
