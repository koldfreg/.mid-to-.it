"""Conversion logic - orchestrates MIDI parsing, SoundFont extraction, and IT writing."""
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Callable
import threading
import queue

from .midi_parser import parse_midi, ParsedMidi, get_programs_used
from .soundfont_extractor import SoundFontExtractor, get_default_soundfont_path, download_fluidr3_gm
from .it_writer import write_it_file, ItWriter


@dataclass
class ConversionResult:
    """Result of a conversion operation."""
    success: bool
    output_path: Optional[Path] = None
    error_message: str = ""
    stats: dict = None


class MidiToItConverter:
    """Convert MIDI files to IT modules with SoundFont samples."""
    
    def __init__(self, soundfont_path: Optional[Path] = None):
        self.soundfont_path = soundfont_path or get_default_soundfont_path()
        self.extractor = SoundFontExtractor(self.soundfont_path)
        self._progress_callback: Optional[Callable[[str, float], None]] = None
    
    def set_progress_callback(self, callback: Callable[[str, float], None]):
        """Set callback for progress updates: callback(message, progress_0_to_1)."""
        self._progress_callback = callback
    
    def _progress(self, message: str, progress: float):
        if self._progress_callback:
            self._progress_callback(message, progress)
    
    def convert(self, midi_path: Path, output_path: Path, song_name: str = "Converted MIDI") -> ConversionResult:
        """
        Convert MIDI file to IT module.

        Args:
            midi_path: Path to input .mid file
            output_path: Path to output .it file
            song_name: Name stored inside the IT module

        Returns:
            ConversionResult with success status and details
        """
        try:
            self._progress("Parsing MIDI file...", 0.1)
            parsed = parse_midi(midi_path)
            
            programs = get_programs_used(parsed)
            if not programs and not any(n.channel == 9 for n in parsed.notes):
                return ConversionResult(
                    success=False,
                    error_message="No programs/instruments found in MIDI file"
                )
            
            self._progress(f"Found {len(programs)} programs: {programs}", 0.2)
            self._progress("Loading SoundFont...", 0.3)
            
            if not self.soundfont_path.exists():
                self._progress("Downloading FluidR3_GM.sf2...", 0.35)
                if not download_fluidr3_gm(self.soundfont_path, 
                    lambda cur, tot: self._progress(f"Downloading... {cur/tot*100:.0f}%", 0.35 + cur/tot*0.15)):
                    return ConversionResult(
                        success=False,
                        error_message="Failed to download SoundFont"
                    )
                self.extractor = SoundFontExtractor(self.soundfont_path)
            
            self._progress("Extracting samples from SoundFont...", 0.5)
            presets = self.extractor.extract_programs(programs)
            
            if not presets:
                detail = self.extractor.last_error
                message = "Failed to extract samples from SoundFont."
                if detail:
                    message = f"{message} FluidSynth reported: {detail}"
                return ConversionResult(
                    success=False,
                    error_message=message
                )
            
            self._progress(f"Extracted samples for {len(presets)} programs", 0.7)
            
            drum_notes = sorted({n.pitch for n in parsed.notes if n.channel == 9})
            if drum_notes:
                self._progress(f"Extracting {len(drum_notes)} drum sounds...", 0.75)
                drum_presets = self.extractor.extract_drums(drum_notes)
                presets.update({128 + note: p for note, p in drum_presets.items()})
            
            self._progress("Writing IT file...", 0.8)
            
            writer = write_it_file(output_path, parsed, presets, song_name=song_name)
            
            self._progress("Conversion complete!", 1.0)
            
            return ConversionResult(
                success=True,
                output_path=output_path,
                stats={
                    "notes": len(parsed.notes),
                    "programs": len(programs),
                    "samples": sum(len(p.samples) for p in presets.values()),
                    "patterns": len(writer.module.patterns)
                }
            )
            
        except Exception as e:
            return ConversionResult(
                success=False,
                error_message=f"Conversion failed: {str(e)}"
            )


class ItToMidiConverter:
    """Convert IT modules to MIDI files (note data only, no samples)."""
    
    def __init__(self):
        self._progress_callback: Optional[Callable[[str, float], None]] = None
    
    def set_progress_callback(self, callback: Callable[[str, float], None]):
        self._progress_callback = callback
    
    def _progress(self, message: str, progress: float):
        if self._progress_callback:
            self._progress_callback(message, progress)
    
    def convert(self, it_path: Path, output_path: Path, song_name: str = "Converted MIDI") -> ConversionResult:
        """
        Convert IT module to MIDI file.

        Note: This extracts note data only. Samples cannot be stored in MIDI.
        The output MIDI uses General MIDI program numbers.
        """
        try:
            self._progress("Reading IT file...", 0.2)
            
            # For now, we need to parse IT file
            # This is a placeholder - full IT parsing is complex
            # We'll use libxmp or similar if available
            
            self._progress("IT → MIDI conversion not yet implemented", 0.5)
            
            return ConversionResult(
                success=False,
                error_message="IT → MIDI conversion not yet implemented. Requires IT file parser."
            )
            
        except Exception as e:
            return ConversionResult(
                success=False,
                error_message=f"Conversion failed: {str(e)}"
            )


def get_downloads_folder() -> Path:
    """Get the user's Downloads folder."""
    import os
    if os.name == 'nt':  # Windows
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 
                               r'Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders') as key:
                downloads = winreg.QueryValueEx(key, '{374DE290-123F-4565-9164-39C4925E467B}')[0]
                return Path(downloads)
        except Exception:
            pass
        return Path.home() / "Downloads"
    else:  # Linux/macOS
        # Try XDG user dirs
        xdg_dirs = Path.home() / ".config" / "user-dirs.dirs"
        if xdg_dirs.exists():
            for line in xdg_dirs.read_text().splitlines():
                if line.startswith("XDG_DOWNLOAD_DIR"):
                    path = line.split("=")[1].strip().strip('"').replace("$HOME", str(Path.home()))
                    return Path(path)
        return Path.home() / "Downloads"


def auto_output_path(input_path: Path, direction: str) -> Path:
    """Generate automatic output path in Downloads folder."""
    downloads = get_downloads_folder()
    stem = input_path.stem
    if direction == "midi_to_it":
        return downloads / f"{stem}.it"
    else:
        return downloads / f"{stem}.mid"


if __name__ == "__main__":
    # Test
    import sys
    if len(sys.argv) > 1:
        midi_path = Path(sys.argv[1])
        output_path = auto_output_path(midi_path, "midi_to_it")
        
        def progress(msg, pct):
            print(f"[{pct*100:5.1f}%] {msg}")
        
        converter = MidiToItConverter()
        converter.set_progress_callback(progress)
        result = converter.convert(midi_path, output_path)
        
        if result.success:
            print(f"Success! Output: {result.output_path}")
            print(f"Stats: {result.stats}")
        else:
            print(f"Failed: {result.error_message}")
