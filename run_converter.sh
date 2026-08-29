#!/bin/bash
# MIDI to IT Converter Launcher Script
# Works on Linux and macOS

# Get the directory where this script is located
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

# Check for virtual environment and activate if present
if [ -f "venv/bin/activate" ]; then
    echo "Activating virtual environment..."
    source venv/bin/activate
elif [ -f ".venv/bin/activate" ]; then
    echo "Activating virtual environment..."
    source .venv/bin/activate
fi

# Check if required dependencies are installed
if ! python -c "import PySide6" 2>/dev/null; then
    echo "Error: PySide6 not found. Please install dependencies:"
    echo "    pip install -e ."
    exit 1
fi

if ! python -c "import mido" 2>/dev/null; then
    echo "Error: mido not found. Please install dependencies:"
    echo "    pip install -e ."
    exit 1
fi

# Check for fluidsynth (needed for SoundFont extraction)
if ! command -v fluidsynth &> /dev/null; then
    echo "Warning: fluidsynth not found. SoundFont extraction will not work."
    echo "Please install fluidsynth using your package manager:"
    echo "  Ubuntu/Debian: sudo apt-get install fluidsynth"
    echo "  Fedora: sudo dnf install fluidsynth"
    echo "  Arch: sudo pacman -S fluidsynth"
    echo ""
    echo "The converter will still run but MIDI→IT conversion will fail."
    echo ""
fi

# Run the GUI application
echo "Starting MIDI ↔ IT Converter..."
python -m midi_to_it.gui