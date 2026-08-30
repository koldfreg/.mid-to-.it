"""Conversion logic - orchestrates MIDI parsing, SoundFont extraction, and IT writing."""
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Callable, List, Tuple
import struct
import threading
import queue

import mido
from mido import Message, MetaMessage, MidiFile, MidiTrack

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
    """Convert IT modules to MIDI files (notes, CC, tempo, programs)."""
    
    def __init__(self):
        self._progress_callback: Optional[Callable[[str, float], None]] = None
    
    def set_progress_callback(self, callback: Callable[[str, float], None]):
        self._progress_callback = callback
    
    def _progress(self, message: str, progress: float):
        if self._progress_callback:
            self._progress_callback(message, progress)
    
    def convert(self, it_path: Path, output_path: Path, song_name: str = "Converted MIDI", ticks_per_beat: int = 480) -> ConversionResult:
        """
        Convert IT module to MIDI file.

        Args:
            it_path: Path to input .it file
            output_path: Path to output .mid file
            ticks_per_beat: MIDI ticks per beat (default 480)

        Returns:
            ConversionResult with success status and details
        """
        try:
            self._progress("Reading IT file...", 0.1)
            
            with open(it_path, 'rb') as f:
                data = f.read()
            
            if len(data) < 192:
                return ConversionResult(
                    success=False,
                    error_message="File too small to be a valid IT file"
                )
            
            # Parse header
            magic = data[0:4]
            if magic != b'IMPM':
                return ConversionResult(
                    success=False,
                    error_message="Not a valid IT file (missing IMPM magic)"
                )
            
            song_name = data[4:30].decode('ascii', 'ignore').strip('\x00')
            num_orders = struct.unpack('<H', data[32:34])[0]
            num_instruments = struct.unpack('<H', data[34:36])[0]
            num_samples = struct.unpack('<H', data[36:38])[0]
            num_patterns = struct.unpack('<H', data[38:40])[0]
            
            # Speed/tempo at offsets 51-52 in header
            initial_speed = data[51]
            initial_tempo = data[52]
            
            # Read order list
            order_list = list(data[192:192+num_orders])
            
            # Read parapointers
            offset = 192 + num_orders
            inst_ptrs = []
            for i in range(num_instruments):
                inst_ptrs.append(struct.unpack('<I', data[offset:offset+4])[0])
                offset += 4
            sample_ptrs = []
            for i in range(num_samples):
                sample_ptrs.append(struct.unpack('<I', data[offset:offset+4])[0])
                offset += 4
            pat_ptrs = []
            for i in range(num_patterns):
                pat_ptrs.append(struct.unpack('<I', data[offset:offset+4])[0])
                offset += 4
            
            self._progress("Parsing patterns...", 0.3)
            
            # Parse all patterns
            patterns = {}
            for pat_idx, ptr in enumerate(pat_ptrs):
                if ptr >= len(data):
                    continue
                pat_len = struct.unpack('<H', data[ptr:ptr+2])[0]
                pat_rows = struct.unpack('<H', data[ptr+2:ptr+4])[0]
                payload = data[ptr+8:ptr+8+pat_len]
                patterns[pat_idx] = self._parse_pattern(payload, pat_rows)
            
            self._progress("Converting to MIDI...", 0.6)
            
            # Build MIDI events from patterns in order
            events = self._build_midi_events(
                patterns, order_list, num_patterns, initial_tempo, initial_speed, ticks_per_beat
            )
            
            self._progress("Writing MIDI file...", 0.8)
            
            # Write MIDI file
            mid = MidiFile(ticks_per_beat=ticks_per_beat)
            track = MidiTrack()
            mid.tracks.append(track)
            
            # Sort events by tick
            events.sort(key=lambda e: e[0])
            
            current_tempo = initial_tempo
            pending_notes = {}  # (channel, note) -> (tick, velocity)
            
            for tick, event_type, *args in events:
                if event_type == 'tempo':
                    tempo_val = args[0]
                    if tempo_val != current_tempo:
                        track.append(MetaMessage('set_tempo', tempo=mido.bpm2tempo(tempo_val), time=tick))
                        current_tempo = tempo_val
                elif event_type == 'program':
                    channel, program = args
                    track.append(Message('program_change', channel=channel, program=program, time=tick))
                elif event_type == 'note_on':
                    channel, note, velocity = args
                    track.append(Message('note_on', channel=channel, note=note, velocity=velocity, time=tick))
                    pending_notes[(channel, note)] = (tick, velocity)
                elif event_type == 'note_off':
                    channel, note = args
                    track.append(Message('note_off', channel=channel, note=note, time=tick))
                    pending_notes.pop((channel, note), None)
                elif event_type == 'cc':
                    channel, cc_number, value = args
                    track.append(Message('control_change', channel=channel, control=cc_number, value=value, time=tick))
            
            # Close any remaining notes
            for (channel, note), (start_tick, velocity) in list(pending_notes.items()):
                track.append(Message('note_off', channel=channel, note=note, time=0))
            
            mid.save(output_path)
            
            stats = {
                "patterns": len(patterns),
                "orders": num_orders,
                "instruments": num_instruments,
                "samples": num_samples,
            }
            
            self._progress("Conversion complete!", 1.0)
            
            return ConversionResult(
                success=True,
                output_path=output_path,
                stats=stats
            )
            
        except Exception as e:
            return ConversionResult(
                success=False,
                error_message=f"IT → MIDI conversion failed: {str(e)}"
            )
    
    def _parse_pattern(self, payload: bytes, num_rows: int) -> List[List[dict]]:
        """Parse packed IT pattern data into a list of rows, each row being a list of channel events."""
        rows = []
        idx = 0
        for _ in range(num_rows):
            row = [None] * 64
            while idx < len(payload):
                ch_byte = payload[idx]
                idx += 1
                if ch_byte == 0:
                    break
                ch_num = (ch_byte & 0x7F) - 1
                if ch_num < 0 or ch_num >= 64:
                    continue
                if idx >= len(payload):
                    break
                mask = payload[idx]
                idx += 1
                event = {}
                if mask & 0x01:
                    if idx >= len(payload):
                        break
                    event['note'] = payload[idx]
                    idx += 1
                if mask & 0x02:
                    if idx >= len(payload):
                        break
                    event['instrument'] = payload[idx]
                    idx += 1
                if mask & 0x04:
                    if idx >= len(payload):
                        break
                    event['volume'] = payload[idx]
                    idx += 1
                if mask & 0x08:
                    if idx >= len(payload):
                        break
                    effect = payload[idx]
                    idx += 1
                    if idx >= len(payload):
                        break
                    effect_param = payload[idx]
                    idx += 1
                    event['effect'] = effect
                    event['effect_param'] = effect_param
                row[ch_num] = event
            rows.append(row)
        return rows
    
    def _build_midi_events(self, patterns: dict, order_list: list, num_patterns: int,
                           initial_tempo: int, initial_speed: int, ticks_per_beat: int) -> List[Tuple[int, str, ...]]:
        """Build a list of MIDI events from IT patterns.
        
        Returns list of (absolute_tick, event_type, *args) tuples.
        """
        events = []
        
        # Standard IT timing: 24 ticks per beat
        it_ticks_per_beat = 24
        midi_ticks_per_row = (initial_speed / it_ticks_per_beat) * ticks_per_beat
        midi_ticks_per_row = max(1, round(midi_ticks_per_row))
        
        current_tempo = initial_tempo
        current_program = [0] * 16
        active_notes = {}  # (channel, note) -> (row, velocity)
        
        absolute_row = 0
        
        for order_idx, pat_idx in enumerate(order_list):
            if pat_idx >= num_patterns:
                continue
            if pat_idx not in patterns:
                continue
            
            pattern = patterns[pat_idx]
            
            for row_idx, row in enumerate(pattern):
                row_abs_tick = absolute_row * midi_ticks_per_row
                
                for ch_num, event in enumerate(row):
                    if event is None:
                        continue
                    
                    midi_channel = ch_num % 16
                    
                    # Handle effects
                    if 'effect' in event:
                        effect = event['effect']
                        param = event.get('effect_param', 0)
                        
                        if effect == ord('T'):  # Set tempo
                            if param >= 32:
                                current_tempo = param
                                events.append((row_abs_tick, 'tempo', current_tempo))
                        elif effect == ord('A'):  # Set speed
                            if param > 0:
                                new_speed = param
                                midi_ticks_per_row = (new_speed / it_ticks_per_beat) * ticks_per_beat
                                midi_ticks_per_row = max(1, round(midi_ticks_per_row))
                        elif effect == ord('P'):  # Pan
                            pan_value = int(param * 127 / 64)
                            events.append((row_abs_tick, 'cc', midi_channel, 10, max(0, min(127, pan_value))))
                        elif effect == ord('H'):  # Vibrato/modulation
                            events.append((row_abs_tick, 'cc', midi_channel, 1, param))
                    
                    # Handle note
                    if 'note' in event:
                        note = event['note']
                        if note == 254:  # Note off
                            # Note off all active notes on this channel
                            for (ch, n), (r, vel) in list(active_notes.items()):
                                if ch == midi_channel:
                                    events.append((row_abs_tick, 'note_off', ch, n))
                                    del active_notes[(ch, n)]
                        elif note == 255:  # Empty
                            continue
                        else:
                            # Note on
                            midi_note = max(0, min(127, note - 1))
                            velocity = event.get('volume', 100)
                            if velocity is None:
                                velocity = 100
                            velocity = max(0, min(127, velocity))
                            
                            # Note off any previous note on same channel+note
                            if (midi_channel, midi_note) in active_notes:
                                events.append((row_abs_tick, 'note_off', midi_channel, midi_note))
                            
                            events.append((row_abs_tick, 'note_on', midi_channel, midi_note, velocity))
                            active_notes[(midi_channel, midi_note)] = (row_idx, velocity)
                    
                    # Handle instrument/program change
                    if 'instrument' in event:
                        inst = event['instrument']
                        # Map IT instrument to GM program (simplified)
                        program = max(0, min(127, inst - 1))
                        current_program[midi_channel] = program
                        events.append((row_abs_tick, 'program', midi_channel, program))
                
                absolute_row += 1
        
        return events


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


def _sanitize_filename(name: str) -> str:
    """Remove characters that are problematic for file systems and trackers."""
    import re
    # Replace spaces and special characters with underscores
    name = re.sub(r'[^\w\-_\.]', '_', name)
    # Collapse multiple underscores
    name = re.sub(r'_+', '_', name)
    # Remove leading/trailing underscores and dots
    name = name.strip('_.')
    # Ensure it's not empty
    if not name:
        name = "output"
    return name


def auto_output_path(input_path: Path, direction: str) -> Path:
    """Generate automatic output path in Downloads folder."""
    downloads = get_downloads_folder()
    stem = _sanitize_filename(input_path.stem)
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
