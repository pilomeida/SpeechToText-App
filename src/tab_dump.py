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

from audio import start_dump_recording, stop_recording, pause_recording, resume_recording
from format import format_dump_session, default_filename
from notify import notify
from save_dialog import SaveDialog
from session import Clip, DumpSession, DumpState
from session_store import SessionStore, SavedSession
from transcribe import transcribe_dump

TRANSCRIPTS_DIR = Path.home() / 'Desktop/Claude_Corner/transcripts'


def _add_tooltip(widget, text: str) -> None:
    _tip = None

    def _show(event):
        nonlocal _tip
        x = widget.winfo_rootx() + 20
        y = widget.winfo_rooty() - 28
        _tip = tk.Toplevel()
        _tip.wm_overrideredirect(True)
        _tip.wm_geometry(f'+{x}+{y}')
        tk.Label(
            _tip, text=text,
            bg='#1D1D1F', fg='white',
            relief='flat', padx=8, pady=4,
            font=('Helvetica', 10),
        ).pack()

    def _hide(event):
        nonlocal _tip
        if _tip:
            _tip.destroy()
            _tip = None

    widget.bind('<Enter>', _show, add='+')
    widget.bind('<Leave>', _hide, add='+')


C_ACCENT    = '#0071E3'
C_ACCENT_HV = '#005BB5'
C_RED       = '#FF3B30'
C_RED_HV    = '#E0352B'
C_GREEN     = '#34C759'
C_PRIMARY   = '#1D1D1F'
C_SECONDARY = '#6E6E73'
C_BORDER    = '#D2D2D7'
C_SURFACE   = '#FFFFFF'


