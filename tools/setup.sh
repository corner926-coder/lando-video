#!/bin/bash
# Installs the narrator (public-domain voice, OK for monetized videos)
set -e
pip install --break-system-packages -q piper-tts numpy pillow
mkdir -p ~/voice && cd ~/voice
[ -f vits-piper-en_US-john-medium/en_US-john-medium.onnx ] || curl -fsSL https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/vits-piper-en_US-john-medium.tar.bz2 | tar xj
echo "export VOICE=$HOME/voice/vits-piper-en_US-john-medium/en_US-john-medium.onnx"
