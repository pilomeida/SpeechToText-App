import os
import signal
import subprocess
from pathlib import Path


def get_monitor_source() -> str:
    try:
        result = subprocess.run(
            ['pactl', 'get-default-sink'],
            capture_output=True, text=True, check=True,
        )
    except subprocess.CalledProcessError as e:
        raise RuntimeError('Failed to query PulseAudio sink — is PipeWire/PulseAudio running?') from e
    return result.stdout.strip() + '.monitor'


def start_call_recording(output_path: Path) -> subprocess.Popen:
    """Record mic + system audio mixed to 16kHz mono WAV."""
    monitor = get_monitor_source()
    cmd = [
        'ffmpeg', '-y',
        '-f', 'pulse', '-i', 'default',
        '-f', 'pulse', '-i', monitor,
        '-filter_complex', 'amix=inputs=2:duration=longest',
        '-ar', '16000', '-ac', '1',
        str(output_path),
    ]
    return subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def start_dump_recording(output_path: Path) -> subprocess.Popen:
    """Record mic only to 16kHz mono WAV."""
    cmd = [
        'ffmpeg', '-y',
        '-f', 'pulse', '-i', 'default',
        '-ar', '16000', '-ac', '1',
        str(output_path),
    ]
    return subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def stop_recording(proc: subprocess.Popen) -> None:
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()


def pause_recording(proc: subprocess.Popen) -> None:
    os.kill(proc.pid, signal.SIGSTOP)


def resume_recording(proc: subprocess.Popen) -> None:
    os.kill(proc.pid, signal.SIGCONT)
