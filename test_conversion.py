"""Test script to verify the converter works."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent / "src"))

from midi_to_it.converter import MidiToItConverter, auto_output_path
from midi_to_it.gui import main as gui_main

def test_midi_parsing():
    """Test MIDI parsing with a simple test."""
    print("Testing MIDI parsing...")
    
    # Create a simple test MIDI file if none exists
    test_midi = Path("test.mid")
    if not test_midi.exists():
        print("Creating test MIDI file...")
        import mido
        from mido import Message, MidiFile, MidiTrack
        
        mid = MidiFile(ticks_per_beat=480)
        track = MidiTrack()
        mid.tracks.append(track)
        
        # Add some notes
        track.append(Message('program_change', program=0, time=0))  # Piano
        track.append(Message('note_on', note=60, velocity=64, time=0))  # C4
        track.append(Message('note_off', note=60, velocity=64, time=480))  # Quarter note
        track.append(Message('note_on', note=64, velocity=64, time=0))  # E4
        track.append(Message('note_off', note=64, velocity=64, time=480))  # Quarter note
        track.append(Message('note_on', note=67, velocity=64, time=0))  # G4
        track.append(Message('note_off', note=67, velocity=64, time=480))  # Quarter note
        track.append(Message('note_on', note=72, velocity=64, time=0))  # C5
        track.append(Message('note_off', note=72, velocity=64, time=480))  # Quarter note
        
        mid.save(test_midi)
        print(f"Created {test_midi}")
    
    # Test conversion
    converter = MidiToItConverter()
    output_path = auto_output_path(test_midi, "midi_to_it")
    
    def progress(msg, pct):
        print(f"[{pct*100:5.1f}%] {msg}")
    
    converter.set_progress_callback(progress)
    result = converter.convert(test_midi, output_path)
    
    if result.success:
        print(f"SUCCESS! Converted to: {result.output_path}")
        print(f"Stats: {result.stats}")
        return True
    else:
        print(f"FAILED: {result.error_message}")
        return False

if __name__ == "__main__":
    success = test_midi_parsing()
    sys.exit(0 if success else 1)