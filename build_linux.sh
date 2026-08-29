#!/bin/bash
# Build script for Linux using PyInstaller

set -e

echo "Building MIDI to IT Converter for Linux..."

# Clean previous builds
rm -rf build dist

# Build with PyInstaller
pyinstaller \
    --name "midi-to-it-converter" \
    --windowed \
    --onefile \
    --add-data "src/midi_to_it:midi_to_it" \
    --add-data "checkmark.svg:." \
    --add-data "MID2IT_logo.png:." \
    --hidden-import=mido \
    --hidden-import=mido.ports \
    --hidden-import=mido.sockets \
    --hidden-import=numpy \
    --hidden-import=fluidsynth \
    --collect-all=mido \
    --collect-all=numpy \
    --icon=MID2IT_logo.png \
    run_gui.py

echo "Build complete! Executable is in dist/ folder."
