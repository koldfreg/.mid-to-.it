@echo off
REM MIDI to IT Converter Launcher Script for Windows

REM Get the directory where this script is located
set "SCRIPT_DIR=%~dp0"
cd /d "%SCRIPT_DIR%"

REM Check if we're in a virtual environment and activate if present
if exist "venv\Scripts\activate" (
    echo Activating virtual environment...
    call venv\Scripts\activate
) else if exist ".venv\Scripts\activate" (
    echo Activating virtual environment...
    call .venv\Scripts\activate
)

REM Check if required dependencies are installed
python -c "import PySide6" 2>nul
if errorlevel 1 (
    echo Error: PySide6 not found. Please install dependencies:
    echo     pip install -e .
    pause
    exit /b 1
)

python -c "import mido" 2>nul
if errorlevel 1 (
    echo Error: mido not found. Please install dependencies:
    echo     pip install -e .
    pause
    exit /b 1
)

REM Check for fluidsynth (needed for SoundFont extraction)
where fluidsynth >nul 2>&1
if errorlevel 1 (
    echo Warning: fluidsynth not found. SoundFont extraction will not work.
    echo Please install fluidsynth from: https://www.fluidsynth.org/
    echo.
    echo The converter will still run but MIDI->IT conversion will fail.
    echo.
)

REM Run the GUI application
echo Starting MIDI ^<-> IT Converter...
python -m midi_to_it.gui
pause