"""MIDI parsing module - extracts notes, CC, tempo, program changes from MIDI files."""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
import mido


@dataclass
class MidiNote:
    """A single note event with timing and channel info."""
    pitch: int          # 0-127
    velocity: int       # 0-127
    start_tick: int     # Absolute tick position
    end_tick: int       # Absolute tick position (start + duration)
    channel: int        # 0-15
    program: int = 0    # Program number at note start


@dataclass
class MidiCC:
    """Control Change event."""
    cc_number: int      # 0-127
    value: int          # 0-127
    tick: int
    channel: int


@dataclass
class MidiProgramChange:
    """Program change event."""
    program: int        # 0-127
    tick: int
    channel: int


@dataclass
class TempoChange:
    """Tempo change event."""
    bpm: float
    tick: int


@dataclass
class TimeSignature:
    """Time signature event."""
    numerator: int
    denominator: int
    tick: int


@dataclass
class ParsedMidi:
    """Complete parsed MIDI data."""
    notes: list[MidiNote] = field(default_factory=list)
    ccs: list[MidiCC] = field(default_factory=list)
    program_changes: list[MidiProgramChange] = field(default_factory=list)
    tempo_changes: list[TempoChange] = field(default_factory=list)
    time_signatures: list[TimeSignature] = field(default_factory=list)
    ticks_per_beat: int = 480
    total_ticks: int = 0
    programs_used: set[int] = field(default_factory=set)


def parse_midi(file_path: Path) -> ParsedMidi:
    """Parse a MIDI file without rendering or converting its timing to seconds."""
    mid = mido.MidiFile(file_path)
    ticks_per_beat = mid.ticks_per_beat
    parsed = ParsedMidi(ticks_per_beat=ticks_per_beat)

    # MIDI tracks store delta times. Keep program state and open notes per track/channel.
    for track in mid.tracks:
        absolute_tick = 0
        current_program = [0] * 16
        open_notes: dict[tuple[int, int], list[tuple[int, int, int]]] = {}
        for msg in track:
            absolute_tick += msg.time

            if msg.type == "set_tempo":
                parsed.tempo_changes.append(
                    TempoChange(bpm=mido.tempo2bpm(msg.tempo), tick=absolute_tick)
                )
            elif msg.type == "time_signature":
                parsed.time_signatures.append(TimeSignature(
                    numerator=msg.numerator,
                    denominator=msg.denominator,
                    tick=absolute_tick,
                ))
            elif msg.type == "program_change":
                current_program[msg.channel] = msg.program
                parsed.program_changes.append(MidiProgramChange(
                    program=msg.program,
                    tick=absolute_tick,
                    channel=msg.channel,
                ))
                parsed.programs_used.add(msg.program)
            elif msg.type == "control_change":
                parsed.ccs.append(MidiCC(
                    cc_number=msg.control,
                    value=msg.value,
                    tick=absolute_tick,
                    channel=msg.channel
                ))
            elif msg.type == "note_on" and msg.velocity > 0:
                key = (msg.channel, msg.note)
                open_notes.setdefault(key, []).append(
                    (absolute_tick, msg.velocity, current_program[msg.channel])
                )
                parsed.programs_used.add(current_program[msg.channel])
            elif msg.type in ("note_off", "note_on"):
                key = (msg.channel, msg.note)
                pending = open_notes.get(key)
                if pending:
                    start_tick, velocity, program = pending.pop(0)
                    parsed.notes.append(MidiNote(
                        pitch=msg.note,
                        velocity=velocity,
                        start_tick=start_tick,
                        end_tick=max(start_tick + 1, absolute_tick),
                        channel=msg.channel,
                        program=program,
                    ))

        # Close malformed/unreleased notes at the end of their track.
        for (channel, pitch), pending in open_notes.items():
            for start_tick, velocity, program in pending:
                parsed.notes.append(MidiNote(
                    pitch=pitch,
                    velocity=velocity,
                    start_tick=start_tick,
                    end_tick=max(start_tick + 1, absolute_tick),
                    channel=channel,
                    program=program,
                ))

    # Sort all events by tick
    parsed.notes.sort(key=lambda n: n.start_tick)
    parsed.ccs.sort(key=lambda c: c.tick)
    parsed.program_changes.sort(key=lambda p: p.tick)
    parsed.tempo_changes.sort(key=lambda t: t.tick)

    if not parsed.tempo_changes:
        parsed.tempo_changes.append(TempoChange(bpm=120.0, tick=0))
    if not parsed.time_signatures:
        parsed.time_signatures.append(TimeSignature(numerator=4, denominator=4, tick=0))

    if parsed.notes:
        parsed.total_ticks = max(n.end_tick for n in parsed.notes)

    return parsed


def get_programs_used(parsed: ParsedMidi) -> list[int]:
    """Get sorted list of unique programs used in the MIDI."""
    return sorted(parsed.programs_used)


if __name__ == "__main__":
    # Quick test
    import sys
    if len(sys.argv) > 1:
        parsed = parse_midi(Path(sys.argv[1]))
        print(f"Ticks per beat: {parsed.ticks_per_beat}")
        print(f"Total ticks: {parsed.total_ticks}")
        print(f"Notes: {len(parsed.notes)}")
        print(f"CCs: {len(parsed.ccs)}")
        print(f"Program changes: {len(parsed.program_changes)}")
        print(f"Programs used: {get_programs_used(parsed)}")
        print(f"Tempo changes: {len(parsed.tempo_changes)}")
        for tc in parsed.tempo_changes:
            print(f"  Tick {tc.tick}: {tc.bpm} BPM")