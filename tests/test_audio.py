import os
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from audio import get_monitor_source, start_call_recording, start_dump_recording, stop_recording, pause_recording, resume_recording


def test_get_monitor_source_appends_monitor():
    with patch('subprocess.run') as mock_run:
        mock_run.return_value = MagicMock(stdout='alsa_output.pci-stereo\n')
        assert get_monitor_source() == 'alsa_output.pci-stereo.monitor'


def test_start_call_recording_uses_two_inputs():
    with patch('audio.get_monitor_source', return_value='sink.monitor'), \
         patch('subprocess.Popen') as mock_popen:
        mock_popen.return_value = MagicMock(pid=1)
        start_call_recording(Path('/tmp/out.wav'))
        cmd = mock_popen.call_args[0][0]
        assert 'default' in cmd
        assert 'sink.monitor' in cmd
        assert 'amix' in ' '.join(cmd)


def test_start_dump_recording_uses_mic_only():
    with patch('subprocess.Popen') as mock_popen:
        mock_popen.return_value = MagicMock(pid=2)
        start_dump_recording(Path('/tmp/dump.wav'))
        cmd = mock_popen.call_args[0][0]
        assert 'default' in cmd
        # only one -i argument (mic only)
        assert cmd.count('-i') == 1


def test_stop_recording_terminates():
    mock_proc = MagicMock()
    stop_recording(mock_proc)
    mock_proc.terminate.assert_called_once()
    mock_proc.wait.assert_called_once_with(timeout=5)


def test_pause_sends_sigstop():
    import signal
    mock_proc = MagicMock(pid=9999)
    with patch('os.kill') as mock_kill:
        pause_recording(mock_proc)
        mock_kill.assert_called_once_with(9999, signal.SIGSTOP)


def test_resume_sends_sigcont():
    import signal
    mock_proc = MagicMock(pid=9999)
    with patch('os.kill') as mock_kill:
        resume_recording(mock_proc)
        mock_kill.assert_called_once_with(9999, signal.SIGCONT)
