import os
import socket
import sys
import threading
import tkinter as tk
import customtkinter as ctk
from pathlib import Path

from tray import RecordingTray
from session_store import SessionStore
from tab_dump import DumpTab
from tab_call import CallTab
from tab_saved import SavedTab

APP_SOCKET = '/tmp/stt_app.socket'
ICON_PATH = Path(__file__).parent.parent / 'assets' / 'icon.png'
TRANSCRIPTS_DIR = Path.home() / 'Desktop/Claude_Corner/transcripts'

ctk.set_appearance_mode('light')
ctk.set_default_color_theme('blue')


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title('Speech to Text')
        self.geometry('480x620')
        self.resizable(False, False)
        self.protocol('WM_DELETE_WINDOW', self._on_close)
        self.configure(fg_color='#F5F5F7')

        try:
            self._icon_img = tk.PhotoImage(file=str(ICON_PATH))
            self.iconphoto(True, self._icon_img)
        except Exception:
            pass

        self._tray = RecordingTray(on_click=self._show)

        self._store = SessionStore()
        self._store.load_from_dir(TRANSCRIPTS_DIR)

        tabview = ctk.CTkTabview(
            self,
            fg_color='#FFFFFF',
            corner_radius=12,
            border_width=0,
            segmented_button_fg_color='#D2D2D7',
            segmented_button_selected_color='#0071E3',
            segmented_button_selected_hover_color='#005BB5',
            segmented_button_unselected_color='#D2D2D7',
            segmented_button_unselected_hover_color='#BFBFC4',
            text_color='#1D1D1F',
        )
        tabview.pack(fill='both', expand=True, padx=16, pady=16)
        tabview.add('Brain Dump')
        tabview.add('Call Recording')
        tabview.add('Saved Sessions')

        tabview._segmented_button.configure(font=ctk.CTkFont(size=13, weight='bold'))

        def _sync_tab_text(name=None):
            selected = name or tabview.get()
            for tab_name, btn in tabview._segmented_button._buttons_dict.items():
                if tab_name == selected:
                    btn.configure(text_color='white')
                elif tab_name == 'Saved Sessions':
                    btn.configure(text_color='#1D1D1F', fg_color='#C8C8CF')
                else:
                    btn.configure(text_color='#1D1D1F', fg_color='#D2D2D7')

        tabview.configure(command=_sync_tab_text)
        _sync_tab_text()

        self._dump_tab = DumpTab(tabview.tab('Brain Dump'), tray=self._tray, store=self._store)
        self._dump_tab.pack(fill='both', expand=True)

        self._call_tab = CallTab(
            tabview.tab('Call Recording'),
            tray=self._tray,
            on_minimise=self.withdraw,
            store=self._store,
        )
        self._call_tab.pack(fill='both', expand=True)

        self._saved_tab = SavedTab(tabview.tab('Saved Sessions'), store=self._store)
        self._saved_tab.pack(fill='both', expand=True)

        self._start_socket_listener()

    def _on_close(self):
        self.quit()

    def _show(self):
        self.deiconify()
        self.lift()
        self.focus_force()

    def _start_socket_listener(self):
        def _listen():
            try:
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as srv:
                    srv.bind(APP_SOCKET)
                    srv.listen(1)
                    while True:
                        conn, _ = srv.accept()
                        with conn:
                            if conn.recv(16).decode().strip() == 'SHOW':
                                self.after(0, self._show)
            except Exception:
                pass
        threading.Thread(target=_listen, daemon=True).start()


def main():
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.connect(APP_SOCKET)
            s.send(b'SHOW')
        sys.exit(0)
    except OSError:
        pass

    try:
        os.unlink(APP_SOCKET)
    except FileNotFoundError:
        pass

    app = App()
    app.mainloop()

    try:
        os.unlink(APP_SOCKET)
    except FileNotFoundError:
        pass


if __name__ == '__main__':
    main()
