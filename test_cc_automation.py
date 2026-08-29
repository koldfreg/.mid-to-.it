"""Test CC automation in MIDI -> IT conversion."""
from pathlib import Path
import sys
import struct

sys.path.insert(0, str(Path(__file__).parent / "src"))

from midi_to_it.midi_parser import parse_midi
from midi_to_it.it_writer import write_it_file
from midi_to_it.soundfont_extractor import Sf2Preset, Sf2Sample


def create_cc_test_midi(path: Path):
    """Create a MIDI file with CC automation for testing."""
    import mido
    from mido import Message, MidiFile, MidiTrack

    mid = MidiFile(ticks_per_beat=480)
    track = MidiTrack()
    mid.tracks.append(track)

    track.append(Message('program_change', program=0, time=0))

    # Note 1: CC7=100, CC10=0, CC1=64 (pan takes priority over vibrato)
    track.append(Message('note_on', note=60, velocity=100, time=0))
    track.append(Message('control_change', control=7, value=100, time=0))
    track.append(Message('control_change', control=10, value=0, time=0))
    track.append(Message('control_change', control=1, value=64, time=0))
    track.append(Message('note_off', note=60, velocity=100, time=480))

    # Note 2: CC7=127, CC11=64 (half expression)
    track.append(Message('note_on', note=62, velocity=100, time=0))
    track.append(Message('control_change', control=7, value=127, time=0))
    track.append(Message('control_change', control=11, value=64, time=0))
    track.append(Message('note_off', note=62, velocity=100, time=480))

    # Note 3: CC7 changes mid-note (100 -> 60 at tick 240)
    track.append(Message('note_on', note=64, velocity=100, time=0))
    track.append(Message('control_change', control=7, value=100, time=0))
    track.append(Message('control_change', control=7, value=60, time=240))
    track.append(Message('note_off', note=64, velocity=100, time=480))

    # Note 4: CC10 changes mid-note (center -> right at tick 240)
    track.append(Message('note_on', note=65, velocity=100, time=0))
    track.append(Message('control_change', control=10, value=64, time=0))
    track.append(Message('control_change', control=10, value=100, time=240))
    track.append(Message('note_off', note=65, velocity=100, time=480))

    # Note 5: CC64 (sustain) - ignored, no crash
    track.append(Message('note_on', note=67, velocity=100, time=0))
    track.append(Message('control_change', control=64, value=127, time=0))
    track.append(Message('note_off', note=67, velocity=100, time=480))

    mid.save(path)


def read_it_patterns(path: Path):
    """Read IT file and return list of patterns with their events."""
    with open(path, 'rb') as f:
        data = f.read()

    assert data[0:4] == b'IMPM', f"Bad magic: {data[0:4]}"

    num_orders = struct.unpack_from('<H', data, 0x20)[0]
    num_instruments = struct.unpack_from('<H', data, 0x22)[0]
    num_samples = struct.unpack_from('<H', data, 0x24)[0]
    num_patterns = struct.unpack_from('<H', data, 0x26)[0]

    pat_ptr_offset = 0xC0 + num_orders + num_instruments * 4 + num_samples * 4
    pat_ptrs = [
        struct.unpack_from('<I', data, pat_ptr_offset + i * 4)[0]
        for i in range(num_patterns)
    ]

    patterns = []
    for ptr in pat_ptrs:
        if ptr == 0:
            patterns.append([])
            continue

        pat_len = struct.unpack_from('<H', data, ptr)[0]
        pat_rows = struct.unpack_from('<H', data, ptr + 2)[0]
        offset = ptr + 8
        payload = data[offset:offset + pat_len]

        events = []
        row_idx = 0
        pos = 0
        while pos < len(payload) and row_idx < pat_rows:
            b = payload[pos]
            pos += 1
            if b == 0:
                row_idx += 1
                continue

            ch_num = (b & 0x7F) - 1
            mask = payload[pos]
            pos += 1

            note = sample = volume = effect = None
            effect_param = 0

            if mask & 0x01:
                note = payload[pos]; pos += 1
            if mask & 0x02:
                sample = payload[pos]; pos += 1
            if mask & 0x04:
                volume = payload[pos]; pos += 1
            if mask & 0x08:
                effect = payload[pos]; effect_param = payload[pos + 1]; pos += 2

            events.append({
                'row': row_idx,
                'ch': ch_num,
                'note': note,
                'sample': sample,
                'volume': volume,
                'effect': effect,
                'effect_param': effect_param,
            })

        patterns.append(events)

    return patterns


