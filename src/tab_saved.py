import subprocess
import customtkinter as ctk
from pathlib import Path

from session_store import SavedSession, SessionStore

C_PRIMARY        = '#1D1D1F'
C_SECONDARY      = '#6E6E73'
C_BORDER         = '#D2D2D7'
C_SURFACE        = '#FFFFFF'
C_ACCENT         = '#0071E3'
C_PROGRESS       = '#FFF9F0'
C_PROGRESS_BORDER = '#E8C97A'
C_ERROR_BG       = '#FFF5F5'
C_ERROR_BORDER   = '#FF3B30'
C_ERROR_TEXT     = '#D0291F'


class SavedTab(ctk.CTkFrame):
    def __init__(self, parent, store: SessionStore):
        super().__init__(parent, fg_color='transparent')
        self._store = store
        self.columnconfigure(0, weight=1)
        self._build_ui()
        store.add_listener(self._on_sessions_changed)
        self._refresh(store.sessions)

    def _build_ui(self):
        ctk.CTkLabel(
            self, text='Sessions', anchor='w',
            text_color=C_SECONDARY, font=ctk.CTkFont(size=12),
        ).grid(row=0, column=0, sticky='ew', padx=6, pady=(10, 3))

        self._list_frame = ctk.CTkScrollableFrame(
            self,
            fg_color=C_SURFACE,
            corner_radius=10,
            border_width=1,
            border_color=C_BORDER,
            scrollbar_button_color=C_BORDER,
            scrollbar_button_hover_color=C_SECONDARY,
        )
        self._list_frame.grid(row=1, column=0, sticky='nsew', padx=6, pady=(0, 8))
        self._list_frame.columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

    def _on_sessions_changed(self, sessions: list[SavedSession]):
        self._refresh(sessions)

    def _refresh(self, sessions: list[SavedSession]):
        for widget in self._list_frame.winfo_children():
            widget.destroy()

        if not sessions:
            ctk.CTkLabel(
                self._list_frame, text='No sessions yet',
                text_color=C_SECONDARY, font=ctk.CTkFont(size=13),
            ).pack(pady=32)
            return

        for session in sessions:
            self._add_card(session)

    def _add_card(self, session: SavedSession):
        status = session.status  # 'in_progress' | 'done' | 'error'

        if status == 'in_progress':
            bg, border = C_PROGRESS, C_PROGRESS_BORDER
        elif status == 'error':
            bg, border = C_ERROR_BG, C_ERROR_BORDER
        else:
            bg, border = C_SURFACE, C_BORDER

        card = ctk.CTkFrame(
            self._list_frame,
            fg_color=bg,
            corner_radius=8,
            border_width=1,
            border_color=border,
        )
        card.pack(fill='x', padx=6, pady=3)
        card.columnconfigure(0, weight=1)

        # Filename row (column 0) + optional dismiss button (column 1 for error)
        display_name = session.name + '.md'
        name_color = C_SECONDARY if status == 'in_progress' else C_ERROR_TEXT if status == 'error' else C_PRIMARY
        name_lbl = ctk.CTkLabel(
            card,
            text=display_name,
            text_color=name_color,
            font=ctk.CTkFont(size=13, weight='bold'),
            anchor='w',
            wraplength=360,
        )
        name_lbl.grid(row=0, column=0, sticky='ew', padx=12, pady=(10, 1))

        if status == 'error':
            btn_frame = ctk.CTkFrame(card, fg_color='transparent')
            btn_frame.grid(row=0, column=1, padx=(0, 8), pady=(8, 0), sticky='ne')

            if session.on_retry:
                ctk.CTkButton(
                    btn_frame, text='Retry', width=54, height=26,
                    fg_color='transparent', hover_color='#FFD9D6',
                    text_color=C_ERROR_TEXT, border_width=1,
                    border_color=C_ERROR_BORDER,
                    corner_radius=6, font=ctk.CTkFont(size=11),
                    command=session.on_retry,
                ).pack(side='left', padx=(0, 4))

            ctk.CTkButton(
                btn_frame, text='✕', width=26, height=26,
                fg_color='transparent', hover_color='#FFD9D6',
                text_color=C_ERROR_TEXT, border_width=0,
                font=ctk.CTkFont(size=12),
                command=lambda s=session: self._store.remove(s),
            ).pack(side='left')

        # Status / path row
        if status == 'in_progress':
            sub_text, sub_color = '⋯  Transcribing…', '#B8860B'
        elif status == 'error':
            sub_text, sub_color = '⚠  Transcription failed', C_ERROR_TEXT
        else:
            sub_text, sub_color = str(session.folder), C_SECONDARY

        path_lbl = ctk.CTkLabel(
            card,
            text=sub_text,
            text_color=sub_color,
            font=ctk.CTkFont(size=11),
            anchor='w',
            wraplength=400,
        )
        path_lbl.grid(row=1, column=0, sticky='ew', padx=12, pady=(0, 10))

        if status == 'done' and session.path and session.path.exists():
            path = session.path
            for w in (card, name_lbl, path_lbl):
                w.configure(cursor='hand2')
                w.bind('<Button-1>', lambda e, p=path: self._open(p))
            card.bind('<Enter>', lambda e: card.configure(fg_color='#EEF4FF'))
            card.bind('<Leave>', lambda e: card.configure(fg_color=C_SURFACE))

    def _open(self, path: Path):
        subprocess.Popen(['xdg-open', str(path)])
