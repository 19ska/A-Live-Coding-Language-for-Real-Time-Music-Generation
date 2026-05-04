"""
Audio synthesis layer.  Generates tones with numpy and plays them via pygame.
Falls back to terminal-only mode if pygame or numpy are unavailable.
"""
import threading
from typing import Optional

SAMPLE_RATE = 44100
_mixer_lock = threading.Lock()
_mixer_ready = False

# -- optional imports ----------------------------------------------------------
try:
    import numpy as np
    import pygame
    import pygame.sndarray
    _HAS_AUDIO = True
except ImportError:
    _HAS_AUDIO = False

# -- frequency tables ----------------------------------------------------------

_NOTE_FREQ: dict = {}

def _build_table():
    names = ['C', 'Cs', 'D', 'Ds', 'E', 'F', 'Fs', 'G', 'Gs', 'A', 'As', 'B']
    flats = {'Cs': 'Db', 'Ds': 'Eb', 'Fs': 'Gb', 'Gs': 'Ab', 'As': 'Bb'}
    for midi in range(128):
        oct_ = (midi // 12) - 1
        n    = names[midi % 12]
        freq = 440.0 * (2.0 ** ((midi - 69) / 12.0))
        _NOTE_FREQ[f"{n}{oct_}"] = freq
        if n in flats:
            _NOTE_FREQ[f"{flats[n]}{oct_}"] = freq

_build_table()

SCALES = {
    'Major':      [0, 2, 4, 5, 7, 9, 11],
    'Minor':      [0, 2, 3, 5, 7, 8, 10],
    'Dorian':     [0, 2, 3, 5, 7, 9, 10],
    'Mixolydian': [0, 2, 4, 5, 7, 9, 10],
    'Pentatonic': [0, 2, 4, 7, 9],
}

KEY_MIDI = {
    'C': 60, 'D': 62, 'E': 64, 'F': 65, 'G': 67, 'A': 69, 'B': 71,
    'Cs': 61, 'Db': 61, 'Ds': 63, 'Eb': 63,
    'Fs': 66, 'Gb': 66, 'Gs': 68, 'Ab': 68, 'As': 70, 'Bb': 70,
}

# -- helpers -------------------------------------------------------------------

def note_to_freq(note: str) -> float:
    note = note.replace('#', 's')
    if note in _NOTE_FREQ:
        return _NOTE_FREQ[note]
    # bare name with no octave → default octave 4
    candidate = f"{note}4"
    return _NOTE_FREQ.get(candidate, 440.0)

def midi_note_name(midi: int) -> str:
    names = ['C', 'Cs', 'D', 'Ds', 'E', 'F', 'Fs', 'G', 'Gs', 'A', 'As', 'B']
    return f"{names[midi % 12]}{(midi // 12) - 1}"

def get_scale_notes(key: str, mode: str, octave: int = 4) -> list:
    base = KEY_MIDI.get(key, 60) + (octave - 4) * 12
    intervals = SCALES.get(mode, SCALES['Major'])
    return [midi_note_name(base + i) for i in intervals]

# -- audio init ----------------------------------------------------------------

def _ensure_mixer():
    global _mixer_ready
    with _mixer_lock:
        if not _mixer_ready and _HAS_AUDIO:
            pygame.mixer.pre_init(SAMPLE_RATE, -16, 2, 512)
            pygame.mixer.init()
            pygame.mixer.set_num_channels(64)
            _mixer_ready = True

# -- synthesis -----------------------------------------------------------------

def _generate(freq: float, duration: float, velocity: int, is_drum: bool) -> 'np.ndarray':
    n   = max(1, int(SAMPLE_RATE * duration))
    t   = np.linspace(0, duration, n, False)
    amp = (velocity / 127.0) * 32767.0

    if is_drum and freq < 120:
        # kick: exponential freq sweep + noise click
        sweep = freq * np.exp(-t * 25)
        wave  = np.sin(2 * np.pi * np.cumsum(sweep) / SAMPLE_RATE)
        click = np.random.uniform(-1, 1, n) * np.exp(-t * 300)
        wave  = wave * np.exp(-t * 10) + click * 0.25
    elif is_drum:
        # snare / hi-hat: noise + tone
        noise = np.random.uniform(-1, 1, n)
        tone  = np.sin(2 * np.pi * freq * t)
        env   = np.exp(-t * 20)
        wave  = (noise * 0.7 + tone * 0.3) * env
    else:
        # melodic: multi-partial sine + ADSR envelope
        atk = max(1, int(0.01 * SAMPLE_RATE))
        dec = max(1, int(0.08 * SAMPLE_RATE))
        sus = 0.65

        env = np.full(n, sus)
        env[:atk] = np.linspace(0.0, 1.0, atk)
        if atk + dec < n:
            env[atk:atk + dec] = np.linspace(1.0, sus, dec)
        rel = max(1, int(0.04 * SAMPLE_RATE))
        if rel < n:
            env[-rel:] *= np.linspace(1.0, 0.0, rel)

        wave = (  np.sin(2 * np.pi * freq * t) * 0.70
                + np.sin(2 * np.pi * freq * 2 * t) * 0.20
                + np.sin(2 * np.pi * freq * 3 * t) * 0.10)
        wave *= env

    samples = np.clip(wave * amp, -32767, 32767).astype(np.int16)
    return np.ascontiguousarray(np.column_stack([samples, samples]))

# -- public API ----------------------------------------------------------------

# Percussion note names that map to drum synthesis
_DRUM_NOTES = {'C1', 'D1', 'E1', 'kick', 'snare', 'hihat', 'clap'}

def play_note(note: str, duration: float, velocity: int = 100):
    is_drum = note in _DRUM_NOTES or (len(note) >= 2 and note[-1] == '1')
    freq    = note_to_freq(note)

    if _HAS_AUDIO:
        try:
            _ensure_mixer()
            samples = _generate(freq, min(duration + 0.15, 3.0), velocity, is_drum)
            sound   = pygame.sndarray.make_sound(samples)
            sound.play()
        except Exception as e:
            _print_note(note, velocity, is_drum)
    else:
        _print_note(note, velocity, is_drum)

def _print_note(note: str, velocity: int, is_drum: bool):
    sym = '◆' if is_drum else '♪'
    print(f"  {sym}  {note:<5}  vel={velocity}", flush=True)
