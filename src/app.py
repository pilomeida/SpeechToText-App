import os
import socket
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk

from tray import RecordingTray
from tab_dump import DumpTab
from tab_call import CallTab

APP_SOCKET = '/tmp/stt_app.socket'
ICON_PATH = Path(__file__).parent.parent / 'assets' / 'icon.png'


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Speech to Text')
        self.resizable(False, False)
        self.protocol('WM_DELETE_WINDOW', self._on_close)

        try:
            img = tk.PhotoImage(file=str(ICON_PATH))
            self.iconphoto(True, img)
        except Exception:
            pass

        style = ttk.Style(self)
        style.theme_use('clam')

        self._tray = RecordingTray(on_click=self._show)

        notebook = ttk.Notebook(self)
        notebook.pack(fill='both', expand=True, padx=8, pady=8)

        self._dump_tab = DumpTab(notebook, tray=self._tray)
        self._call_tab = CallTab(notebook, tray=self._tray, on_minimise=self.withdraw)

        notebook.add(self._dump_tab, text='  Brain Dump  ')
        notebook.add(self._call_tab, text='  Call Recording  ')

        self._start_socket_listener()

    def _on_close(self):
        self.withdraw()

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
    # Single-instance: if already running, send SHOW and exit
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.connect(APP_SOCKET)
            s.send(b'SHOW')
        sys.exit(0)
    except (ConnectionRefusedError, FileNotFoundError):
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
