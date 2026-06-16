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

from audio import start_call_recording, stop_recording
from format import format_call_transcript, output_path
from notify import notify
from session import CallSession, CallState
from transcribe import transcribe_call

TRANSCRIPTS_DIR = Path.home() / 'Desktop/Claude_Corner/transcripts'
HF_TOKEN = os.environ.get('HF_TOKEN', '')


class CallTab(tk.Frame):
    def __init__(self, parent, tray, on_minimise=None):
        super().__init__(parent, padx=12, pady=12)
        self._tray = tray
        self._on_minimise = on_minimise   # callable: called to hide main window
        self._session = CallSession()
        self._timer_start: float = 0.0
        self._output_folder: Path | None = None
        self._build_ui()

    def _build_ui(self):
        tk.Label(self, text='Record both sides of your call.\nWindow minimises to tray while recording.',
                 justify='left', anchor='w').pack(fill='x', pady=(0, 12))

        self._status_var = tk.StringVar(value='Ready')
        tk.Label(self, textvariable=self._status_var, font=('', 13, 'bold'), anchor='w').pack(fill='x')

        self._timer_var = tk.StringVar(value='')
        tk.Label(self, textvariable=self._timer_var, font=('', 22), anchor='center').pack(pady=8)

        self._btn_start = tk.Button(self, text='▶  Start Call Recording', width=24,
                                    height=2, command=self._start)
        self._btn_start.pack(pady=4)

        self._btn_stop = tk.Button(self, text='■  Stop Recording', width=24,
                                   height=2, command=self._stop, state='disabled')
        self._btn_stop.pack(pady=4)

        self._link_var = tk.StringVar(value='')
        link = tk.Label(self, textvariable=self._link_var, fg='#0066cc', cursor='hand2', anchor='w')
        link.pack(fill='x', pady=(8, 0))
        link.bind('<Button-1>', lambda _: self._open_folder())

    def _start(self):
        fd, tmp = tempfile.mkstemp(suffix='.wav', prefix='call_')
        os.close(fd)
        audio_path = Path(tmp)
        self._session.audio_path = audio_path
        self._session.start_time = datetime.now()
        self._session.proc = start_call_recording(audio_path)
        self._session.state = CallState.RECORDING
        self._btn_start.config(state='disabled')
        self._btn_stop.config(state='normal')
        self._status_var.set('Recording')
        self._tray.show()
        self._timer_start = time.monotonic()
        self._tick()
        if self._on_minimise:
            self._on_minimise()

    def _tick(self):
        if self._session.state == CallState.RECORDING:
            elapsed = int(time.monotonic() - self._timer_start)
            h, r = divmod(elapsed, 3600)
            m, s = divmod(r, 60)
            self._timer_var.set(f'{h:02d}:{m:02d}:{s:02d}' if h else f'{m:02d}:{s:02d}')
            self.after(1000, self._tick)

    def _stop(self):
        stop_recording(self._session.proc)
        self._tray.hide()
        self._session.state = CallState.TRANSCRIBING
        self._btn_stop.config(state='disabled')
        self._timer_var.set('')
        self._status_var.set('Transcribing… (this may take 20–40 min)')
        notify('STT', 'Call recording stopped — transcribing in background…')
        start_dt = self._session.start_time
        audio_path = self._session.audio_path
        threading.Thread(
            target=self._process,
            args=(audio_path, start_dt),
            daemon=False,
        ).start()

    def _process(self, audio_path: Path, start_dt: datetime):
        try:
            result = transcribe_call(audio_path, HF_TOKEN)
            TRANSCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
            out = output_path(start_dt, 'transcript', TRANSCRIPTS_DIR)
            out.write_text(
                format_call_transcript(result['segments'], start_dt, result['language']),
                encoding='utf-8',
            )
            out.chmod(0o600)
            send2trash(str(audio_path))
            notify('STT', f'Transcript ready: {out.name}')
            def _on_done():
                self._output_folder = TRANSCRIPTS_DIR
                self._status_var.set(f'Done — {out.name}')
                self._link_var.set(f'📁 Open folder: {TRANSCRIPTS_DIR}')
                self._btn_start.config(state='normal')
                self._reset_session()
            self.after(0, _on_done)
        except Exception as e:
            notify('STT error', str(e), urgency='critical')
            self.after(0, lambda: (
                self._status_var.set(f'Error: {e}'),
                self._btn_start.config(state='normal'),
            ))

    def _reset_session(self):
        self._session = CallSession()

    def _open_folder(self):
        if self._output_folder:
            subprocess.Popen(['xdg-open', str(self._output_folder)])
