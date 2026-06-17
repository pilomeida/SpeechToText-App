# SpeechToText App

A Linux desktop app for transcribing speech with speaker diarisation. Two modes:

- **Brain Dump** — record spoken thoughts in clips; each clip is transcribed independently and combined into a single Markdown file
- **Call Recording** — record a phone/video call; transcribed with speaker labels (Speaker 0, Speaker 1, …) and a timestamped Markdown transcript

Transcription runs via [WhisperX](https://github.com/m-bain/whisperX) — either locally or offloaded to a remote VPS over SSH.

---

## Features

- CustomTkinter GUI with system-tray support (minimise to tray during calls)
- Immediate save dialog on stop — transcription runs in the background
- Saved Sessions tab: live status of in-progress transcriptions, 90-day history, retry on error
- Captures **both** mic and system audio (speaker output) for call recordings via PulseAudio loopback
- Speaker diarisation via [pyannote.audio](https://github.com/pyannote/pyannote-audio) (falls back gracefully if model unavailable)
- Outputs clean Markdown files with date, start time, duration, and language header

---

## Requirements

### System packages

```
python3 (3.10+)
ffmpeg
pulseaudio (or PipeWire with PulseAudio compatibility layer)
pactl
xdg-open
libnotify-bin (for desktop notifications)
```

Install on Ubuntu/Debian:

```bash
sudo apt install ffmpeg pulseaudio-utils libnotify-bin python3-venv
```

### Python dependencies

```bash
pip install -r requirements.txt
```

`requirements.txt`:

```
customtkinter
whisperx
faster-whisper
pystray
Pillow
send2trash
python-dotenv
pytest
```

> **Note:** `whisperx` depends on `torch`. Install the CPU-only build first if you don't have a GPU:
> ```bash
> pip install torch --index-url https://download.pytorch.org/whl/cpu
> pip install whisperx
> ```

### HuggingFace token (for speaker diarisation)

Speaker diarisation uses pyannote's gated model. To enable it:

1. Create a free account at [huggingface.co](https://huggingface.co)
2. Accept the terms at [pyannote/speaker-diarization-3.1](https://huggingface.co/pyannote/speaker-diarization-3.1) and [pyannote/segmentation-3.0](https://huggingface.co/pyannote/segmentation-3.0)
3. Generate a token at [huggingface.co/settings/tokens](https://huggingface.co/settings/tokens)
4. Add it to `.env` (see Configuration below)

If the token is absent or the model is inaccessible, transcription still works — just without speaker labels.

---

## Configuration

Copy `.env.example` to `.env` and fill in your values:

```bash
cp .env.example .env
```

```env
HF_TOKEN=hf_your_huggingface_token_here

# VPS transcription — leave VPS_HOST empty to process locally
VPS_HOST=
VPS_USER=root
VPS_SCRIPT=/root/stt/vps_transcribe.py
VPS_AUDIO_DIR=/tmp/stt_audio
```

### Local transcription (default)

Leave `VPS_HOST` empty. Transcription runs on your machine using `whisperx small` (call mode) or `whisperx small` (dump mode). Expect 2–5× real-time on CPU.

### VPS transcription (optional)

Set `VPS_HOST` to your server's IP or hostname. The app will:

1. Copy the audio file to the VPS via `rsync`
2. Run `scripts/vps_transcribe.py` remotely over SSH
3. Return the JSON result and delete the remote audio file

The VPS must have passwordless SSH access configured and `scripts/vps_transcribe.py` deployed to `VPS_SCRIPT`. See [VPS setup](#vps-setup) below.

---

## Installation

```bash
git clone https://github.com/pilomeida/SpeechToText-App.git
cd SpeechToText-App

python3 -m venv venv
source venv/bin/activate
pip install torch --index-url https://download.pytorch.org/whl/cpu  # skip if GPU available
pip install -r requirements.txt

cp .env.example .env
# edit .env and add your HF_TOKEN
```

---

## Running

```bash
source venv/bin/activate
python3 src/app.py
```

Or register as a desktop app (creates a launcher in your app menu):

```bash
# Edit speech-to-text.desktop to point to your install path, then:
cp speech-to-text.desktop ~/.local/share/applications/
```

---

## Usage

### Brain Dump tab

1. Click **Start** — recording begins immediately
2. Click **Pause / Resume** as needed
3. Click **Stop** — a save dialog appears; choose filename and folder
4. Transcription runs in the background; the Saved Sessions tab shows progress
5. Click the finished session card to open the Markdown file

### Call Recording tab

1. Click **Start** — mic + system audio (speaker output) are both recorded
2. The app minimises to the system tray automatically
3. Click **Stop** (in the tray menu or when you restore the window)
4. A save dialog appears; choose filename and folder
5. Transcription runs in the background with speaker diarisation

### Saved Sessions tab

- Cards show filename and destination folder
- **Amber** = transcribing in background
- **White** = done (click to open the file)
- **Red** = transcription failed — click **Retry** to rerun or **✕** to dismiss

---

## VPS Setup

On the remote server:

```bash
# Install system deps
apt install python3 python3-venv ffmpeg

# Create the venv and install dependencies
mkdir -p ~/stt && cd ~/stt
python3 -m venv venv
source venv/bin/activate
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install whisperx faster-whisper python-dotenv

# Copy the transcription script
scp scripts/vps_transcribe.py root@YOUR_VPS:/root/stt/vps_transcribe.py

# Add HF_TOKEN to the VPS .env
echo "HF_TOKEN=hf_your_token" > ~/stt/.env
```

Ensure passwordless SSH from the laptop:

```bash
ssh-copy-id root@YOUR_VPS
```

---

## Project structure

```
src/
  app.py            — main window, tab layout, single-instance lock
  tab_dump.py       — Brain Dump tab
  tab_call.py       — Call Recording tab
  tab_saved.py      — Saved Sessions tab
  session_store.py  — shared in-memory + on-disk session state
  audio.py          — PulseAudio recording (mic + loopback for system audio)
  transcribe.py     — local and remote (VPS) transcription via WhisperX
  format.py         — Markdown transcript formatting
  session.py        — Brain Dump clip/session dataclasses
  save_dialog.py    — filename + folder save dialog
  notify.py         — libnotify desktop notifications
  tray.py           — system tray icon via pystray
scripts/
  vps_transcribe.py — WhisperX script deployed to the VPS
assets/
  icon.png          — app icon
```

---

## Key libraries

| Library | Purpose |
|---|---|
| [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) | Modern Tkinter UI framework |
| [WhisperX](https://github.com/m-bain/whisperX) | Fast Whisper + word-level alignment |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) | CTranslate2 Whisper backend used by WhisperX |
| [pyannote.audio](https://github.com/pyannote/pyannote-audio) | Speaker diarisation (via WhisperX) |
| [pystray](https://github.com/moses-palmer/pystray) | System tray icon |
| [send2trash](https://github.com/arsenetar/send2trash) | Safe audio file cleanup after transcription |
| [python-dotenv](https://github.com/theskumar/python-dotenv) | `.env` config loading |

---

## License

MIT
