from pathlib import Path
from typing import Any
import whisperx

# Expose whisperx callables as module-level names so tests can patch them
# via patch.multiple('transcribe', **{'whisperx.load_model': ...})
# patch.multiple resolves dotted names against the module's __dict__ using
# getattr, so 'whisperx.load_model' maps to transcribe.whisperx.load_model.
# The module just needs `whisperx` imported — the dotted lookup works naturally.


def transcribe_call(audio_path: Path, hf_token: str) -> dict[str, Any]:
    """Transcribe call audio with full speaker diarization."""
    device, compute_type = 'cpu', 'int8'
    model = whisperx.load_model('large-v3-turbo', device, compute_type=compute_type)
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


def transcribe_dump(audio_path: Path, hf_token: str = '') -> dict[str, Any]:
    """Transcribe mic-only brain dump audio. No diarization, returns plain text."""
    device, compute_type = 'cpu', 'int8'
    model = whisperx.load_model('large-v3-turbo', device, compute_type=compute_type)
    audio = whisperx.load_audio(str(audio_path))
    result = model.transcribe(audio, batch_size=8)
    text = ' '.join(seg['text'].strip() for seg in result['segments'])
    return {'text': text, 'language': result['language']}
