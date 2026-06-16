import threading
from typing import Callable
from PIL import Image, ImageDraw
import pystray


def _make_icon(color: str) -> Image.Image:
    img = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse([8, 8, 56, 56], fill=color)
    return img


class RecordingTray:
    def __init__(self, on_click: Callable = None) -> None:
        self._on_click = on_click
        self._icon: pystray.Icon | None = None

    def show(self) -> None:
        if self._icon:
            return
        menu = pystray.Menu(
            pystray.MenuItem('Open', self._on_click or (lambda: None), default=True),
            pystray.MenuItem('● Recording in progress', None, enabled=False),
        )
        self._icon = pystray.Icon(
            'stt-recording', _make_icon('#ff3b30'), title='Recording', menu=menu,
        )
        threading.Thread(target=self._icon.run, daemon=True).start()

    def hide(self) -> None:
        if self._icon:
            self._icon.stop()
            self._icon = None
