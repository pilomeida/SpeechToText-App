import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from notify import notify


def test_notify_with_body():
    with patch('subprocess.run') as mock_run:
        notify('STT', 'Recording started')
        mock_run.assert_called_once_with(
            ['notify-send', '--urgency', 'normal', 'STT', 'Recording started'],
            check=False,
        )


def test_notify_without_body():
    with patch('subprocess.run') as mock_run:
        notify('STT')
        mock_run.assert_called_once_with(
            ['notify-send', '--urgency', 'normal', 'STT'],
            check=False,
        )


def test_notify_critical():
    with patch('subprocess.run') as mock_run:
        notify('STT error', 'boom', urgency='critical')
        mock_run.assert_called_once_with(
            ['notify-send', '--urgency', 'critical', 'STT error', 'boom'],
            check=False,
        )
