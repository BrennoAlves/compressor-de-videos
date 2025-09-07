#!/usr/bin/env bash
set -euo pipefail

echo "Instalando ffmpeg via apt..."
sudo apt update
sudo apt install -y ffmpeg
echo "Concluído."

