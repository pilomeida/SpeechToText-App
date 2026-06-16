import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from session import Clip, DumpSession, CallSession, DumpState, CallState
from datetime import datetime


def test_clip_defaults():
    clip = Clip(index=1, start_time=datetime.now(), audio_path=Path('/tmp/x.wav'))
    assert clip.status == 'pending'
    assert clip.transcript == ''
    assert clip.duration_s == 0.0


def test_dump_session_starts_idle():
    s = DumpSession()
    assert s.state == DumpState.IDLE
    assert s.clips == []


def test_call_session_starts_idle():
    s = CallSession()
    assert s.state == CallState.IDLE
    assert s.audio_path is None
