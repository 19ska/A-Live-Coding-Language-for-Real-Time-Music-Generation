"""
Tree-walking interpreter.
- execute()    : initial load, starts loops/tracks
- hot_update() : re-parse result, swaps bodies without stopping anything
"""
import threading
from typing import Dict, List
from .ast_nodes import (
    Node, Program, TempoSet, WaitCall, TriggerCall, PlaySequence,
    ScaleApply, LoopBlock, TrackBlock, StopStatement,
)
from .audio   import play_note, get_scale_notes
from .runtime import BeatClock, TrackRunner


class Interpreter:
    def __init__(self, verbose: bool = True):
        self._verbose = verbose
        self.clock  = BeatClock(bpm=120.0)
        self._lock  = threading.Lock()
        self._tracks: Dict[str, TrackRunner] = {}
        self._scale = {'key': 'C', 'mode': 'Major', 'octave': 4}

    def _log(self, msg: str):
        if self._verbose:
            print(msg)

    # ------------------------------------------------------------------ public

    def execute(self, program: Program):
        for stmt in program.statements:
            self._exec(stmt, top_level=True)

    def hot_update(self, program: Program):
        """Apply a new program to the running engine without stopping music."""
        for stmt in program.statements:
            if isinstance(stmt, TempoSet):
                self.clock.bpm = stmt.bpm
                self._log(f"[cadence] Tempo -> {stmt.bpm} BPM")
            elif isinstance(stmt, ScaleApply):
                self._scale['key']  = stmt.key
                self._scale['mode'] = stmt.mode
                self._log(f"[cadence] Scale -> {stmt.key} {stmt.mode}")
            elif isinstance(stmt, (LoopBlock, TrackBlock)):
                self._upsert_track(stmt)
            else:
                # immediate statement (e.g. stop, play) at top level
                self._exec(stmt, top_level=False)

    def stop_all(self):
        with self._lock:
            for r in self._tracks.values():
                r.stop()
            self._tracks.clear()

    def stop_track(self, name: str):
        with self._lock:
            r = self._tracks.pop(name, None)
        if r:
            r.stop()
            self._log(f"[cadence] Stopped '{name}'")

    # ----------------------------------------------------------------- private

    def _upsert_track(self, stmt):
        name  = stmt.name
        body  = self._make_body(stmt.body)
        is_loop = isinstance(stmt, LoopBlock)

        with self._lock:
            existing = self._tracks.get(name)

        if existing and existing.is_alive():
            existing.set_body(body)
            self._log(f"[cadence] Hot-swapped '{name}'")
        else:
            runner = TrackRunner(name, self.clock)
            with self._lock:
                self._tracks[name] = runner

            if is_loop:
                runner.start(body)
                self._log(f"[cadence] Loop '{name}' started")
            else:
                # track runs once
                def run_once():
                    body()
                    with self._lock:
                        self._tracks.pop(name, None)

                t = threading.Thread(target=run_once, name=f"track:{name}", daemon=True)
                t.start()
                self._log(f"[cadence] Track '{name}' started")

    def _make_body(self, stmts: List[Node]):
        def body():
            self._exec_body(stmts)
        return body

    def _exec(self, stmt: Node, top_level: bool = False):
        if isinstance(stmt, TempoSet):
            self.clock.bpm = stmt.bpm
            self._log(f"[cadence] Tempo -> {stmt.bpm} BPM")

        elif isinstance(stmt, (LoopBlock, TrackBlock)):
            self._upsert_track(stmt)

        elif isinstance(stmt, TriggerCall):
            play_note(stmt.note, stmt.duration, stmt.velocity)

        elif isinstance(stmt, WaitCall):
            self.clock.wait_beats(stmt.beats)

        elif isinstance(stmt, ScaleApply):
            self._scale['key']  = stmt.key
            self._scale['mode'] = stmt.mode

        elif isinstance(stmt, PlaySequence):
            notes = get_scale_notes(
                self._scale['key'],
                self._scale['mode'],
                self._scale['octave'],
            )
            # duration is in beats (same unit as wait()); convert to seconds for synthesis
            note_seconds = self.clock.beat_duration(stmt.duration)
            for idx in stmt.indices:
                note = notes[idx % len(notes)]
                play_note(note, note_seconds, stmt.velocity)
                self.clock.wait_beats(stmt.duration)

        elif isinstance(stmt, StopStatement):
            if stmt.target is None:
                self.stop_all()
            else:
                self.stop_track(stmt.target)

    def _exec_body(self, stmts: List[Node]):
        for stmt in stmts:
            self._exec(stmt)
