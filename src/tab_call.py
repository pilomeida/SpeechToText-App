import os
import subprocess
import tempfile
import threading
import time
import tkinter as tk
import customtkinter as ctk
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from send2trash import send2trash

load_dotenv(Path(__file__).parent.parent / '.env')

from audio import start_call_recording, stop_recording
from format import format_call_transcript, default_filename
from notify import notify
from save_dialog import SaveDialog
from session import CallSession, CallState
from session_store import SessionStore
from transcribe import transcribe_call

TRANSCRIPTS_DIR = Path.home() / 'Desktop/Claude_Corner/transcripts'
HF_TOKEN = os.environ.get('HF_TOKEN', '')

C_ACCENT    = '#0071E3'
C_ACCENT_HV = '#005BB5'
C_RED       = '#FF3B30'
C_RED_HV    = '#E0352B'
C_PRIMARY   = '#1D1D1F'
C_SECONDARY = '#6E6E73'


class CallTab(ctk.CTkFrame):
    def __init__(self, parent, tray, store: SessionStore, on_minimise=None):
        super().__init__(parent, fg_color='transparent')
        self._tray = tray
        self._store = store
        self._on_minimise = on_minimise
        self._session = CallSession()
        self._timer_start: float = 0.0
        self._output_folder: Path | None = None
        self.columnconfigure(0, weight=1)
        self._build_ui()

    def _build_ui(self):
        ctk.CTkFrame(self, fg_color='transparent', height=12).grid(row=0, column=0)

        ctk.CTkLabel(
            self, text='Records both sides of your call.',
            text_color=C_SECONDARY, font=ctk.CTkFont(size=13),
        ).grid(row=1, column=0, pady=(0, 0))

        # Timer — hidden until recording
        self._timer_var = tk.StringVar(value='')
        self._timer_label = ctk.CTkLabel(
            self, textvariable=self._timer_var,
            text_color=C_PRIMARY, font=ctk.CTkFont(size=52, weight='bold'),
        )
        self._timer_label.grid(row=2, column=0, pady=(20, 4))
        self._timer_label.grid_remove()

        self._status_var = tk.StringVar(value='')
        ctk.CTkLabel(
            self, textvariable=self._status_var,
            text_color=C_SECONDARY, font=ctk.CTkFont(size=13),
        ).grid(row=3, column=0, pady=(8, 20))

        self._btn_start = ctk.CTkButton(
            self, text='▶  Start Call Recording',
            height=52, corner_radius=12,
            fg_color=C_ACCENT, hover_color=C_ACCENT_HV,
            text_color='white', font=ctk.CTkFont(size=15, weight='bold'),
            command=self._start,
        )
        self._btn_start.grid(row=4, column=0, sticky='ew', padx=20, pady=(0, 8))

        self._btn_stop = ctk.CTkButton(
            self, text='■  Stop Recording',
            height=52, corner_radius=12,
            fg_color=C_RED, hover_color=C_RED_HV,
            text_color='white', font=ctk.CTkFont(size=15, weight='bold'),
            command=self._stop,
        )
        self._btn_stop.grid(row=5, column=0, sticky='ew', padx=20, pady=(0, 8))
        self._btn_stop.grid_remove()

        self._link_var = tk.StringVar(value='')
        self._link_label = ctk.CTkLabel(
            self, textvariable=self._link_var,
            text_color=C_ACCENT, font=ctk.CTkFont(size=12),
            cursor='hand2',
        )
        self._link_label.grid(row=6, column=0, pady=(10, 0))
        self._link_label.grid_remove()
        self._link_label.bind('<Button-1>', lambda _: self._open_folder())

    def _start(self):
        fd, tmp = tempfile.mkstemp(suffix='.wav', prefix='call_')
        os.close(fd)
        audio_path = Path(tmp)
        self._session.audio_path = audio_path
        self._session.start_time = datetime.now()
        self._session.proc = start_call_recording(audio_path)
        self._session.state = CallState.RECORDING
        self._timer_start = time.monotonic()

        self._btn_start.grid_remove()
        self._btn_stop.grid()
        self._timer_var.set('00:00')
        self._timer_label.grid()
        self._status_var.set('Recording in progress')

        self._tray.show()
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
        duration_s = time.monotonic() - self._timer_start
        stop_recording(self._session.proc)
        self._tray.hide()

        self._btn_stop.grid_remove()
        self._timer_label.grid_remove()

        start_dt = self._session.start_time
        audio_path = self._session.audio_path
        duration_min = max(1, round(duration_s / 60))
        name = default_filename(start_dt, 'Call', duration_min)

        # Show dialog immediately — transcription runs after confirmation
        dialog = SaveDialog(self, name, TRANSCRIPTS_DIR)
        result = dialog.get_result()

        if result is None:
            # Cancelled — discard the audio
            try:
                audio_path.unlink(missing_ok=True)
            except Exception:
                pass
            self._status_var.set('')
            self._btn_start.grid()
            self._reset_session()
            return

        filename, save_dir = result
        entry = self._store.add_pending(filename, save_dir)

        self._session.state = CallState.TRANSCRIBING
        self._status_var.set('Transcribing… (this may take 20–40 min)')
        notify('STT', 'Call recording stopped — transcribing in background…')

        threading.Thread(
            target=self._process,
            args=(audio_path, start_dt, entry, filename, save_dir, duration_s),
            daemon=False,
        ).start()

    def _process(
        self,
        audio_path: Path,
        start_dt: datetime,
        entry: object,
        filename: str,
        save_dir: Path,
        recording_duration_s: float = 0.0,
    ):
        try:
            result = transcribe_call(audio_path, HF_TOKEN)
            formatted = format_call_transcript(result['segments'], start_dt, result['language'], recording_duration_s)
            send2trash(str(audio_path))

            save_dir.mkdir(parents=True, exist_ok=True)
            out = save_dir / filename
            out.write_text(formatted, encoding='utf-8')
            out.chmod(0o600)
            notify('STT', f'Transcript ready: {out.name}')

            def _on_done():
                self._output_folder = save_dir
                self._status_var.set(f'Done — {out.name}')
                self._link_var.set('↗  Open transcripts folder')
                self._link_label.grid()
                self._store.mark_done(entry, out)
                self._btn_start.grid()
                self._reset_session()

            self.after(0, _on_done)

        except Exception as e:
            notify('STT error', str(e), urgency='critical')

            def _on_err():
                def _retry():
                    self._store.revert_to_pending(entry)
                    threading.Thread(
                        target=self._process,
                        args=(audio_path, start_dt, entry, filename, save_dir, recording_duration_s),
                        daemon=False,
                    ).start()

                entry.on_retry = _retry
                self._status_var.set('Transcription failed — see Saved Sessions.')
                self._store.mark_error(entry)
                self._btn_start.grid()
                self._reset_session()

            self.after(0, _on_err)

    def _reset_session(self):
        self._session = CallSession()

    def _open_folder(self):
        if self._output_folder:
            subprocess.Popen(['xdg-open', str(self._output_folder)])
