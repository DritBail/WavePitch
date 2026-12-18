#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
PY=$(command -v python3.11 || command -v python3.10 || command -v python3)
[ -d .venv ] || "$PY" -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm --clean --onedir --windowed --noupx --name WavePitch \
  --collect-all basic_pitch \
  --add-data "idiomas:idiomas" --add-data "recursos:recursos" --add-data "acerca_de.json:." \
  --collect-data librosa --collect-data resampy --collect-data pretty_midi \
  app.py
# Copia editable junto al ejecutable: idiomas, imagen de bienvenida y datos de contacto.
cp -r idiomas recursos acerca_de.json dist/WavePitch/
echo "Listo: dist/WavePitch"
