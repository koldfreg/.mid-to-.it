@echo off
REM Build script for Windows using PyInstaller

echo Building MIDI to IT Converter for Windows...

REM Clean previous builds
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist

REM Build with PyInstaller
pyinstaller --name "MIDI-to-IT-Converter" ^
    --windowed ^
    --onefile ^
    --add-data "src\midi_to_it;midi_to_it" ^
    --add-data "checkmark.svg;." ^
    --add-data "MID2IT_logo.png;." ^
    --hidden-import=mido ^
    --hidden-import=mido.ports ^
    --hidden-import=mido.sockets ^
    --hidden-import=numpy ^
    --hidden-import=fluidsynth ^
    --collect-all=mido ^
    --collect-all=numpy ^
    --icon=MID2IT_logo.png ^
    run_gui.py

if %ERRORLEVEL% neq 0 (
    echo Build failed!
    pause
    exit /b 1
)

echo Build complete! Executable is in dist\ folder.
pause