class DumpTab(ctk.CTkFrame):
    def __init__(self, parent, tray, store: SessionStore):
        super().__init__(parent, fg_color='transparent')
        self._tray = tray
        self._store = store
        self._session = DumpSession()
        self._timer_start: float = 0.0
        self._pause_start: float = 0.0
        self._total_paused_s: float = 0.0
        self._output_folder: Path | None = None
        self._clip_rows: dict = {}
        self._showing_empty = True
        self.columnconfigure(0, weight=1)
        self._build_ui()

    def _build_ui(self):
        ctk.CTkLabel(
            self, text='Clips', anchor='w',
            text_color=C_SECONDARY, font=ctk.CTkFont(size=12),
        ).grid(row=0, column=0, sticky='ew', padx=6, pady=(10, 3))

        self._clip_frame = ctk.CTkScrollableFrame(
            self,
            fg_color=C_SURFACE,
            corner_radius=10,
            border_width=1,
            border_color=C_BORDER,
            height=148,
            scrollbar_button_color=C_BORDER,
            scrollbar_button_hover_color=C_SECONDARY,
        )
        self._clip_frame.grid(row=1, column=0, sticky='ew', padx=6, pady=(0, 4))

        self._empty_label = ctk.CTkLabel(
            self._clip_frame, text='No clips yet',
            text_color=C_SECONDARY, font=ctk.CTkFont(size=13),
        )
        self._empty_label.pack(pady=24)

        self._status_var = tk.StringVar(value='Ready — press Record to start a clip.')
        ctk.CTkLabel(
            self, textvariable=self._status_var, anchor='center',
            text_color=C_SECONDARY, font=ctk.CTkFont(size=12),
        ).grid(row=2, column=0, sticky='ew', padx=6, pady=(4, 2))

        # Recording controls (always visible)
        rec_row = ctk.CTkFrame(self, fg_color='transparent')
        rec_row.grid(row=3, column=0, pady=(8, 0))

        self._btn = {}
        self._btn['record'] = ctk.CTkButton(
            rec_row, text='● Record', width=96, height=36,
            fg_color=C_RED, hover_color=C_RED_HV,
            text_color='white', corner_radius=18,
            font=ctk.CTkFont(size=13, weight='bold'),
            command=self._start,
        )
        self._btn['pause_resume'] = ctk.CTkButton(
            rec_row, text='⏸ Pause', width=152, height=36,
            fg_color='transparent', hover_color='#F0F0F5',
            text_color=C_PRIMARY, border_width=1, border_color=C_BORDER,
            corner_radius=18, font=ctk.CTkFont(size=13),
            command=self._toggle_pause_resume, state='disabled',
        )
        self._btn['stop'] = ctk.CTkButton(
            rec_row, text='■ Stop', width=74, height=36,
            fg_color='transparent', hover_color='#F0F0F5',
            text_color=C_PRIMARY, border_width=1, border_color=C_BORDER,
            corner_radius=18, font=ctk.CTkFont(size=13),
            command=self._stop, state='disabled',
        )
        self._btn['record'].grid(row=0, column=0, padx=(0, 6))
        self._btn['pause_resume'].grid(row=0, column=1, padx=3)
        self._btn['stop'].grid(row=0, column=2, padx=(3, 0))

        # Keep / Discard — hidden until Stop is pressed
        self._kd_row = ctk.CTkFrame(self, fg_color='transparent')
        self._kd_row.grid(row=4, column=0, pady=(8, 0))
        self._kd_row.grid_remove()

        self._btn['keep'] = ctk.CTkButton(
            self._kd_row, text='✓  Keep', width=130, height=36,
            fg_color=C_ACCENT, hover_color=C_ACCENT_HV,
            text_color='white', corner_radius=18,
            font=ctk.CTkFont(size=13, weight='bold'),
            command=self._keep,
        )
        self._btn['discard'] = ctk.CTkButton(
            self._kd_row, text='✗  Discard', width=130, height=36,
            fg_color='transparent', hover_color='#FFF0EF',
            text_color=C_RED, border_width=1, border_color=C_BORDER,
            corner_radius=18, font=ctk.CTkFont(size=13),
            command=self._discard,
        )
        self._btn['keep'].grid(row=0, column=0, padx=(0, 8))
        self._btn['discard'].grid(row=0, column=1)

        # Save Session — hidden until clips exist
        self._btn_save = ctk.CTkButton(
            self, text='Save Session', height=42,
            fg_color=C_ACCENT, hover_color=C_ACCENT_HV,
            text_color='white', corner_radius=10,
            font=ctk.CTkFont(size=14, weight='bold'),
            command=self._save,
        )
        self._btn_save.grid(row=5, column=0, sticky='ew', padx=6, pady=(14, 6))
        self._btn_save.grid_remove()

        # New Session — hidden until after Save
        self._btn_new = ctk.CTkButton(
            self, text='New Session', height=28,
            fg_color='transparent', hover_color='#EAF2FD',
            text_color=C_ACCENT, font=ctk.CTkFont(size=13),
            command=self._new_session,
        )
        self._btn_new.grid(row=6, column=0, pady=(0, 4))
        self._btn_new.grid_remove()

    # ── clip list ──────────────────────────────────────────────────────────

    def _add_clip_row(self, clip: Clip) -> ctk.CTkLabel:
        if self._showing_empty:
            self._empty_label.pack_forget()
            self._showing_empty = False

        row = ctk.CTkFrame(
            self._clip_frame, fg_color=C_SURFACE,
            corner_radius=8, border_width=1, border_color=C_BORDER,
        )
        row.pack(fill='x', padx=6, pady=3)
        row.columnconfigure(1, weight=1)

        m, s = divmod(int(clip.duration_s), 60)
        ctk.CTkLabel(
            row,
            text=f'  Clip {clip.index}  —  {m:02d}:{s:02d}',
            text_color=C_PRIMARY, font=ctk.CTkFont(size=13),
            anchor='w',
        ).grid(row=0, column=0, sticky='w', padx=(6, 0), pady=10)

        status_label = ctk.CTkLabel(
            row, text='⋯',
            text_color=C_SECONDARY, font=ctk.CTkFont(size=13),
            anchor='e',
        )
        status_label.grid(row=0, column=1, sticky='e', padx=(0, 12), pady=10)

        self._clip_rows[clip.index] = status_label
        return status_label

    # ── state ──────────────────────────────────────────────────────────────

    def _apply_state(self):
        s = self._session.state
        has_clips = bool(self._session.clips)

        def _e(cond): return 'normal' if cond else 'disabled'
        self._btn['record'].configure(state=_e(s == DumpState.IDLE))
        self._btn['stop'].configure(state=_e(s in (DumpState.RECORDING, DumpState.PAUSED)))

        if s == DumpState.PAUSED:
            self._btn['pause_resume'].configure(text='▶ Resume Recording', state='normal')
        elif s == DumpState.RECORDING:
            self._btn['pause_resume'].configure(text='⏸ Pause', state='normal')
        else:
            self._btn['pause_resume'].configure(text='⏸ Pause', state='disabled')

        if s == DumpState.KEEP_DISCARD:
            self._kd_row.grid()
        else:
            self._kd_row.grid_remove()

        if s == DumpState.IDLE and has_clips:
            self._btn_save.grid()
        else:
            self._btn_save.grid_remove()

    # ── recording ──────────────────────────────────────────────────────────

    def _active_elapsed(self) -> float:
        now = time.monotonic()
        elapsed = now - self._timer_start - self._total_paused_s
        if self._session.state == DumpState.PAUSED:
            elapsed -= (now - self._pause_start)
        return max(0.0, elapsed)

    def _start(self):
        fd, tmp = tempfile.mkstemp(suffix='.wav', prefix='dump_')
        os.close(fd)
        audio_path = Path(tmp)
        self._session.current_audio_path = audio_path
        self._session.current_clip_start = datetime.now()
        self._session.current_proc = start_dump_recording(audio_path)
        self._tray.show()
        self._session.state = DumpState.RECORDING
        self._timer_start = time.monotonic()
        self._total_paused_s = 0.0
        self._apply_state()
        self._tick()

    def _tick(self):
        if self._session.state in (DumpState.RECORDING, DumpState.PAUSED):
            active = int(self._active_elapsed())
            m, s = divmod(active, 60)
            label = 'Recording' if self._session.state == DumpState.RECORDING else 'Paused'
            self._status_var.set(f'{label} — {m:02d}:{s:02d}')
            self.after(1000, self._tick)

    def _toggle_pause_resume(self):
        if self._session.state == DumpState.RECORDING:
            pause_recording(self._session.current_proc)
            self._pause_start = time.monotonic()
            self._session.state = DumpState.PAUSED
            self._apply_state()
        elif self._session.state == DumpState.PAUSED:
            self._total_paused_s += time.monotonic() - self._pause_start
            resume_recording(self._session.current_proc)
            self._session.state = DumpState.RECORDING
            self._apply_state()
            self._tick()

    def _stop(self):
        elapsed = int(self._active_elapsed())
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
        clip = Clip(
            index=n,
            start_time=self._session.current_clip_start,
            audio_path=self._session.current_audio_path,
            duration_s=elapsed,
        )
        self._session.clips.append(clip)
        self._add_clip_row(clip)
        threading.Thread(target=self._process_clip, args=(clip,), daemon=False).start()
        self._session.state = DumpState.IDLE
        self._apply_state()
        self._status_var.set('Clip kept. Record another or Save Session.')

    def _process_clip(self, clip: Clip):
        try:
            result = transcribe_dump(clip.audio_path)
            clip.transcript = result['text']
            clip.status = 'done'
            def _update():
                if clip.index in self._clip_rows:
                    self._clip_rows[clip.index].configure(text='✓', text_color=C_GREEN)
                self._apply_state()
            self.after(0, _update)
            send2trash(str(clip.audio_path))
        except Exception as e:
            clip.status = 'error'
            def _update_err():
                if clip.index in self._clip_rows:
                    lbl = self._clip_rows[clip.index]
                    lbl.configure(text='⚠', text_color=C_RED)
                    _add_tooltip(lbl, 'Transcription failed')
            self.after(0, _update_err)

    def _discard(self):
        try:
            self._session.current_audio_path.unlink(missing_ok=True)
        except Exception:
            pass
        self._session.state = DumpState.IDLE
        self._apply_state()
        self._status_var.set('Clip discarded.')

    # ── save ───────────────────────────────────────────────────────────────

    def _save(self):
        # Capture references now — background thread reads these same objects
        clips = list(self._session.clips)
        start_time = self._session.start_time

        if not clips:
            return

        duration_min = max(1, round(sum(c.duration_s for c in clips) / 60))
        name = default_filename(start_time, 'Brain Dump', duration_min)

        # Show dialog immediately — don't wait for transcription to finish
        dialog = SaveDialog(self, name, TRANSCRIPTS_DIR)
        result = dialog.get_result()
        if result is None:
            return

        filename, save_dir = result

        # Register in the store as in-progress right away
        entry = self._store.add_pending(filename, save_dir)

        # Reset UI so user can start a new session
        self._btn_save.grid_remove()
        self._btn_new.grid()
        self._status_var.set('Saving in background…')

        # Write the file once all clips have finished transcribing
        threading.Thread(
            target=self._finalize_save,
            args=(clips, start_time, entry, filename, save_dir),
            daemon=False,
        ).start()

    def _finalize_save(
        self,
        clips: list,
        start_time: datetime,
        entry: object,
        filename: str,
        save_dir: Path,
    ):
        while any(c.status not in ('done', 'error') for c in clips):
            time.sleep(0.5)

        try:
            save_dir.mkdir(parents=True, exist_ok=True)
            out = save_dir / filename
            out.write_text(
                format_dump_session(clips, start_time),
                encoding='utf-8',
            )
            out.chmod(0o600)
            notify('STT', f'Brain dump saved: {out.name}')
            self.after(0, lambda: self._store.mark_done(entry, out))
        except Exception as e:
            notify('STT error', str(e), urgency='critical')
            self.after(0, lambda: self._store.remove(entry))

    def _new_session(self):
        self._session = DumpSession()
        for widget in self._clip_frame.winfo_children():
            widget.destroy()
        self._empty_label = ctk.CTkLabel(
            self._clip_frame, text='No clips yet',
            text_color=C_SECONDARY, font=ctk.CTkFont(size=13),
        )
        self._empty_label.pack(pady=24)
        self._showing_empty = True
        self._clip_rows.clear()
        self._output_folder = None
        self._btn_new.grid_remove()
        self._apply_state()
        self._status_var.set('Ready — press Record to start a clip.')

    def _open_folder(self):
        if self._output_folder:
            subprocess.Popen(['xdg-open', str(self._output_folder)])
