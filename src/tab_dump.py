import os
import subprocess
import tempfile
import threading
import time
import tkinter as tk
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from send2trash import send2trash

load_dotenv(Path(__file__).parent.parent / '.env')

from audio import start_dump_recording, stop_recording, pause_recording, resume_recording
from format import format_dump_session, output_path
from notify import notify
from session import Clip, DumpSession, DumpState
from transcribe import transcribe_dump

TRANSCRIPTS_DIR = Path.home() / 'Desktop/Claude_Corner/transcripts'


class DumpTab(tk.Frame):
    def __init__(self, parent, tray):
        super().__init__(parent, padx=12, pady=12)
        self._tray = tray
        self._session = DumpSession()
        self._timer_start: float = 0.0
        self._output_folder: Path | None = None
        self._build_ui()

    def _build_ui(self):
        tk.Label(self, text='Clips', anchor='w').pack(fill='x')
        self._clip_list = tk.Listbox(self, width=44, height=7, selectmode='none')
        self._clip_list.pack(fill='both', expand=True, pady=(2, 8))

        self._status_var = tk.StringVar(value='Ready — press Record to start a clip.')
        tk.Label(self, textvariable=self._status_var, anchor='w').pack(fill='x')

        btn_row = tk.Frame(self)
        btn_row.pack(pady=6)

        self._btn = {
            'record': tk.Button(btn_row, text='● Record', width=10, command=self._start),
            'pause':  tk.Button(btn_row, text='⏸ Pause',  width=10, command=self._pause,   state='disabled'),
            'resume': tk.Button(btn_row, text='▶ Resume', width=10, command=self._resume,  state='disabled'),
            'stop':   tk.Button(btn_row, text='■ Stop',   width=10, command=self._stop,    state='disabled'),
            'keep':   tk.Button(btn_row, text='✓ Keep',   width=10, command=self._keep,    state='disabled'),
            'discard':tk.Button(btn_row, text='✗ Discard',width=10, command=self._discard, state='disabled'),
        }
        for i, btn in enumerate(self._btn.values()):
            btn.grid(row=0, column=i, padx=2)

        save_row = tk.Frame(self)
        save_row.pack(pady=4)
        self._btn_save = tk.Button(save_row, text='Save Session', width=18,
                                   command=self._save, state='disabled')
        self._btn_save.pack(side='left', padx=4)
        self._btn_new = tk.Button(save_row, text='New Session', width=14,
                                  command=self._new_session, state='disabled')
        self._btn_new.pack(side='left', padx=4)

        self._link_var = tk.StringVar(value='')
        link = tk.Label(self, textvariable=self._link_var, fg='#0066cc', cursor='hand2', anchor='w')
        link.pack(fill='x')
        link.bind('<Button-1>', lambda _: self._open_folder())

    def _apply_state(self):
        s = self._session.state
        has_clips = bool(self._session.clips)
        self._btn['record'].config( state='normal'    if s == DumpState.IDLE         else 'disabled')
        self._btn['pause'].config(  state='normal'    if s == DumpState.RECORDING    else 'disabled')
        self._btn['resume'].config( state='normal'    if s == DumpState.PAUSED       else 'disabled')
        self._btn['stop'].config(   state='normal'    if s in (DumpState.RECORDING, DumpState.PAUSED) else 'disabled')
        self._btn['keep'].config(   state='normal'    if s == DumpState.KEEP_DISCARD else 'disabled')
        self._btn['discard'].config(state='normal'    if s == DumpState.KEEP_DISCARD else 'disabled')
        self._btn_save.config(      state='normal'    if (s == DumpState.IDLE and has_clips) else 'disabled')
        self._btn_new.config(       state='disabled')

    def _start(self):
        fd, tmp = tempfile.mkstemp(suffix='.wav', prefix='dump_')
        os.close(fd)
        audio_path = Path(tmp)
        self._session.current_audio_path = audio_path
        self._session.current_clip_start = datetime.now()
        self._session.current_proc = start_dump_recording(audio_path)
        self._tray.show()
        self._session.state = DumpState.RECORDING
        self._apply_state()
        self._timer_start = time.monotonic()
        self._tick()

    def _tick(self):
        if self._session.state in (DumpState.RECORDING, DumpState.PAUSED):
            elapsed = int(time.monotonic() - self._timer_start)
            m, s = divmod(elapsed, 60)
            label = 'Recording' if self._session.state == DumpState.RECORDING else 'Paused'
            self._status_var.set(f'{label} — {m:02d}:{s:02d}')
            self.after(1000, self._tick)

    def _pause(self):
        pause_recording(self._session.current_proc)
        self._session.state = DumpState.PAUSED
        self._apply_state()

    def _resume(self):
        resume_recording(self._session.current_proc)
        self._session.state = DumpState.RECORDING
        self._apply_state()
        self._tick()

    def _stop(self):
        elapsed = int(time.monotonic() - self._timer_start)
        self._session.last_duration_s = elapsed
        stop_recording(self._session.current_proc)
        self._tray.hide()
        self._session.state = DumpState.KEEP_DISCARD
        self._apply_state()
        m, s = divmod(elapsed, 60)
        self._status_var.set(f'Clip recorded ({m:02d}:{s:02d}) — keep or discard?')

    def _keep(self):
        n = len(self._session.clips) + 1
        elapsed = self._session.last_duration_s
        m, s = divmod(int(elapsed), 60)
        clip = Clip(
            index=n,
            start_time=self._session.current_clip_start,
            audio_path=self._session.current_audio_path,
            duration_s=elapsed,
        )
        self._session.clips.append(clip)
        self._clip_list.insert('end', f'  Clip {n}  —  {m:02d}:{s:02d}   [transcribing…]')
        threading.Thread(target=self._process_clip, args=(clip, n - 1), daemon=False).start()
        self._session.state = DumpState.IDLE
        self._apply_state()
        self._status_var.set('Clip kept. Record another or Save Session.')

    def _process_clip(self, clip: Clip, idx: int):
        try:
            result = transcribe_dump(clip.audio_path)
            clip.transcript = result['text']
            clip.status = 'done'
            m, s = divmod(int(clip.duration_s), 60)
            self.after(0, lambda: (
                self._clip_list.delete(idx),
                self._clip_list.insert(idx, f'  Clip {clip.index}  —  {m:02d}:{s:02d}   ✓'),
                self._apply_state(),
            ))
            send2trash(str(clip.audio_path))
        except Exception as e:
            clip.status = 'error'
            self.after(0, lambda: (
                self._clip_list.delete(idx),
                self._clip_list.insert(idx, f'  Clip {clip.index}  —  error: {e}'),
            ))

    def _discard(self):
        try:
            self._session.current_audio_path.unlink(missing_ok=True)
        except Exception:
            pass
        self._session.state = DumpState.IDLE
        self._apply_state()
        self._status_var.set('Clip discarded.')

    def _save(self):
        pending = [c for c in self._session.clips if c.status not in ('done', 'error')]
        if pending:
            self._status_var.set(f'Waiting for {len(pending)} clip(s) to finish…')
            self.after(2000, self._save)
            return
        TRANSCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
        out = output_path(self._session.start_time, 'braindump', TRANSCRIPTS_DIR)
        out.write_text(format_dump_session(self._session.clips, self._session.start_time), encoding='utf-8')
        out.chmod(0o600)
        notify('STT', f'Brain dump saved: {out.name}')
        self._output_folder = TRANSCRIPTS_DIR
        self._link_var.set(f'📁 Open folder: {TRANSCRIPTS_DIR}')
        self._status_var.set(f'Saved → {out.name}')
        self._btn_new.config(state='normal')
        self._btn_save.config(state='disabled')

    def _new_session(self):
        self._session = DumpSession()
        self._clip_list.delete(0, 'end')
        self._link_var.set('')
        self._output_folder = None
        self._apply_state()
        self._status_var.set('Ready — press Record to start a clip.')

    def _open_folder(self):
        if self._output_folder:
            subprocess.Popen(['xdg-open', str(self._output_folder)])