def test_cc_automation():
    test_midi = Path("test_cc.mid")
    test_it = Path("test_cc.it")

    create_cc_test_midi(test_midi)

    parsed = parse_midi(test_midi)
    print(f"Parsed {len(parsed.notes)} notes, {len(parsed.ccs)} CCs")
    for note in parsed.notes:
        print(f"  Note {note.pitch} ch{note.channel} vel={note.velocity} "
              f"start={note.start_tick} end={note.end_tick}")
    for cc in parsed.ccs:
        print(f"  CC {cc.cc_number}={cc.value} ch{cc.channel} tick={cc.tick}")

    sample = Sf2Sample(
        name="Test Piano",
        sample_rate=44100,
        data=b'\x00\x00' * 44100,
        loop_start=0,
        loop_end=44100,
        root_key=60,
    )
    preset = Sf2Preset(bank=0, preset=0, name="Piano", samples=[sample])
    presets = {0: preset}

    writer = write_it_file(test_it, parsed, presets)
    patterns = read_it_patterns(test_it)

    print(f"\nIT patterns: {len(patterns)}")
    for i, pat in enumerate(patterns):
        print(f"Pattern {i}: {len(pat)} events")
        for ev in pat:
            if ev['note'] is not None or ev['effect'] is not None:
                print(f"  row={ev['row']} ch={ev['ch']} "
                      f"note={ev['note']} sample={ev['sample']} "
                      f"vol={ev['volume']} fx={ev['effect']}/{ev['effect_param']}")

    assert len(patterns) >= 1, "Should have at least 1 pattern"
    pat = patterns[0]

    note_events = [e for e in pat if e['note'] is not None and e['note'] < 254]
    assert len(note_events) == 5, f"Expected 5 note-ons, got {len(note_events)}"

    # Note 1 (C4, row 0): CC7=100, CC11=127, CC10=0 -> vol=39, EFFECT_PAN(80)/0
    n1 = note_events[0]
    assert n1['volume'] == 39, f"Note 1 vol: expected 39, got {n1['volume']}"
    assert n1['effect'] == 80 and n1['effect_param'] == 0, \
        f"Note 1 effect: expected 80/0, got {n1['effect']}/{n1['effect_param']}"

    # Note 2 (D4, row 6): CC7=127, CC11=64 -> vol=25, CC10=0 persists -> EFFECT_PAN(80)/0
    n2 = note_events[1]
    assert n2['volume'] == 25, f"Note 2 vol: expected 25, got {n2['volume']}"
    assert n2['effect'] == 80 and n2['effect_param'] == 0, \
        f"Note 2 effect: expected 80/0, got {n2['effect']}/{n2['effect_param']}"

    # Note 3 (E4, row 12): CC7=100, CC11=64 (persists) -> vol=20, CC10=0 -> EFFECT_PAN(80)/0
    n3 = note_events[2]
    assert n3['volume'] == 20, f"Note 3 vol: expected 20, got {n3['volume']}"
    assert n3['effect'] == 80 and n3['effect_param'] == 0, \
        f"Note 3 effect: expected 80/0, got {n3['effect']}/{n3['effect_param']}"

    # Note 4 (F4, row 21): CC7=60, CC11=64 -> vol=12, CC10=64 (center) -> CC1=64 persists -> EFFECT_VIBRATO(72)/32
    n4 = note_events[3]
    assert n4['volume'] == 12, f"Note 4 vol: expected 12, got {n4['volume']}"
    assert n4['effect'] == 72 and n4['effect_param'] == 32, \
        f"Note 4 effect: expected 72/32, got {n4['effect']}/{n4['effect_param']}"

    # Note 5 (G4, row 30): CC7=60, CC11=64 -> vol=12, CC10=100 persists -> EFFECT_PAN(80)/50
    n5 = note_events[4]
    assert n5['volume'] == 12, f"Note 5 vol: expected 12, got {n5['volume']}"
    assert n5['effect'] == 80 and n5['effect_param'] == 50, \
        f"Note 5 effect: expected 80/50, got {n5['effect']}/{n5['effect_param']}"

    # Mid-note CC7 change for Note 3 (row 12 -> rows 13-20)
    mid_vol_updates = [e for e in pat if e['ch'] == n3['ch']
                       and e['row'] > n3['row']
                       and e['row'] < 21
                       and e['volume'] is not None]
    assert len(mid_vol_updates) >= 1, \
        f"Should have mid-note volume update for CC7 change, got {len(mid_vol_updates)}"

    # Mid-note CC10 change for Note 4 (row 21 -> rows 22-29)
    mid_pan_updates = [e for e in pat if e['ch'] == n4['ch']
                       and e['row'] > n4['row']
                       and e['row'] < 30
                       and e['effect'] is not None]
    assert len(mid_pan_updates) >= 1, \
        f"Should have mid-note pan effect for CC10 change, got {len(mid_pan_updates)}"

    print("\nAll CC automation assertions passed!")
    return True


if __name__ == "__main__":
    try:
        success = test_cc_automation()
        sys.exit(0 if success else 1)
    except Exception as e:
        import traceback
        traceback.print_exc()
        sys.exit(1)
