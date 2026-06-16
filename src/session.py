from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto
from pathlib import Path


class DumpState(Enum):
    IDLE = auto()
    RECORDING = auto()
    PAUSED = auto()
    KEEP_DISCARD = auto()


class CallState(Enum):
    IDLE = auto()
    RECORDING = auto()
    TRANSCRIBING = auto()
    DONE = auto()


@dataclass
class Clip:
    index: int
    start_time: datetime
    audio_path: Path
    duration_s: float = 0.0
    transcript: str = ''
    status: str = 'pending'   # 'pending' | 'transcribing' | 'done' | 'error'


@dataclass
class DumpSession:
    start_time: datetime = field(default_factory=datetime.now)
    clips: list = field(default_factory=list)          # list[Clip]
    state: DumpState = DumpState.IDLE
    current_proc: object = None                         # subprocess.Popen | None
    current_clip_start: object = None                   # datetime | None
    current_audio_path: object = None                   # Path | None
    last_duration_s: float = 0.0


@dataclass
class CallSession:
    start_time: object = None                           # datetime | None
    audio_path: object = None                           # Path | None
    state: CallState = CallState.IDLE
    proc: object = None                                 # subprocess.Popen | None
    output_path: object = None                          # Path | None
