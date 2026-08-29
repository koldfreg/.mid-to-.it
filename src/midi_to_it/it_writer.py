"""IT file writer - creates Impulse Tracker (.it) module files from parsed MIDI data."""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
import struct
import zlib
import math
from collections import defaultdict

from .midi_parser import ParsedMidi, MidiNote, MidiCC
from .soundfont_extractor import Sf2Preset, Sf2Sample


# IT Format Constants
IT_MAGIC = b'IMPM'
IT_VERSION = 0x0200  # v2.00
IT_FILE_TYPE = 0x0001  # Module file

# Channel pan positions (0-64, 32=center)
DEFAULT_PAN = 32

# Note mapping: IT notes are stored as 1 = C-0 through 120 = B-9.
IT_NOTE_OFF = 254
IT_NOTE_EMPTY = 255

# Effect commands (IT format)
EFFECT_NONE = 0
EFFECT_VOLUME = ord('V')  # Volume (0-64)
EFFECT_PAN = ord('P')     # Pan (0-64)
EFFECT_PITCH_SLIDE_UP = ord('U')
EFFECT_PITCH_SLIDE_DOWN = ord('D')
EFFECT_PORTAMENTO = ord('G')
EFFECT_VIBRATO = ord('H')
EFFECT_TREMOLO = ord('R')
EFFECT_ARPEGGIO = ord('J')
EFFECT_SAMPLE_OFFSET = ord('O')
EFFECT_PATTERN_JUMP = ord('B')
EFFECT_PATTERN_BREAK = ord('D')
EFFECT_SET_SPEED = ord('A')
EFFECT_SET_TEMPO = ord('T')
EFFECT_FINE_VOLSLIDE_UP = ord('G')  # With parameter
EFFECT_FINE_VOLSLIDE_DOWN = ord('H')


@dataclass
class ItSample:
    """IT sample structure."""
    filename: str = ""           # 12 bytes, DOS 8.3 format
    flags: int = 0               # IT sample flags: 1=data, 2=16-bit, 16=loop, etc.
    default_volume: int = 64     # 0-64
    global_volume: int = 64      # 0-64
    name: str = ""               # 26 bytes
    convert: int = 1             # 1=signed PCM data
    default_pan: int = 32        # 0-64
    length: int = 0              # Sample length in samples
    loop_start: int = 0
    loop_end: int = 0
    c5speed: int = 8363          # Sample rate at middle C (8363 = 44100 * 2^( (60-45)/12 ) / 256)
    sustain_loop_start: int = 0
    sustain_loop_end: int = 0
    sample_pointer: int = 0      # File offset (set during write)
    vibrato_speed: int = 0
    vibrato_depth: int = 0
    vibrato_rate: int = 0
    vibrato_waveform: int = 0
    data: bytes = b''            # Raw sample data (16-bit signed PCM)


@dataclass
class ItInstrument:
    """IT instrument structure."""
    filename: str = ""           # 12 bytes
    name: str = ""               # 26 bytes
    flags: int = 0
    num_samples: int = 0
    # Sample mapping: note (0-119) -> (sample_index, note_offset)
    keyboard: list[tuple[int, int]] = field(default_factory=lambda: [(0, 0)] * 120)
    # Envelopes
    vol_env: list[tuple[int, int]] = field(default_factory=list)  # (tick, value)
    pan_env: list[tuple[int, int]] = field(default_factory=list)
    pitch_env: list[tuple[int, int]] = field(default_factory=list)
    vol_env_num_points: int = 0
    pan_env_num_points: int = 0
    pitch_env_num_points: int = 0
    vol_sustain_point: int = 0
    vol_loop_start: int = 0
    vol_loop_end: int = 0
    pan_sustain_point: int = 0
    pan_loop_start: int = 0
    pan_loop_end: int = 0
    pitch_sustain_point: int = 0
    pitch_loop_start: int = 0
    pitch_loop_end: int = 0
    vol_type: int = 0
    pan_type: int = 0
    pitch_type: int = 0
    vibrato_speed: int = 0
    vibrato_depth: int = 0
    vibrato_rate: int = 0
    vibrato_waveform: int = 0
    fadeout: int = 0


