import tkinter as tk
import customtkinter as ctk
from pathlib import Path
from tkinter import filedialog

C_ACCENT    = '#0071E3'
C_ACCENT_HV = '#005BB5'
C_PRIMARY   = '#1D1D1F'
C_SECONDARY = '#6E6E73'
C_BORDER    = '#D2D2D7'
C_SURFACE   = '#FFFFFF'


class SaveDialog(tk.Toplevel):
    def __init__(self, parent, default_name: str, default_dir: Path):
        super().__init__(parent)
        self.title('Save Transcript')
        self.configure(bg='#F5F5F7')
        self.resizable(False, False)
        self.protocol('WM_DELETE_WINDOW', self._cancel)

        self._result = None

        card = ctk.CTkFrame(self, fg_color=C_SURFACE, corner_radius=12)
        card.pack(fill='both', expand=True, padx=14, pady=14)
        card.columnconfigure(0, weight=1)

        ctk.CTkLabel(card, text='Filename', text_color=C_SECONDARY,
                     font=ctk.CTkFont(size=12), anchor='w').grid(
            row=0, column=0, sticky='ew', padx=16, pady=(14, 3))

        self._name_var = tk.StringVar(value=default_name)
        ctk.CTkEntry(card, textvariable=self._name_var,
                     font=ctk.CTkFont(size=13),
                     border_color=C_BORDER).grid(
            row=1, column=0, sticky='ew', padx=16, pady=(0, 10))

        ctk.CTkLabel(card, text='Folder', text_color=C_SECONDARY,
                     font=ctk.CTkFont(size=12), anchor='w').grid(
            row=2, column=0, sticky='ew', padx=16, pady=(0, 3))

        folder_row = ctk.CTkFrame(card, fg_color='transparent')
        folder_row.grid(row=3, column=0, sticky='ew', padx=16, pady=(0, 14))
        folder_row.columnconfigure(0, weight=1)

        self._dir_var = tk.StringVar(value=str(default_dir))
        ctk.CTkEntry(folder_row, textvariable=self._dir_var,
                     font=ctk.CTkFont(size=13),
                     border_color=C_BORDER).grid(row=0, column=0, sticky='ew', padx=(0, 8))

        ctk.CTkButton(folder_row, text='Browse', width=72, height=34,
                      fg_color='transparent', hover_color='#F0F0F5',
                      text_color=C_PRIMARY, border_width=1, border_color=C_BORDER,
                      corner_radius=8, font=ctk.CTkFont(size=12),
                      command=self._browse).grid(row=0, column=1)

        btn_row = ctk.CTkFrame(card, fg_color='transparent')
        btn_row.grid(row=4, column=0, padx=16, pady=(0, 14), sticky='e')

        ctk.CTkButton(btn_row, text='Cancel', width=90, height=36,
                      fg_color='transparent', hover_color='#F0F0F5',
                      text_color=C_PRIMARY, border_width=1, border_color=C_BORDER,
                      corner_radius=10, font=ctk.CTkFont(size=13),
                      command=self._cancel).pack(side='left', padx=(0, 8))

        ctk.CTkButton(btn_row, text='Save', width=90, height=36,
                      fg_color=C_ACCENT, hover_color=C_ACCENT_HV,
                      text_color='white', corner_radius=10,
                      font=ctk.CTkFont(size=13, weight='bold'),
                      command=self._save).pack(side='left')

        # Size then center on parent
        self.update_idletasks()
        w, h = 440, 234
        px = parent.winfo_rootx() + max(0, (parent.winfo_width() - w) // 2)
        py = parent.winfo_rooty() + max(0, (parent.winfo_height() - h) // 2)
        self.geometry(f'{w}x{h}+{px}+{py}')

        self.lift()
        self.focus_force()
        self.grab_set()

    def _browse(self):
        d = filedialog.askdirectory(initialdir=self._dir_var.get(), parent=self)
        if d:
            self._dir_var.set(d)

    def _save(self):
        name = self._name_var.get().strip()
        folder = self._dir_var.get().strip()
        if name and folder:
            self._result = (name, Path(folder))
        self.destroy()

    def _cancel(self):
        self.destroy()

    def get_result(self) -> tuple[str, Path] | None:
        self.wait_window()
        return self._result
