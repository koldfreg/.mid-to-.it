"""SoundFont sample extraction module - extracts samples for GM programs from .sf2 files."""
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
import struct
import wave
import io
import subprocess
import tempfile
import os
import shutil

import numpy as np


@dataclass
class Sf2Sample:
    """A sample extracted from a SoundFont."""
    name: str
    sample_rate: int
    data: bytes           # Raw 16-bit PCM data
    loop_start: int = 0   # Sample index
    loop_end: int = 0     # Sample index
    root_key: int = 60    # MIDI note for original pitch
    tuning: int = 0       # Cents offset (-50 to +50)


@dataclass
class Sf2Preset:
    """A SoundFont preset (instrument) with its samples."""
    bank: int
    preset: int           # 0-127 (GM program number)
    name: str
    samples: list[Sf2Sample] = None
    
    def __post_init__(self):
        if self.samples is None:
            self.samples = []


class SoundFontExtractor:
    """
    Extract samples from a SoundFont (.sf2) file for given GM program numbers.
    
    Uses fluidsynth command-line tool for reliable extraction.
    Falls back to manual SF2 parsing if fluidsynth unavailable.
    """
    
    def __init__(self, soundfont_path: Path):
        self.soundfont_path = Path(soundfont_path)
        self._presets_cache: dict[int, Sf2Preset] = {}
        self._fluidsynth_available = self._check_fluidsynth()
        self.last_error = ""
    
    def _check_fluidsynth(self) -> bool:
        """Check whether the FluidSynth executable is on PATH.

        Starting FluidSynth just to query its version is unreliable on systems
        without an audio server, and is unnecessary because rendering below
        reports a useful error if the executable is unusable.
        """
        return shutil.which("fluidsynth") is not None
    
    def extract_programs(self, programs: list[int]) -> dict[int, Sf2Preset]:
        """
        Extract samples for the given GM program numbers.
        
        Returns dict mapping program number -> Sf2Preset with samples.
        """
        if self._fluidsynth_available:
            return self._extract_with_fluidsynth(programs)
        else:
            return self._extract_manual(programs)
    
    def extract_drums(self, drum_notes: list[int]) -> dict[int, Sf2Preset]:
        """Extract individual drum samples for the given GM drum note numbers."""
        if not self._fluidsynth_available:
            return {}
        
        result = {}
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)
            for note in sorted(set(drum_notes)):
                midi_path = tmpdir / f"drum_{note:03d}.mid"
                self._create_drum_midi(midi_path, note)
                wav_path = tmpdir / f"drum_{note:03d}.wav"
                try:
                    subprocess.run([
                        'fluidsynth', '-ni',
                        '-R', '0', '-C', '0',
                        '-F', str(wav_path),
                        '-r', '44100',
                        str(self.soundfont_path),
                        str(midi_path)
                    ], capture_output=True, check=True, timeout=60)
                    
                    if wav_path.exists() and wav_path.stat().st_size > 44:
                        preset = self._wav_to_preset(128 + note, wav_path)
                        if preset and preset.samples:
                            result[note] = preset
                except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
                    continue
        
        return result
    
    def _create_drum_midi(self, path: Path, drum_note: int):
        """Create a MIDI file that triggers a single GM drum sound."""
        import mido
        
        mid = mido.MidiFile(ticks_per_beat=480)
        track = mido.MidiTrack()
        mid.tracks.append(track)
        
        track.append(mido.MetaMessage('set_tempo', tempo=500000, time=0))
        track.append(mido.Message('program_change', program=0, channel=9, time=0))
        hold_ticks = 3840
        track.append(mido.Message('note_on', note=drum_note, velocity=100, channel=9, time=0))
        track.append(mido.Message('note_off', note=drum_note, velocity=0, channel=9, time=hold_ticks))
        
        mid.save(path)
    
    def _extract_with_fluidsynth(self, programs: list[int]) -> dict[int, Sf2Preset]:
        """Extract samples using fluidsynth's dump feature."""
        result = {}
        errors = []
        
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)
            
            # Render each program into its OWN MIDI and WAV. Sharing one MIDI
            # that triggers every program would dump the full mixed performance
            # into every preset, so all instruments ended up sounding identical.
            for prog in programs:
                midi_path = tmpdir / f"test_{prog:03d}.mid"
                self._create_program_midi(midi_path, prog)
                wav_path = tmpdir / f"prog_{prog:03d}.wav"
                try:
                    subprocess.run([
                        'fluidsynth', '-ni',
                        '-R', '0', '-C', '0',
                        '-F', str(wav_path),
                        '-r', '44100',
                        str(self.soundfont_path),
                        str(midi_path)
                    ], capture_output=True, check=True, timeout=60)
                    
                    if wav_path.exists() and wav_path.stat().st_size > 44:
                        preset = self._wav_to_preset(prog, wav_path)
                        if preset:
                            result[prog] = preset
                            
                except subprocess.CalledProcessError as exc:
                    detail = exc.stderr.decode(errors="replace").strip()
                    errors.append(detail or f"FluidSynth exited with status {exc.returncode}")
                except subprocess.TimeoutExpired:
                    errors.append("FluidSynth timed out while rendering audio")
                    continue

        if not result:
            self.last_error = errors[0] if errors else "FluidSynth produced no readable audio"

        return result
    
    def _create_program_midi(self, path: Path, program: int):
        """Create a MIDI file that triggers a single program on middle C.

        The note is held for ~2 seconds so the rendered sample has a stable
        body to loop from for sustained instruments.
        """
        import mido
        
        mid = mido.MidiFile(ticks_per_beat=480)
        track = mido.MidiTrack()
        mid.tracks.append(track)
        
        # Tempo: 120 BPM (480 ticks per beat).
        track.append(mido.MetaMessage('set_tempo', tempo=500000, time=0))
        track.append(mido.Message('program_change', program=program, channel=0, time=0))
        # Hold middle C for ~2 seconds (3840 ticks) before release.
        hold_ticks = 3840
        track.append(mido.Message('note_on', note=60, velocity=100, channel=0, time=0))
        track.append(mido.Message('note_off', note=60, velocity=0, channel=0, time=hold_ticks))
        
        mid.save(path)
    
    def _wav_to_preset(self, program: int, wav_path: Path) -> Optional[Sf2Preset]:
        """Convert rendered WAV to Sf2Preset."""
        try:
            with wave.open(str(wav_path), 'rb') as wf:
                channels = wf.getnchannels()
                if channels not in (1, 2) or wf.getsampwidth() != 2:
                    return None
                
                sample_rate = wf.getframerate()
                frames = wf.readframes(wf.getnframes())

                # FluidSynth renders a stereo WAV by default. IT samples here
                # are mono, so average the channels instead of rejecting every
                # successful FluidSynth render.
                if channels == 2:
                    stereo = np.frombuffer(frames, dtype='<i2').reshape(-1, 2)
                    frames = (stereo.astype(np.int32).sum(axis=1) // 2).astype('<i2').tobytes()
                
                # Find loop points (simple: look for zero crossings near end)
                loop_start, loop_end = self._find_loop_points(frames, sample_rate)
                
                sample = Sf2Sample(
                    name=f"GM_{program:03d}",
                    sample_rate=sample_rate,
                    data=frames,
                    loop_start=loop_start,
                    loop_end=loop_end,
                    root_key=60
                )
                
                return Sf2Preset(
                    bank=0,
                    preset=program,
                    name=f"GM Program {program}",
                    samples=[sample]
                )
        except Exception:
            return None
    
    def _find_loop_points(self, data: bytes, sample_rate: int) -> tuple[int, int]:
        """Find loop points in the loudest stable segment of the sample.

        Looping the silent tail (or a quiet decaying body) made sustained notes
        drop to near-zero volume in the tracker. We pick the loudest stretch of
        the sample and bracket it with zero crossings so held notes keep a
        steady, audible level regardless of instrument type.
        """
        samples = np.frombuffer(data, dtype='<i2').astype(np.float64)
        n = len(samples)
        if n < 4:
            return 0, max(1, n - 1)

        # Window length ~30% of the sample, but at least ~50 ms.
        win = max(sample_rate // 20, n // 3)
        if win >= n:
            win = max(1, n - 1)

        # Locate the loudest window.
        best_start = 0
        best_rms = -1.0
        for start in range(0, n - win, max(1, n // 200)):
            seg = samples[start:start + win]
            rms = np.sqrt(np.mean(seg * seg))
            if rms > best_rms:
                best_rms = rms
                best_start = start
        loop_start_candidate = best_start
        loop_end_candidate = min(n - 1, best_start + win)

        # Snap to zero crossings (negative -> positive) for click-free looping.
        zc = [i for i in range(n - 1) if samples[i] <= 0 and samples[i + 1] > 0]
        if len(zc) >= 2:
            loop_start = next((i for i in zc if i >= loop_start_candidate), zc[0])
            loop_end = next((i for i in zc if i >= loop_end_candidate), zc[-1])
            if loop_end <= loop_start:
                loop_end = zc[-1]
        else:
            loop_start, loop_end = loop_start_candidate, loop_end_candidate

        min_loop = max(1, sample_rate // 40)  # ~25 ms minimum loop
        if loop_end - loop_start < min_loop:
            loop_end = min(n - 1, loop_start + min_loop)

        return loop_start, loop_end
    
    def _extract_manual(self, programs: list[int]) -> dict[int, Sf2Preset]:
        """Fallback: manual SF2 parsing (limited, for when fluidsynth unavailable)."""
        # This is a simplified parser - real SF2 parsing is complex
        # For now, return empty - user must have fluidsynth
        return {}


def get_default_soundfont_path() -> Path:
    """Get path to bundled FluidR3_GM.sf2."""
    # Look in package data directory
    pkg_dir = Path(__file__).parent.parent.parent
    sf2_path = pkg_dir / "data" / "FluidR3_GM.sf2"
    if sf2_path.exists():
        return sf2_path
    
    # Fallback: check system locations
    for path in [
        Path("/usr/share/sounds/sf2/FluidR3_GM.sf2"),
        Path("/usr/share/soundfonts/FluidR3_GM.sf2"),
        Path.home() / "FluidR3_GM.sf2",
    ]:
        if path.exists():
            return path
    
    return sf2_path  # Return expected path even if missing


def download_fluidr3_gm(dest_path: Path, progress_callback=None) -> bool:
    """Download FluidR3_GM.sf2 from known mirror."""
    import requests
    from tqdm import tqdm
    
    url = "https://github.com/FluidSynth/fluidsynth/raw/master/sf2/FluidR3_GM.sf2"
    
    try:
        response = requests.get(url, stream=True, timeout=30)
        response.raise_for_status()
        
        total_size = int(response.headers.get('content-length', 0))
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(dest_path, 'wb') as f:
            if progress_callback and total_size:
                with tqdm(total=total_size, unit='B', unit_scale=True, 
                         desc="Downloading FluidR3_GM.sf2") as pbar:
                    for chunk in response.iter_content(chunk_size=8192):
                        f.write(chunk)
                        pbar.update(len(chunk))
                        if progress_callback:
                            progress_callback(pbar.n, total_size)
            else:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
        
        return True
    except Exception as e:
        print(f"Download failed: {e}")
        return False


if __name__ == "__main__":
    # Test
    sf_path = get_default_soundfont_path()
    print(f"SoundFont path: {sf_path}")
    print(f"Exists: {sf_path.exists()}")
    
    if sf_path.exists():
        extractor = SoundFontExtractor(sf_path)
        print(f"Fluidsynth available: {extractor._fluidsynth_available}")
        presets = extractor.extract_programs([0, 42, 56])  # Piano, Cello, Trumpet
        for prog, preset in presets.items():
            print(f"Program {prog}: {preset.name}, {len(preset.samples)} samples")
            for s in preset.samples:
                print(f"  {s.name}: {len(s.data)} bytes, {s.sample_rate}Hz, loop {s.loop_start}-{s.loop_end}")
