# MIDI ↔ IT Converter

A Python GUI tool to convert MIDI files to Impulse Tracker (.IT) module files, preserving the musical content by extracting samples from a bundled SoundFont (FluidR3_GM.sf2).

## Features

- **Bidirectional conversion**: MIDI → IT (with samples), IT → MIDI (note data only)
- **XP-style interface**: Classic Windows XP look and feel
- **Automatic SoundFont handling**: Bundled FluidR3_GM.sf2 with automatic download if missing
- **Smart sample extraction**: Extracts only the instruments actually used in the MIDI file
- **CC support**: Exports volume, pan, expression, and modulation wheel data
- **Auto-save**: Output files automatically saved to your Downloads folder
- **Progress tracking**: Real-time conversion progress with detailed statistics

## Requirements

- Python 3.10+
- Fluidsynth (for SoundFont sample extraction)
- Internet connection (for initial SoundFont download)

## Installation

1. Clone or download this repository
2. Install Fluidsynth:
   ```bash
   # Ubuntu/Debian
   sudo apt-get install fluidsynth
   
   # Fedora
   sudo dnf install fluidsynth
   
   # Arch Linux
   sudo pacman -S fluidsynth
   ```
3. Install Python dependencies:
   ```bash
   pip install -e .
   ```

## Usage

### GUI Mode
```bash
python -m midi_to_it.gui
```

### Command Line Mode
```bash
python -m midi_to_it.converter input.mid
```
This will create `input.it` in your Downloads folder.

## How It Works

### MIDI → IT Conversion
1. Parses the MIDI file to extract notes, CC events, program changes, and tempo
2. Identifies which General MIDI programs (instruments) are used
3. Loads the FluidR3_GM.sf2 SoundFont and extracts samples for those programs
4. Quantizes MIDI events to tracker rows (64 rows per pattern)
5. Creates IT instruments with envelopes and maps samples to keyboard
6. Writes a complete .IT file with patterns, instruments, and embedded samples

### IT → MIDI Conversion
Currently extracts note data and program changes only (full IT parsing planned for future versions).

## Output Location

Converted files are automatically saved to your system's Downloads folder:
- Linux: `~/Downloads/`
- Windows: `%USERPROFILE%\Downloads`
- macOS: `~/Downloads`

## Supported Trackers

The generated .IT files should work in:
- OpenMPT
- SchismTracker
- MilkyTracker
- FamiTracker (with IT import)
- Any tracker supporting Impulse Tracker format

## Notes

- **First run**: Will download FluidR3_GM.sf2 (~140 MB) - this happens only once
- **Sample quality**: Uses the General MIDI SoundFont for authentic instrument sounds
- **Timing**: Preserves original MIDI timing through tempo-aware quantization
- **Limitations**: IT → MIDI conversion currently limited to note data only

## Troubleshooting

### "fluidsynth not found" error
Install fluidsynth using your package manager (see Requirements above).

### Conversion fails silently
Check that:
1. You have write permissions to your Downloads folder
2. The input file is a valid MIDI/IT file
3. You have sufficient disk space (SoundFont is ~140 MB)

### No sound in output IT file
Ensure your tracker is set to use the embedded samples (not external MIDI synthesis).

## License

MIT License - see LICENSE file for details.

## Acknowledgments

- FluidR3_GM.sf2: General MIDI SoundFont by FluidSynth project
- mido: MIDI parsing library
- pretty_midi: MIDI analysis library
- PySide6: Python Qt bindings
