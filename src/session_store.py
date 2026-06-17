from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable, Optional

SESSION_RETENTION_DAYS = 90


@dataclass
class SavedSession:
    name: str
    path: Optional[Path]
    folder: Path
    status: str          # 'in_progress' | 'done' | 'error'
    added_at: datetime = field(default_factory=datetime.now)
    on_retry: Optional[Callable] = field(default=None, compare=False, repr=False)


class SessionStore:
    def __init__(self):
        self._sessions: list[SavedSession] = []
        self._listeners: list[Callable] = []

    def load_from_dir(self, directory: Path) -> None:
        if not directory.exists():
            return
        cutoff = datetime.now() - timedelta(days=SESSION_RETENTION_DAYS)
        files = sorted(
            directory.glob('*.md'),
            key=lambda f: f.stat().st_mtime,
            reverse=True,
        )
        existing_paths = {s.path for s in self._sessions}
        for f in files:
            if f in existing_paths:
                continue
            added_at = datetime.fromtimestamp(f.stat().st_mtime)
            if added_at < cutoff:
                continue
            self._sessions.append(SavedSession(
                name=f.stem,
                path=f,
                folder=f.parent,
                status='done',
                added_at=added_at,
            ))
        self._sort()
        self._notify()

    def add_pending(self, filename: str, folder: Path) -> SavedSession:
        name = Path(filename).stem
        entry = SavedSession(name=name, path=None, folder=folder, status='in_progress')
        self._sessions.insert(0, entry)
        self._notify()
        return entry

    def mark_done(self, entry: SavedSession, path: Path) -> None:
        entry.path = path
        entry.name = path.stem
        entry.folder = path.parent
        entry.status = 'done'
        self._sort()
        self._notify()

    def mark_error(self, entry: SavedSession) -> None:
        entry.status = 'error'
        self._notify()

    def revert_to_pending(self, entry: SavedSession) -> None:
        entry.status = 'in_progress'
        entry.on_retry = None
        self._notify()

    def remove(self, entry: SavedSession) -> None:
        if entry in self._sessions:
            self._sessions.remove(entry)
            self._notify()

    def add_listener(self, callback: Callable) -> None:
        self._listeners.append(callback)

    def _sort(self) -> None:
        self._sessions.sort(key=lambda s: s.added_at, reverse=True)

    def _notify(self) -> None:
        for listener in self._listeners:
            listener(self._sessions)

    @property
    def sessions(self) -> list[SavedSession]:
        return list(self._sessions)
