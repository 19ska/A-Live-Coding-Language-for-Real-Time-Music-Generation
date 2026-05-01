# Cadence — A Live-Coding Language for Real-Time Music Generation

> CS 252: Advanced Programming Language Principles  
> San Jose State University — Spring 2026  
> **Gitika Rath & Skanda Gonur Nagaraj**

---

## What is Cadence?

Cadence is a custom domain-specific language (DSL) built for live music coding. You write musical instructions in Cadence's own syntax, and the interpreter turns them into real-time audio. The defining feature is **hot-swap**: you can edit your code and save the file while music is playing, and the changes take effect immediately — without stopping or restarting the audio.

---

## Features

- Custom language with its own lexer, parser, and AST
- Declarative syntax for tempo, loops, tracks, notes, and scales
- Multi-track concurrency — loops run in parallel threads
- Beat-accurate timing engine using `time.perf_counter()`
- Real-time audio synthesis (sine waves, drum synthesis) via numpy + pygame
- **Hot-swap**: edit a `.cad` file, save it, hear the change instantly
- Interactive REPL for typing code live
- Graceful fallback to terminal output if no audio device is available

---

## Project Structure

```
CS252 Project/
├── main.py                  # CLI entry point
├── requirements.txt         # dependencies
├── cadence/                 # the language package
│   ├── __init__.py
│   ├── ast_nodes.py         # AST node dataclasses
│   ├── lexer.py             # tokenizer
│   ├── parser.py            # recursive-descent parser
│   ├── interpreter.py       # tree-walking interpreter
│   ├── runtime.py           # BeatClock + TrackRunner
│   ├── audio.py             # numpy/pygame sound synthesis
│   └── hot_swap.py          # file watcher for live updates
└── examples/
    ├── basic_beat.cad       # simple drum loop
    ├── melody.cad           # drums + melodic track
    └── live_demo.cad        # designed for the hot-swap demo
```

---

## Installation

**Requirements:** Python 3.9 or higher

Install dependencies:

```bash
pip3 install pygame numpy
```

Or use the requirements file:

```bash
pip3 install -r requirements.txt
```

---

## How to Run

### 1. Run a file (plays once, Ctrl+C to stop)

```bash
python3 main.py examples/basic_beat.cad
python3 main.py examples/melody.cad
```

### 2. Run with hot-swap (live coding mode)

```bash
python3 main.py examples/live_demo.cad --watch
```

This starts the music and watches the file for changes. Open `examples/live_demo.cad` in any text editor, make a change, and save — the music updates instantly without restarting.

### 3. Interactive REPL

```bash
python3 main.py
```

Type Cadence code directly into the terminal. Press **Enter twice** (blank line) to execute. Type `stop` to stop all tracks, `quit` to exit.

### Stopping the program

Press **Ctrl+C** at any time to stop cleanly.

---

## Language Reference

### Comments

```
-- This is a comment
```

### Set Tempo

```
tempo.set(128);
```

Sets the master BPM. Can be called at any time, including during a hot-swap update.

---

### Loop Block

```
loop "name" {
    -- body repeats forever
}
```

Starts a named loop that runs its body repeatedly in its own thread. On hot-swap, the new body takes effect after the current iteration finishes — the beat never cuts out.

---

### Track Block

```
track "name" {
    -- body runs once
}
```

Like a loop but runs the body only once, then stops. Useful for one-shot melodic phrases.

---

### Trigger a Note

```
trigger(Note.C1, duration: 0.1);
trigger(Note.A4, duration: 0.25, velocity: 80);
```

Plays a single note immediately. `Note.C1` is a low C (good for kick drums). Velocity is 0–127.

**Available note format:** `Note.` followed by note name + octave number.  
Examples: `C1`, `D2`, `A4`, `Fs3`, `Bb4`, `As4`

---

### Wait

```
wait(1.0);   -- wait 1 full beat
wait(0.5);   -- wait half a beat
wait(0.25);  -- wait quarter beat
```

Pauses execution for the given number of beats. Timing is derived from the master BeatClock so all tracks stay synchronized.

---

### Apply Scale

```
scale.apply(Key.A, Mode.Minor);
scale.apply(Key.C, Mode.Major);
```

Sets the global scale context used by `playSequence`. Must be called before `playSequence` in the same body.

**Available keys:** `C`, `D`, `E`, `F`, `G`, `A`, `B`, `Cs`, `Db`, `Ds`, `Eb`, `Fs`, `Gb`, `Gs`, `Ab`, `As`, `Bb`

**Available modes:** `Major`, `Minor`, `Dorian`, `Mixolydian`, `Pentatonic`

---

### Play Sequence

