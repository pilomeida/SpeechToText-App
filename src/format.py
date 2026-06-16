from datetime import datetime
from pathlib import Path
from typing import Any


def seconds_to_timestamp(seconds: float) -> str:
    total = int(seconds)
    h, remainder = divmod(total, 3600)
    m, s = divmod(remainder, 60)
    return f'{h:02d}:{m:02d}:{s:02d}'


def format_call_transcript(
    segments: list[dict[str, Any]],
    start_dt: datetime,
    language: str,
) -> str:
    duration_s = max((seg.get('end', 0) for seg in segments), default=0)
    duration_min = int(duration_s // 60)
    header = (
        f'# Transcript\n'
        f'Date: {start_dt.strftime("%Y-%m-%d")} | '
        f'Start: {start_dt.strftime("%H:%M")} | '
        f'Duration: {duration_min}m | '
        f'Language: {language}\n\n'
    )
    lines = []
    for seg in segments:
        text = seg.get('text', '').strip()
        if not text:
            continue
        ts = seconds_to_timestamp(seg.get('start', 0))
        speaker_raw = seg.get('speaker', 'Speaker ?')
        if speaker_raw.startswith('SPEAKER_'):
            speaker_num = int(speaker_raw.replace('SPEAKER_', ''))
            speaker = f'Speaker {speaker_num}'
        else:
            speaker = speaker_raw
        lines.append(f'[{ts}] [{speaker}]: {text}')
    return header + '\n'.join(lines) + '\n'


def format_dump_session(clips: list, start_dt: datetime) -> str:
    header = (
        f'# Brain Dump\n'
        f'Date: {start_dt.strftime("%Y-%m-%d")} | '
        f'Start: {start_dt.strftime("%H:%M")} | '
        f'Clips: {len(clips)}\n'
    )
    sections = []
    for clip in clips:
        clip_start = clip.start_time.strftime('%H:%M')
        m, s = divmod(int(clip.duration_s), 60)
        sections.append(
            f'\n---\n'
            f'## Clip {clip.index} — {clip_start} ({m:02d}:{s:02d})\n'
            f'{clip.transcript}\n'
        )
    return header + ''.join(sections)


def output_path(start_dt: datetime, kind: str, output_dir: Path) -> Path:
    filename = start_dt.strftime('%Y-%m-%d_%H%M') + f'_{kind}.md'
    return output_dir / filename
