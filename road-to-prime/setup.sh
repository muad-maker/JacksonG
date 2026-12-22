#!/bin/bash
# Installiert alles für die Road-to-Prime-Pipeline (idempotent).
set -e
cd "$(dirname "$0")"
command -v ffmpeg >/dev/null || (apt-get update && apt-get install -y ffmpeg)
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q openai-whisper numpy pillow
# Whisper-Modell vorab laden
.venv/bin/python -c "import whisper; whisper.load_model('small')"
(cd motion && npm install --no-audit --no-fund)
.venv/bin/python grade/make_luts.py
.venv/bin/python grade/make_sfx.py
echo "Road to Prime: Setup fertig."

# KI-Hochskalierung (Real-ESRGAN general x4v3) für komprimiertes Material
mkdir -p models
for m in realesr-general-x4v3 realesr-general-wdn-x4v3; do
  [ -f models/$m.pth ] || curl -sL -o models/$m.pth "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/$m.pth"
done