```
playSequence([0, 2, 4, 7], velocity: 90, duration: 0.25);
```

Plays a sequence of notes from the current scale. The numbers are **scale degree indices** — `0` is the root, `2` is the third, `4` is the fifth, etc. The index wraps around if it exceeds the scale length.

---

### Stop

```
stop("track-name");   -- stop a specific track
stop();               -- stop everything
```

---

## Example Programs

### Basic Drum Beat (`examples/basic_beat.cad`)

```
-- Basic drum loop at 120 BPM
tempo.set(120);

loop "kick" {
    trigger(Note.C1, duration: 0.1);
    wait(1.0);
}

loop "hihat" {
    trigger(Note.As4, duration: 0.05);
    wait(0.5);
}
```

---

### Drums + Melody (`examples/melody.cad`)

```
tempo.set(128);

loop "kick" {
    trigger(Note.C1, duration: 0.1);
    wait(1.0);
}

loop "snare" {
    wait(1.0);
    trigger(Note.D2, duration: 0.08);
    wait(1.0);
}

track "lead" {
    scale.apply(Key.A, Mode.Minor);
    playSequence([0, 2, 4, 7], velocity: 90, duration: 0.25);
}
```

---

### Live Demo (`examples/live_demo.cad`)

```
tempo.set(120);

loop "kick" {
    trigger(Note.C1, duration: 0.1);
    wait(1.0);
}

loop "hihat" {
    trigger(Note.As4, duration: 0.04);
    wait(0.5);
}

loop "melody" {
    scale.apply(Key.C, Mode.Major);
    playSequence([0, 2, 4, 7], velocity: 80, duration: 0.25);
}
```

Run it with `--watch`, then try these edits while it plays:

| Change | Effect |
|---|---|
| `tempo.set(120)` → `tempo.set(160)` | Music speeds up instantly |
| `Key.C, Mode.Major` → `Key.A, Mode.Minor` | Melody shifts to minor key |
| `[0, 2, 4, 7]` → `[0, 3, 5, 7]` | Different note pattern |
| `wait(0.5)` → `wait(0.25)` | Hi-hat plays twice as fast |
| Add a new `loop "snare" { ... }` block | New drum track starts mid-song |

---

## How the Pipeline Works

```
You type / save a .cad file
         │
         ▼
   [ Lexer ]  — breaks text into tokens
         │
         ▼
   [ Parser ]  — builds an Abstract Syntax Tree (AST)
         │
         ▼
   [ Interpreter ]  — walks the AST, manages tracks
         │
         ├──→ [ BeatClock ]  — precision timing for all threads
         │
         ├──→ [ TrackRunner × N ]  — one thread per loop/track
         │
         └──→ [ Audio Engine ]  — numpy synthesis → pygame playback
```

For hot-swap specifically:

```
File saved
    │
    ▼
FileWatcher detects mtime change (polls every 300ms)
    │
    ▼
Re-runs Lexer + Parser on new source
    │
    ▼
interpreter.hot_update() called
    │
    ├── TempoSet     → clock.bpm updated immediately
    ├── LoopBlock    → TrackRunner.set_body() — swaps on next iteration
    └── New block    → new TrackRunner spawned, starts immediately
```

---

## PL Concepts Demonstrated

| Concept | Where |
|---|---|
| Lexical analysis | `cadence/lexer.py` |
| Recursive descent parsing | `cadence/parser.py` |
| Abstract Syntax Tree | `cadence/ast_nodes.py` |
| Tree-walking interpreter | `cadence/interpreter.py` |
| Operational semantics (small-step) | `wait()` + `BeatClock` interleaving |
| Deterministic concurrency | `TrackRunner` threads + `BeatClock` |
| Live AST mutation / hot-swap | `interpreter.hot_update()` + `TrackRunner.set_body()` |
| Syntax abstraction | Scale degrees hide raw frequencies |

---

## Troubleshooting

**No sound / audio errors**  
The interpreter falls back to printing `♪ note vel=X` to the terminal. Check that your system volume is up and no other app has exclusive audio access.

**`ModuleNotFoundError: No module named 'pygame'`**  
Run `pip3 install pygame numpy`

**Parse error on a valid file**  
Make sure every statement ends with `;` and every block has matching `{ }`.

**Music doesn't update on save (--watch mode)**  
Make sure you are saving the file (Cmd+S). The watcher polls every 300ms so there may be up to a 300ms delay.

---

## Dependencies

| Package | Version | Purpose |
|---|---|---|
| `pygame` | ≥ 2.0.0 | Audio mixer and playback |
| `numpy` | ≥ 1.21.0 | Waveform synthesis |
| Python stdlib | — | `threading`, `time`, `argparse`, `os` |
