"""
Setup script for building MID2IT on macOS using py2app.
"""
from setuptools import setup
import sys

# Check if py2app is available
try:
    import py2app
except ImportError:
    print("py2app is not installed. Install it with:")
    print("  pip install py2app")
    sys.exit(1)

APP = ['run_gui.py']
DATA_FILES = [
    ('', ['MID2IT_logo.png', 'checkmark.svg']),
]
OPTIONS = {
    'argv_emulation': True,
    'iconfile': 'MID2IT_logo.png',
    'packages': [
        'mido',
        'mido.ports',
        'mido.sockets',
        'numpy',
        'fluidsynth',
        'PySide6',
    ],
    'includes': [
        'sip',
        'shiboken6',
    ],
    'excludes': [],
    'resources': ['MID2IT_logo.png', 'checkmark.svg'],
}

setup(
    name='MID2IT',
    version='1.0',
    description='MIDI ↔ IT Converter',
    app=APP,
    data_files=DATA_FILES,
    options={'py2app': OPTIONS},
    setup_requires=['py2app'],
)