@dataclass
class ItPattern:
    """IT pattern - 64 rows x 64 channels (compressed)."""
    rows: int = 64
    channels: int = 64
    data: bytes = b''  # Compressed pattern data


@dataclass
class ItPatternEvent:
    """One tracker event placed in a pattern cell."""
    note: Optional[int] = None
    sample: Optional[int] = None
    volume: Optional[int] = None
    effect: Optional[int] = None
    effect_param: int = 0


@dataclass
class ItModule:
    """Complete IT module structure."""
    song_name: str = "Untitled"      # 26 bytes
    pattern_highlight: int = 0
    num_orders: int = 0
    num_instruments: int = 0
    num_samples: int = 0
    num_patterns: int = 0
    cwtv: int = IT_VERSION
    cmwt: int = 0x0214  # Made with tracker version
    flags: int = 0x0009  # Stereo + linear slides; instrument mode intentionally off.
    special: int = 0
    global_volume: int = 128
    mix_volume: int = 48
    initial_speed: int = 6
    initial_tempo: int = 125
    pan_separation: int = 128
    pitch_wheel_depth: int = 0
    message_length: int = 0
    message_offset: int = 0
    message: str = ""
    channel_pan: list[int] = field(default_factory=lambda: [DEFAULT_PAN] * 64)
    channel_volume: list[int] = field(default_factory=lambda: [64] * 64)
    orders: list[int] = field(default_factory=list)
    instruments: list[ItInstrument] = field(default_factory=list)
    samples: list[ItSample] = field(default_factory=list)
    patterns: list[ItPattern] = field(default_factory=list)
    sample_data: bytes = b''


