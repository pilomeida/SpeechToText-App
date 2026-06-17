import os
import signal
import subprocess
from pathlib import Path


def _find_real_mic() -> str:
    """Return the real hardware mic source by name, not 'default'.
    Video-call apps (Zoom, Meet) can remap 'default' to a virtual device,
    making it appear silent to a concurrent ffmpeg capture."""
    result = subprocess.run(
        ['pactl', 'list', 'sources', 'short'],
        capture_output=True, text=True, check=True,
    )
    for line in result.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 2 and 'alsa_input' in parts[1]:
            return parts[1]
    return 'default'


def _find_monitor_source() -> str:
    result = subprocess.run(
        ['pactl', 'get-default-sink'],
        capture_output=True, text=True, check=True,
    )
    return result.stdout.strip() + '.monitor'


# Keep old name used by other modules
def get_monitor_source() -> str:
    return _find_monitor_source()


def _pactl_load(module: str, *args: str) -> str:
    return subprocess.run(
        ['pactl', 'load-module', module, *args],
        capture_output=True, text=True, check=True,
    ).stdout.strip()


def _cleanup_stt_mix() -> None:
    """Remove any stale stt_mix modules left over from a previously-crashed recording."""
    try:
        result = subprocess.run(
            ['pactl', 'list', 'short', 'modules'],
            capture_output=True, text=True,
        )
        for line in result.stdout.splitlines():
            if 'stt_mix' in line:
                idx = line.split()[0]
                subprocess.run(['pactl', 'unload-module', idx], check=False)
    except Exception:
        pass


def start_call_recording(output_path: Path) -> subprocess.Popen:
    """Record mic + system audio via a PulseAudio null-sink mix bus.

    Using dedicated loopback modules rather than ffmpeg's amix ensures both
    sources are captured even when a video-call app holds the 'default' source
    exclusively or remaps it to a virtual device.
    """
    _cleanup_stt_mix()

    mic = _find_real_mic()
    monitor = _find_monitor_source()

    # PulseAudio suspends idle sinks; a suspended sink's monitor delivers
    # silence to the loopback even after audio starts playing. Force it live
    # before we attach the loopback so the connection is ready from the start.
    sink_name = monitor[: -len('.monitor')] if monitor.endswith('.monitor') else monitor
    subprocess.run(['pactl', 'suspend-sink', sink_name, 'false'], check=False)

    null_id = _pactl_load('module-null-sink',
                          'sink_name=stt_mix',
                          'sink_properties=device.description=STT_Mix')
    mic_id  = _pactl_load('module-loopback',
                          f'source={mic}', 'sink=stt_mix', 'latency_msec=1')
    spk_id  = _pactl_load('module-loopback',
                          f'source={monitor}', 'sink=stt_mix', 'latency_msec=1')

    cmd = [
        'ffmpeg', '-y',
        '-f', 'pulse', '-i', 'stt_mix.monitor',
        '-ar', '16000', '-ac', '1',
        str(output_path),
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    proc._stt_pa_modules = [null_id, mic_id, spk_id]
    return proc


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
    # Unload any PulseAudio virtual modules created for call recording
    for mod_id in getattr(proc, '_stt_pa_modules', []):
        subprocess.run(['pactl', 'unload-module', mod_id], check=False)


def pause_recording(proc: subprocess.Popen) -> None:
    os.kill(proc.pid, signal.SIGSTOP)


def resume_recording(proc: subprocess.Popen) -> None:
    os.kill(proc.pid, signal.SIGCONT)
