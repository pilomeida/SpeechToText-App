#!/bin/bash
# Run this once from your LAPTOP to set up the VPS transcription environment.
# Usage: bash scripts/setup_vps.sh <vps_user@vps_host> <hf_token>
# Example: bash scripts/setup_vps.sh root@1.2.3.4 hf_xxxxxxxxxxxx

set -e

TARGET="${1:?Usage: $0 <user@host> <hf_token>}"
HF_TOKEN="${2:?Usage: $0 <user@host> <hf_token>}"

echo "==> Setting up VPS at $TARGET"

# 1. Install system deps
ssh "$TARGET" "apt-get update -qq && apt-get install -y -qq python3 python3-pip python3-venv ffmpeg"

# 2. Create project dir
ssh "$TARGET" "mkdir -p ~/stt"

# 3. Upload vps_transcribe.py
rsync -az "$(dirname "$0")/vps_transcribe.py" "$TARGET:~/stt/vps_transcribe.py"
ssh "$TARGET" "chmod +x ~/stt/vps_transcribe.py"

# 4. Create venv and install dependencies
ssh "$TARGET" "
  python3 -m venv ~/stt/venv && \
  ~/stt/venv/bin/pip install --upgrade pip -q && \
  ~/stt/venv/bin/pip install whisperx faster-whisper pyannote.audio python-dotenv -q
"

# 5. Write HF token to .env on VPS
ssh "$TARGET" "echo 'HF_TOKEN=$HF_TOKEN' > ~/stt/.env && chmod 600 ~/stt/.env"

# 6. Patch vps_transcribe.py shebang to use venv python
ssh "$TARGET" "sed -i '1s|.*|#!/root/stt/venv/bin/python3|' ~/stt/vps_transcribe.py"

# 7. Smoke test
echo "==> Testing VPS installation..."
ssh "$TARGET" "~/stt/venv/bin/python3 -c 'import whisperx; print(\"whisperx OK\")'"

echo ""
echo "==> Done! Now add these lines to your laptop's .env:"
echo "    VPS_HOST=$(echo "$TARGET" | cut -d@ -f2)"
echo "    VPS_USER=$(echo "$TARGET" | cut -d@ -f1)"
echo "    VPS_SCRIPT=/root/stt/vps_transcribe.py"
echo "    VPS_AUDIO_DIR=/tmp/stt_audio"