class ItWriter:
    """Write IT module files."""
    
    def __init__(self):
        self.module = ItModule()
        self.program_sample_indices: dict[int, int] = {}
    
    def build_from_midi(self, parsed: ParsedMidi, presets: dict[int, Sf2Preset],
                        rows_per_pattern: int = 64, ticks_per_row: int = None,
                        song_name: str = "Converted MIDI"):
        """
        Build IT module from parsed MIDI and extracted SoundFont samples.

        Args:
            parsed: ParsedMidi object
            presets: Dict of program -> Sf2Preset
            rows_per_pattern: Pattern length (default 64)
            ticks_per_row: MIDI ticks per pattern row (auto-calculated if None)
            song_name: Name stored inside the IT module
        """
        # Calculate ticks per row based on tempo
        if ticks_per_row is None:
            # Default: 6 rows per beat at the MIDI's tempo
            ticks_per_row = max(1, parsed.ticks_per_beat // 6)

        self.ticks_per_row = ticks_per_row
        self.rows_per_pattern = rows_per_pattern

        # Set module basics
        self.module.song_name = song_name
        self.module.initial_tempo = (
            int(parsed.tempo_changes[0].bpm)
            if parsed.tempo_changes and parsed.tempo_changes[0].tick == 0
            else 125
        )
        self.module.initial_speed = 6
        
        # Build samples and instruments from presets
        self._build_samples_and_instruments(presets)
        
        # Build patterns from MIDI notes
        self._build_patterns(parsed)
        
        # Build order list
        self.module.orders = list(range(len(self.module.patterns)))
        self.module.num_orders = len(self.module.orders)
        self.module.num_patterns = len(self.module.patterns)
        self.module.num_instruments = len(self.module.instruments)
        self.module.num_samples = len(self.module.samples)
    
    def _build_samples_and_instruments(self, presets: dict[int, Sf2Preset]):
        """Create IT samples from SoundFont presets.

        SchismTracker is happiest with simple sample-mode modules here. Pattern
        instrument bytes point directly at sample numbers, so we avoid writing
        partial IT instrument headers that trackers may ignore.
        """
        self.module.instruments = []
        self.module.samples = []
        self.program_sample_indices = {}
        
        for program in sorted(presets.keys()):
            preset = presets[program]
            first_sample_index = len(self.module.samples) + 1

            for sf2_sample in preset.samples:
                it_sample = ItSample()
                it_sample.name = sf2_sample.name[:26]
                it_sample.filename = f"SMP{len(self.module.samples):03d}.ITS"[:12]
                it_sample.default_volume = 64
                it_sample.global_volume = 64
                it_sample.default_pan = 32
                it_sample.length = len(sf2_sample.data) // 2  # 16-bit = 2 bytes per sample
                it_sample.loop_start = max(0, min(sf2_sample.loop_start, it_sample.length))
                it_sample.loop_end = max(it_sample.loop_start, min(sf2_sample.loop_end, it_sample.length))
                it_sample.c5speed = self._midi_note_to_c5speed(sf2_sample.root_key, sf2_sample.sample_rate)
                
                flags = 0x01 | 0x02  # Has sample data + 16-bit sample.
                if it_sample.loop_end > it_sample.loop_start:
                    flags |= 0x10
                it_sample.flags = flags
                it_sample.convert = 1
                
                it_sample.data = sf2_sample.data
                it_sample.sample_pointer = 0  # Will be set during write
                
                self.module.samples.append(it_sample)

            if len(self.module.samples) >= first_sample_index:
                self.program_sample_indices[program] = first_sample_index
    
    def _midi_note_to_c5speed(self, root_key: int, sample_rate: int) -> int:
        """Convert MIDI root key and sample rate to IT C5Speed."""
        # C5Speed is the playback frequency for tracker note C-5. If the
        # sample root key is MIDI 60 (C-5), this is simply the sample rate.
        ratio = 2 ** ((60 - root_key) / 12.0)
        c5speed = int(sample_rate * ratio)
        return max(1, min(0xFFFFFFFF, c5speed))
    
    def _effective_volume(self, velocity: int, cc7: int, cc11: int) -> int:
        """Combine note velocity with CC 7 (channel volume) and CC 11 (expression)."""
        effective = int(velocity * cc7 / 127 * cc11 / 127)
        return max(0, min(64, round(effective * 64 / 127)))
    
    def _cc_at(self, channel_ccs: list[MidiCC], cc_number: int, tick: int, default: int = 0) -> int:
        """Get the value of a MIDI CC at a given tick."""
        value = default
        for cc in channel_ccs:
            if cc.cc_number == cc_number:
                if cc.tick <= tick:
                    value = cc.value
                else:
                    break
            elif cc.tick > tick:
                break
        return value
    
    def _cc_to_effect(self, cc_number: int, value: int) -> tuple[Optional[int], int]:
        """Map a MIDI CC event to an IT effect command + parameter."""
        if cc_number in (7, 11):
            return EFFECT_VOLUME, max(0, min(64, round(value * 64 / 127)))
        if cc_number == 10:
            return EFFECT_PAN, max(0, min(64, round(value * 64 / 127)))
        if cc_number == 1:
            return EFFECT_VIBRATO, max(0, min(64, value // 2))
        return None, 0
    
    def _apply_initial_cc(self, event: ItPatternEvent, channel_ccs: list[MidiCC], tick: int):
        """Apply CC state at a tick as initial effects on a note-on event."""
        pan = self._cc_at(channel_ccs, 10, tick, 64)
        if pan != 64:
            event.effect = EFFECT_PAN
            event.effect_param = max(0, min(64, round(pan * 64 / 127)))
            return
        
        mod = self._cc_at(channel_ccs, 1, tick, 0)
        if mod > 0:
            event.effect = EFFECT_VIBRATO
            event.effect_param = max(0, min(64, mod // 2))
    
    def _build_patterns(self, parsed: ParsedMidi):
        """Convert MIDI notes/CCs to IT patterns."""
        if not parsed.notes:
            return
        
        ticks_per_row = self.ticks_per_row
        rows_per_pattern = self.rows_per_pattern
        total_rows = (parsed.total_ticks + ticks_per_row - 1) // ticks_per_row + 1
        num_patterns = max(1, (total_rows + rows_per_pattern - 1) // rows_per_pattern)
        max_rows = num_patterns * rows_per_pattern
        
        ccs_by_channel: dict[int, list[MidiCC]] = defaultdict(list)
        for cc in parsed.ccs:
            ccs_by_channel[cc.channel].append(cc)
        for ch_ccs in ccs_by_channel.values():
            ch_ccs.sort(key=lambda c: c.tick)
        
        cc_events: dict[tuple[int, int], list[MidiCC]] = defaultdict(list)
        for ch, ch_ccs in ccs_by_channel.items():
            for cc in ch_ccs:
                row = cc.tick // ticks_per_row
                if row < max_rows:
                    cc_events[(row, ch)].append(cc)
        
        grid: list[list[Optional[ItPatternEvent]]] = [
            [None] * 64 for _ in range(max_rows)
        ]
        active_until = [-1] * 64
        note_end_rows: list[tuple[int, int]] = []
        
        for note in parsed.notes:
            if note.channel == 9:
                sample_index = self.program_sample_indices.get(128 + note.pitch, 0)
            else:
                sample_index = self.program_sample_indices.get(note.program, 0)
            if not sample_index:
                continue
            
            start_row = note.start_tick // ticks_per_row
            end_row = max(start_row + 1, (note.end_tick + ticks_per_row - 1) // ticks_per_row)
            channel = self._assign_it_channel(note.channel, start_row, end_row, active_until)
            if channel is None:
                continue
            
            note_end_rows.append((end_row, channel))
            ch_ccs = ccs_by_channel.get(note.channel, [])
            
            cc7 = self._cc_at(ch_ccs, 7, note.start_tick, 127)
            cc11 = self._cc_at(ch_ccs, 11, note.start_tick, 127)
            volume = self._effective_volume(note.velocity, cc7, cc11)
            
            event = ItPatternEvent(
                note=max(1, min(120, note.pitch + 1)),
                sample=sample_index,
                volume=volume,
            )
            self._apply_initial_cc(event, ch_ccs, note.start_tick)
            
            existing = grid[start_row][channel]
            if existing is not None and existing.note is None:
                existing.note = event.note
                existing.sample = event.sample
                existing.volume = event.volume
                if existing.effect is None:
                    existing.effect = event.effect
                    existing.effect_param = event.effect_param
            else:
                grid[start_row][channel] = event
            
            for row in range(start_row + 1, min(end_row, max_rows)):
                ccs_here = cc_events.get((row, note.channel), [])
                if not ccs_here:
                    continue
                
                ev = grid[row][channel]
                if ev is None:
                    ev = ItPatternEvent()
                    grid[row][channel] = ev
                
                if ev.note is not None and ev.note != IT_NOTE_OFF:
                    continue
                
                for cc in ccs_here:
                    if cc.cc_number in (7, 11):
                        tick = row * ticks_per_row
                        cc7 = self._cc_at(ch_ccs, 7, tick, 127)
                        cc11 = self._cc_at(ch_ccs, 11, tick, 127)
                        ev.volume = self._effective_volume(note.velocity, cc7, cc11)
                    elif cc.cc_number in (10, 1):
                        effect, param = self._cc_to_effect(cc.cc_number, cc.value)
                        if effect is not None:
                            ev.effect = effect
                            ev.effect_param = param
        
        for end_row, channel in note_end_rows:
            if end_row < max_rows:
                ev = grid[end_row][channel]
                if ev is None:
                    grid[end_row][channel] = ItPatternEvent(note=IT_NOTE_OFF)
                elif ev.note is None:
                    ev.note = IT_NOTE_OFF
        
        for (row, ch), ccs in cc_events.items():
            if grid[row][ch] is not None:
                continue
            for cc in ccs:
                if cc.cc_number in (10, 1):
                    effect, param = self._cc_to_effect(cc.cc_number, cc.value)
                    if effect is not None:
                        grid[row][ch] = ItPatternEvent(effect=effect, effect_param=param)
                        break
        
        tempo_events = []
        for tc in parsed.tempo_changes:
            row = tc.tick // ticks_per_row
            if 0 <= row < max_rows:
                tempo_events.append((row, int(tc.bpm)))
        tempo_events.sort()
        
        for row, bpm in tempo_events:
            if row < max_rows:
                for ch in range(64):
                    ev = grid[row][ch]
                    if ev is None:
                        grid[row][ch] = ItPatternEvent(effect=EFFECT_SET_TEMPO, effect_param=max(32, min(255, round(bpm))))
                        break
                    elif ev.note is None and ev.effect is None:
                        ev.effect = EFFECT_SET_TEMPO
                        ev.effect_param = max(32, min(255, round(bpm)))
                        break
        
        for pat_idx in range(num_patterns):
            pattern = ItPattern(rows=rows_per_pattern, channels=64)
            start = pat_idx * rows_per_pattern
            stop = start + rows_per_pattern
            pattern.data = self._pack_pattern_rows(grid[start:stop])
            self.module.patterns.append(pattern)

    def _assign_it_channel(
        self,
        midi_channel: int,
        start_row: int,
        end_row: int,
        active_until: list[int],
    ) -> Optional[int]:
        """Assign a MIDI note to a free IT channel so chords are preserved."""
        preferred = [midi_channel * 4 + voice for voice in range(4)]
        preferred = [ch for ch in preferred if ch < 64]
        fallback = [ch for ch in range(64) if ch not in preferred]

        for channel in preferred + fallback:
            if active_until[channel] <= start_row:
                active_until[channel] = end_row
                return channel
        return None
    
    def _build_pattern_data(self, pat_idx: int, notes_by_channel: dict, 
                           ccs_by_channel: dict, parsed: ParsedMidi) -> bytes:
        """Build compressed pattern data for one pattern."""
        start_tick = pat_idx * self.rows_per_pattern * self.ticks_per_row
        end_tick = start_tick + self.rows_per_pattern * self.ticks_per_row
        
        # For each row, build channel data. Blank rows are significant in IT
        # pattern streams, so keep every row and terminate each one with zero.
        row_data = []
        
        for row in range(self.rows_per_pattern):
            row_tick = start_tick + row * self.ticks_per_row
            next_row_tick = row_tick + self.ticks_per_row
            
            # Channel data for this row
            channels = []
            
            for ch in range(64):  # IT supports 64 channels
                ch_data = self._get_channel_row_data(
                    ch, row_tick, next_row_tick, 
                    notes_by_channel.get(ch, []),
                    ccs_by_channel.get(ch, [])
                )
                if ch_data:
                    channels.append((ch, ch_data))
            
            row_data.append(channels)
        
        # Compress pattern data (IT format)
        return self._compress_pattern(row_data)
    
    def _get_channel_row_data(self, channel: int, row_tick: int, next_row_tick: int,
                             notes: list[MidiNote], ccs: list[MidiCC]) -> Optional[bytes]:
        """Get packed field bytes for one channel at one row."""
        # Find note starting at this row
        note_at_row = None
        for note in notes:
            if note.start_tick >= row_tick and note.start_tick < next_row_tick:
                note_at_row = note
                break
        
        # Find CCs at this row
        ccs_at_row = [cc for cc in ccs if cc.tick >= row_tick and cc.tick < next_row_tick]
        
        if not note_at_row and not ccs_at_row:
            return None
        
        mask = 0
        note_byte = IT_NOTE_EMPTY
        sample_index = 0
        vol_pan = 0
        effect = 0
        effect_param = 0
        
        if note_at_row:
            sample_index = self.program_sample_indices.get(note_at_row.program, 0)
            if not sample_index:
                return None
            mask |= 0x01  # Note present
            note_byte = max(1, min(120, note_at_row.pitch + 1))
            mask |= 0x02  # Sample number present
            mask |= 0x04  # Volume column present
            vol_pan = max(0, min(64, round(note_at_row.velocity * 64 / 127)))
        
        # Handle CCs - map to IT effects
        for cc in ccs_at_row:
            if cc.cc_number == 7:  # Volume
                mask |= 0x04
                vol_pan = max(0, min(64, round(cc.value * 64 / 127)))
            elif cc.cc_number == 10:  # Pan
                mask |= 0x08  # Effect column
                effect = EFFECT_PAN
                effect_param = max(0, min(64, round(cc.value * 64 / 127)))
            elif cc.cc_number == 11:  # Expression
                mask |= 0x04
                vol_pan = max(0, min(64, round(cc.value * 64 / 127)))
            elif cc.cc_number == 64:  # Sustain pedal
                # Could map to volume envelope sustain
                pass
            elif cc.cc_number == 1:  # Modulation wheel -> vibrato
                mask |= 0x08
                effect = EFFECT_VIBRATO
                effect_param = cc.value // 8  # Scale down
        
        # Pack into bytes
        data = bytearray()
        
        if mask & 0x01:
            data.append(note_byte)
        if mask & 0x02:
            data.append(sample_index)
        if mask & 0x04:
            data.append(vol_pan)
        if mask & 0x08:
            data.append(effect)
            data.append(effect_param)
        
        return bytes([mask]) + bytes(data)
    
    def _compress_pattern(self, row_data: list) -> bytes:
        """Pack pattern data in IT's channel/mask stream format."""
        rows: list[list[Optional[ItPatternEvent]]] = []
        for row_channels in row_data:
            row: list[Optional[ItPatternEvent]] = [None] * 64
            for channel, packed in row_channels:
                row[channel] = self._event_from_packed_channel_data(packed)
            rows.append(row)

        return self._pack_pattern_rows(rows)

    def _event_from_packed_channel_data(self, packed: bytes) -> ItPatternEvent:
        """Convert the legacy internal cell format to an event object."""
        mask = packed[0]
        pos = 1
        event = ItPatternEvent()

        if mask & 0x01:
            event.note = packed[pos]
            pos += 1
        if mask & 0x02:
            event.sample = packed[pos]
            pos += 1
        if mask & 0x04:
            event.volume = packed[pos]
            pos += 1
        if mask & 0x08:
            event.effect = packed[pos]
            event.effect_param = packed[pos + 1]

        return event

    def _pack_pattern_rows(self, rows: list[list[Optional[ItPatternEvent]]]) -> bytes:
        """Pack pattern rows in IT's channel/mask stream format."""
        payload = bytearray()
        
        for row in rows:
            for ch_num, event in enumerate(row[:64]):
                if event is None:
                    continue

                mask = 0
                fields = bytearray()
                if event.note is not None:
                    mask |= 0x01
                    fields.append(event.note)
                if event.sample is not None:
                    mask |= 0x02
                    fields.append(event.sample)
                if event.volume is not None:
                    mask |= 0x04
                    fields.append(event.volume)
                if event.effect is not None:
                    mask |= 0x08
                    fields.append(event.effect)
                    fields.append(event.effect_param)

                payload.append((ch_num + 1) | 0x80)
                payload.append(mask)
                payload.extend(fields)
            payload.append(0)

        if len(payload) > 0xFFFF:
            raise ValueError("IT pattern data is too large")

        return struct.pack('<HHI', len(payload), len(rows), 0) + bytes(payload)
    
    def write(self, output_path: Path):
        """Write IT module to file."""
        # Calculate file offsets
        self._calculate_offsets()
        
        with open(output_path, 'wb') as f:
            # Write header
            self._write_header(f)
            
            # Write order list
            f.write(bytes(self.module.orders))
            
            # Write instrument parapointers
            for inst in self.module.instruments:
                f.write(struct.pack('<I', inst.file_offset))
            
            # Write sample parapointers
            for samp in self.module.samples:
                f.write(struct.pack('<I', samp.header_offset))

            # IT parapointers are 32-bit absolute file offsets.
            for pat in self.module.patterns:
                f.write(struct.pack('<I', pat.file_offset))
            
            # Write patterns
            for pat in self.module.patterns:
                f.write(pat.data)
            
            # Write instruments
            for inst in self.module.instruments:
                self._write_instrument(f, inst)
            
            # Write samples
            for samp in self.module.samples:
                self._write_sample(f, samp)
            
            # Write sample data
            for samp in self.module.samples:
                f.write(samp.data)
    
    def _calculate_offsets(self):
        """Calculate file offsets for all structures."""
        offset = 0
        
        # Header size
        header_size = self._header_size()
        offset += header_size
        
        # Order list
        offset += self.module.num_orders
        
        # Instrument parapointers (4 bytes each)
        offset += self.module.num_instruments * 4
        
        # Sample parapointers (4 bytes each)
        offset += self.module.num_samples * 4

        # Pattern parapointers (4 bytes each)
        offset += self.module.num_patterns * 4
        
        # Patterns
        for pat in self.module.patterns:
            pat.file_offset = offset
            offset += len(pat.data)
        
        # Instruments
        for inst in self.module.instruments:
            inst.file_offset = offset
            offset += self._instrument_size(inst)
        
        # Samples
        for samp in self.module.samples:
            samp.header_offset = offset
            offset += self._sample_header_size()
        
        # Sample data
        for samp in self.module.samples:
            samp.sample_pointer = offset
            offset += len(samp.data)
    
    def _header_size(self) -> int:
        return 0xC0  # Standard IT header size
    
    def _instrument_size(self, inst: ItInstrument) -> int:
        # Bytes emitted by _write_instrument before its envelope points.
        base = 311
        env_size = (inst.vol_env_num_points + inst.pan_env_num_points + inst.pitch_env_num_points) * 4
        return base + env_size
    
    def _sample_header_size(self) -> int:
        return 0x50  # Standard IT sample header
    
    def _write_header(self, f):
        """Write IT file header."""
        # Magic
        f.write(IT_MAGIC)
        
        # Song name (26 bytes)
        f.write(self.module.song_name.encode('ascii', 'ignore')[:26].ljust(26, b'\x00'))
        
        # Pattern highlight, num_orders, num_instruments, num_samples, num_patterns
        f.write(struct.pack('<HHHHH', 
            self.module.pattern_highlight,
            self.module.num_orders,
            self.module.num_instruments,
            self.module.num_samples,
            self.module.num_patterns
        ))
        
        # Version info
        f.write(struct.pack('<HH', self.module.cwtv, self.module.cmwt))
        
        # Flags, special, global_volume, mix_volume, initial_speed, initial_tempo
        f.write(struct.pack('<HHBBBB',
            self.module.flags,
            self.module.special,
            self.module.global_volume,
            self.module.mix_volume,
            self.module.initial_speed,
            self.module.initial_tempo
        ))
        
        # Pan separation, pitch wheel depth, message length, message offset
        f.write(struct.pack('<BBHI',
            self.module.pan_separation,
            self.module.pitch_wheel_depth,
            self.module.message_length,
            self.module.message_offset
        ))
        
        # Reserved (4 bytes)
        f.write(b'\x00' * 4)
        
        # Channel pan (64 bytes)
        for pan in self.module.channel_pan[:64]:
            f.write(struct.pack('B', pan & 0x7F))
        
        # Channel volume (64 bytes)
        for vol in self.module.channel_volume[:64]:
            f.write(struct.pack('B', vol))
    
    def _write_instrument(self, f, inst: ItInstrument):
        """Write instrument header."""
        # Magic
        f.write(b'IMPI')
        
        # DOS filename (12 bytes)
        f.write(inst.filename.encode('ascii', 'ignore')[:12].ljust(12, b'\x00'))
        
        # Instrument name (26 bytes)
        f.write(inst.name.encode('ascii', 'ignore')[:26].ljust(26, b'\x00'))
        
        # Flags, num_samples
        f.write(struct.pack('<HI', inst.flags, inst.num_samples))
        
        # Keyboard mapping (120 * 2 bytes = 240 bytes)
        for note in range(120):
            sample_idx, note_offset = inst.keyboard[note]
            f.write(struct.pack('<BB', sample_idx, note_offset & 0xFF))
        
        # Envelope data (simplified)
        # Volume envelope
        f.write(struct.pack('<BBBBB',
            inst.vol_env_num_points,
            inst.vol_sustain_point,
            inst.vol_loop_start,
            inst.vol_loop_end,
            inst.vol_type
        ))
        
        # Pan envelope
        f.write(struct.pack('<BBBBB',
            inst.pan_env_num_points,
            inst.pan_sustain_point,
            inst.pan_loop_start,
            inst.pan_loop_end,
            inst.pan_type
        ))
        
        # Pitch envelope
        f.write(struct.pack('<BBBBB',
            inst.pitch_env_num_points,
            inst.pitch_sustain_point,
            inst.pitch_loop_start,
            inst.pitch_loop_end,
            inst.pitch_type
        ))
        
        # Vibrato
        f.write(struct.pack('<BBBB',
            inst.vibrato_speed,
            inst.vibrato_depth,
            inst.vibrato_rate,
            inst.vibrato_waveform
        ))
        
        # Fadeout
        f.write(struct.pack('<H', inst.fadeout))
        
        # Reserved
        f.write(b'\x00' * 2)
        
        # Envelope points (4 bytes each: tick, value)
        for tick, value in inst.vol_env:
            f.write(struct.pack('<HH', tick, value))
        for tick, value in inst.pan_env:
            f.write(struct.pack('<HH', tick, value))
        for tick, value in inst.pitch_env:
            f.write(struct.pack('<HH', tick, value))
    
    def _write_sample(self, f, samp: ItSample):
        """Write sample header."""
        # Magic
        f.write(b'IMPS')
        
        # DOS filename (12 bytes)
        f.write(samp.filename.encode('ascii', 'ignore')[:12].ljust(12, b'\x00'))
        
        # Reserved byte, global volume, flags, default volume, name (26 bytes).
        # The IT sample header has a 1-byte reserved field (offset 16) between
        # the 12-byte DOS filename and the global volume. SchismTracker's
        # it_sample struct (fmt/its.c) reads exactly this: id, filename, zero,
        # gvl, flags, vol, name, ... Dropping the reserved byte shifts every
        # following field by one and makes trackers see no data bit -> silence.
        f.write(struct.pack('<BBBB', 0, samp.global_volume, samp.flags, samp.default_volume))
        f.write(samp.name.encode('ascii', 'ignore')[:26].ljust(26, b'\x00'))
        
        # Loop positions and playback rate are 32-bit fields in IT. A rendered
        # sample routinely exceeds the 16-bit range (65,535 samples).
        f.write(struct.pack('<BBIIII',
            samp.convert,
            samp.default_pan,
            samp.length,
            samp.loop_start,
            samp.loop_end,
            samp.c5speed
        ))
        
        # Sustain loop
        f.write(struct.pack('<II', samp.sustain_loop_start, samp.sustain_loop_end))
        
        # Sample pointer (4 bytes)
        f.write(struct.pack('<I', samp.sample_pointer))
        
        # Vibrato
        f.write(struct.pack('<BBBB',
            samp.vibrato_speed,
            samp.vibrato_depth,
            samp.vibrato_rate,
            samp.vibrato_waveform
        ))

        # The body above (with the reserved byte restored) is exactly 80 bytes,
        # matching the standard IT sample header size, so no padding is needed.
        # Keeping the on-disk header at 80 bytes is essential: _calculate_offsets
        # advances 80 bytes per sample header, and any extra bytes here would
        # drift every subsequent header (and its sample data) out of alignment.
        f.write(b'\x00' * (self._sample_header_size() - 80))
        

def write_it_file(output_path: Path, parsed: ParsedMidi, presets: dict[int, Sf2Preset], song_name: str = "Converted MIDI"):
    """Convenience function to write IT file."""
    writer = ItWriter()
    writer.build_from_midi(parsed, presets, song_name=song_name)
    writer.write(output_path)
    return writer


if __name__ == "__main__":
    # Test with dummy data
    from .midi_parser import ParsedMidi, MidiNote
    from .soundfont_extractor import Sf2Preset, Sf2Sample
    
    parsed = ParsedMidi()
    parsed.notes = [
        MidiNote(60, 100, 0, 480, 0, 0),
        MidiNote(64, 100, 480, 960, 0, 0),
        MidiNote(67, 100, 960, 1440, 0, 0),
    ]
    parsed.total_ticks = 1440
    parsed.ticks_per_beat = 480
    parsed.programs_used = {0}
    
    # Dummy preset
    sample = Sf2Sample(
        name="Test Piano",
        sample_rate=44100,
        data=b'\x00\x00' * 44100,  # 1 second of silence
        loop_start=0,
        loop_end=44100,
        root_key=60
    )
    preset = Sf2Preset(bank=0, preset=0, name="Acoustic Grand Piano", samples=[sample])
    presets = {0: preset}
    
    write_it_file(Path("test.it"), parsed, presets)
    print("Test IT file written")
