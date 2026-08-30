# MID2IT

A Python GUI tool to convert MIDI files to Impulse Tracker (.IT) module files, preserving the musical content by extracting samples from a bundled SoundFont (FluidR3_GM.sf2).

> **⚠️ WORK IN PROGRESS** — This project is still under active development. Some features are incomplete or may not work correctly in all trackers. See [Known Issues](#known-issues) for details.

## Features

- **Bidirectional conversion**: MIDI → IT (with samples), IT → MIDI (notes, CC, tempo, programs)
- **Automatic SoundFont handling**: Bundled FluidR3_GM.sf2 with automatic download if missing
- **Smart sample extraction**: Extracts only the instruments actually used in the MIDI file
- **CC support**: Exports volume, pan, expression, and modulation wheel data
- **Auto-save**: Output files automatically saved to your Downloads folder
- **Progress tracking**: Real-time conversion progress with detailed statistics
- **Custom naming**: Set custom output filename and song name inside the IT module
- **Drag-and-drop**: Drop files directly onto the window for quick conversion
- **Batch conversion**: Select multiple files at once with CTRL+click via "Convert Multiple Files..." button
- **In-app help**: Documentation and troubleshooting built into the Help menu
- **Filename sanitization**: Automatically cleans filenames for tracker compatibility
- **Audio preview**: Listen to MIDI files before converting using FluidSynth
- **Portable builds**: Build scripts included for Windows, Linux, and macOS binaries
- **10 built-in themes**: From Windows XP to Cyber-Y2K, Vaporwave, Matrix, and more — toggleable from Settings → Themes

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

## Building Portable Binaries

### Linux
```bash
chmod +x build_linux.sh
./build_linux.sh
```

### Windows
```cmd
build_windows.bat
```

### macOS
```bash
chmod +x build_macos.sh
./build_macos.sh
```

The executable will be created in the `dist/` folder.

## Download

Pre-built binaries are available on SourceForge:

- **SourceForge project page**: https://sourceforge.net/projects/mid2it/
- **Windows**: `MID2IT.exe`
- **Linux**: `MID2IT` binary / `MID2IT-x86_64.AppImage`
- **macOS**: `MID2IT.app`

### Uploading to SourceForge

1. Build the binaries using the scripts in this repository
2. Go to your SourceForge project → **Files** tab
3. Click **Add Folder** and create a version folder, e.g. `MID2IT v1.0`
4. Click **Add Files** inside that folder and upload:
   - `dist/MID2IT.exe` (Windows)
   - `dist/MID2IT` (Linux binary)
   - `dist/MID2IT.app` or `.dmg` (macOS)
5. Publish the release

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
1. Parses the IT file header and pattern data
2. Extracts notes, instruments, CC effects, and tempo changes
3. Reconstructs MIDI timing from IT row positions
4. Writes a standard .MID file with all musical data preserved

## Output Location

Converted files are automatically saved to your system's Downloads folder:
- Linux: `~/Downloads/`
- Windows: `%USERPROFILE%\Downloads`
- macOS: `~/Downloads`

## Themes

The application includes 10 built-in themes accessible via **Settings → Themes**:

| Theme | Style |
|-------|-------|
| Windows 95/98 Classic | Teal background, gray frames, 16-color icons |
| Frutiger Aero | Glossy textures, glass windows, vibrant blues/greens |
| Cyber-Y2K (Matrix) | Black interface, glowing green terminal text |
| Vaporwave & Future Funk | Pastel pink/blue grids, 3D glitch art |
| Retro Anime / City Pop | Pastel landscapes, pixelated anime frames |
| Neumorphism / Liquid Metal | Chrome, silver, metallic 3D bubbles |
| Glitch Art & VHS | Scanlines, chromatic aberration, retro media skins |
| Windows XP Nostalgia | Bliss green hills, blue Luna taskbar |
| Early Web / GeoCities | Tile patterns, animated GIFs, pixelated fonts |
| Hardware Transparent | Frosted glass, iMac G3-style transparency |

## Screenshots

> **Note:** Screenshots are not yet included. Add your own captures to the `docs/screenshots/` folder and update the links below.

| Theme | Preview |
|-------|---------|
| Windows XP Nostalgia | `docs/screenshots/xp-nostalgia.png` |
| Cyber-Y2K (Matrix) | `docs/screenshots/cyber-y2k.png` |
| Vaporwave & Future Funk | `docs/screenshots/vaporwave.png` |

## Supported Trackers

The generated .IT files are tested and work in:
- **SchismTracker** ✓
- **MilkyTracker** ✓

May work in other trackers supporting Impulse Tracker format:
- OpenMPT
- FamiTracker (with IT import)
- Any IT v2.00 compatible tracker

## Known Issues

⚠️ **This is a work in progress. The following issues are known and may affect usability:**

### Critical
- **IT → MIDI conversion is basic** — Note data, programs, tempo, and basic CC are exported, but advanced effects and instrument data may not be fully preserved
- **MilkyTracker file loading** — Some users report "File cannot be loaded/invalid filename" errors when opening converted files directly in MilkyTracker's file browser. Workaround: use SchismTracker, or move files to paths without special characters/spaces. Filename sanitization is now applied automatically.

### Moderate
- **Sample data accuracy** — Extracted samples may not always perfectly match the original SoundFont due to looping/rendering approximations
- **CC effect limits** — Only one effect can be applied per note-on event; combined CC changes (e.g., pan + modulation simultaneously) may not all be preserved
- **Tempo effect placement** — If all 64 channels are occupied on a row, tempo effects may fail to insert. Bounds checking has been added to prevent crashes, but the underlying limitation remains.

### Minor
- **Large file sizes** — IT files with many samples can be very large (50+ MB for full songs)
- **No undo/redo** — GUI does not support conversion history
- **Windows compatibility** — Not tested on Windows; paths and Fluidsynth integration may need adjustments
- **Screenshots** — App screenshots are not yet included in this README. They will be added in a future update.

## Notes

- **First run**: Will download FluidR3_GM.sf2 (~140 MB) - this happens only once
- **Sample quality**: Uses the General MIDI SoundFont for authentic instrument sounds
- **Timing**: Preserves original MIDI timing through tempo-aware quantization
- **Filenames**: Special characters in filenames are automatically replaced with underscores for tracker compatibility
- **Preview**: Click the "Preview" button to listen to a MIDI file before converting (requires FluidSynth)
- **Builds**: Portable binaries can be built using the included scripts for Windows, Linux, and macOS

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

### "File cannot be loaded/invalid filename" in MilkyTracker
This is a known issue. Try:
1. Moving the .it file to a path without special characters or spaces
2. Using SchismTracker instead (fully supported)
3. Opening the file via File → Open rather than dragging into the window

## License

MIT License - see LICENSE file for details.

## Acknowledgments

- FluidR3_GM.sf2: General MIDI SoundFont by FluidSynth project
- mido: MIDI parsing library
- pretty_midi: MIDI analysis library
- PySide6: Python Qt bindings
