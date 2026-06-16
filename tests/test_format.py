import sys
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from format import seconds_to_timestamp, format_call_transcript, format_dump_session, output_path
from session import Clip


def test_seconds_to_timestamp():
    assert seconds_to_timestamp(0) == '00:00:00'
    assert seconds_to_timestamp(65) == '00:01:05'
    assert seconds_to_timestamp(3661) == '01:01:01'


def test_call_transcript_header():
    segs = [{'start': 0.5, 'end': 2.0, 'text': 'Hello', 'speaker': 'SPEAKER_00'}]
    dt = datetime(2026, 6, 16, 14, 30)
    result = format_call_transcript(segs, dt, 'en')
    assert '# Transcript' in result
    assert 'Date: 2026-06-16' in result
    assert 'Language: en' in result


def test_call_transcript_speaker_labels():
    segs = [
        {'start': 0.5, 'end': 2.0, 'text': 'Hello', 'speaker': 'SPEAKER_00'},
        {'start': 2.1, 'end': 4.0, 'text': 'Hi there', 'speaker': 'SPEAKER_01'},
    ]
    dt = datetime(2026, 6, 16, 14, 30)
    result = format_call_transcript(segs, dt, 'en')
    assert '[Speaker 0]: Hello' in result
    assert '[Speaker 1]: Hi there' in result


def test_call_transcript_skips_empty():
    segs = [
        {'start': 0.0, 'end': 1.0, 'text': '   ', 'speaker': 'SPEAKER_00'},
        {'start': 1.0, 'end': 2.0, 'text': 'Real', 'speaker': 'SPEAKER_00'},
    ]
    dt = datetime(2026, 6, 16, 14, 30)
    result = format_call_transcript(segs, dt, 'en')
    assert result.count('[Speaker') == 1


def test_dump_session_structure():
    dt = datetime(2026, 6, 16, 10, 15)
    clips = [
        Clip(index=1, start_time=datetime(2026, 6, 16, 10, 15),
             audio_path=Path('/tmp/a.wav'), duration_s=34, transcript='First thought.', status='done'),
        Clip(index=2, start_time=datetime(2026, 6, 16, 10, 52),
             audio_path=Path('/tmp/b.wav'), duration_s=72, transcript='Second thought.', status='done'),
    ]
    result = format_dump_session(clips, dt)
    assert '# Brain Dump' in result
    assert 'Clips: 2' in result
    assert '## Clip 1' in result
    assert '## Clip 2' in result
    assert 'First thought.' in result
    assert 'Second thought.' in result


def test_output_path_transcript():
    dt = datetime(2026, 6, 16, 14, 30)
    p = output_path(dt, 'transcript', Path('/tmp'))
    assert p.name == '2026-06-16_1430_transcript.md'


def test_output_path_braindump():
    dt = datetime(2026, 6, 16, 10, 15)
    p = output_path(dt, 'braindump', Path('/tmp'))
    assert p.name == '2026-06-16_1015_braindump.md'
