#!/usr/bin/env python3
"""
Cadence Live Desk — simple UI: edit .cad code, play/stop, optional live hot-swap.

Requires: pygame, numpy (same as main project). Uses only the stdlib for the window.

Run from project root:
    python ui_app.py
"""
from __future__ import annotations

import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, font, messagebox, scrolledtext, ttk

ROOT = Path(__file__).resolve().parent

from cadence import Interpreter, parse_source
from cadence.lexer import LexerError
from cadence.parser import ParseError


DEFAULT_FILE = ROOT / "examples" / "cool_tune.cad"
FALLBACK = """tempo.set(120);
loop "kick" {
    trigger(Note.C1, duration: 0.1);
    wait(1.0);
}
"""


class CadenceLiveApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Cadence — Live code / music")
        self.minsize(720, 480)
        self._interp: Interpreter | None = None
        self._last_applied = ""
        self._live_after_id: str | None = None

        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        header = ttk.Frame(self, padding=(8, 8))
        header.grid(row=0, column=0, sticky="ew")
        for i in range(6):
            header.columnconfigure(i, weight=0)
        header.columnconfigure(0, weight=1)

        ttk.Label(
            header,
            text="Edit Cadence below, then Play. Turn on Live update to hot-swap while audio runs.",
            wraplength=560,
        ).grid(row=0, column=0, sticky="w")

        btn_row = ttk.Frame(header)
        btn_row.grid(row=0, column=1, padx=(12, 0), sticky="e")
        ttk.Button(btn_row, text="Open…", command=self._open_file).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_row, text="Play", command=self._play).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_row, text="Stop", command=self._stop).pack(side=tk.LEFT, padx=2)

        self._live_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            btn_row,
            text="Live update",
            variable=self._live_var,
            command=self._toggle_live,
        ).pack(side=tk.LEFT, padx=(12, 2))

        editor_frame = ttk.Frame(self, padding=(8, 0))
        editor_frame.grid(row=1, column=0, sticky="nsew")
        editor_frame.rowconfigure(0, weight=1)
        editor_frame.columnconfigure(0, weight=1)

        mono = font.nametofont("TkFixedFont")
        self._editor = scrolledtext.ScrolledText(
            editor_frame,
            wrap=tk.NONE,
            font=mono,
            height=22,
            undo=True,
            borderwidth=1,
            relief="solid",
        )
        self._editor.grid(row=0, column=0, sticky="nsew")

        status_frame = ttk.Frame(self, padding=(8, 8))
        status_frame.grid(row=2, column=0, sticky="ew")
        status_frame.columnconfigure(1, weight=1)

        self._meter = ttk.Label(status_frame, text="Stopped — BPM — beat —")
        self._meter.grid(row=0, column=0, sticky="w")

        self._log = tk.Text(status_frame, height=4, font=mono, state=tk.DISABLED, wrap=tk.WORD)
        self._log.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))

        self._load_startup_text()
        self._tick_meter()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _append_log(self, line: str):
        self._log.configure(state=tk.NORMAL)
        self._log.insert(tk.END, line + "\n")
        self._log.see(tk.END)
        self._log.configure(state=tk.DISABLED)

    def _load_startup_text(self):
        path = DEFAULT_FILE if DEFAULT_FILE.is_file() else None
        text = FALLBACK
        if path:
            try:
                text = path.read_text(encoding="utf-8")
            except OSError as e:
                self._append_log(f"(Could not read {path}: {e})")
        self._editor.delete("1.0", tk.END)
        self._editor.insert("1.0", text)
        self._append_log(f"Loaded: {path or 'built-in snippet'}")

    def _open_file(self):
        p = filedialog.askopenfilename(
            title="Open Cadence file",
            initialdir=str(ROOT / "examples"),
            filetypes=[("Cadence", "*.cad"), ("Text", "*.txt"), ("All", "*.*")],
        )
        if not p:
            return
        try:
            text = Path(p).read_text(encoding="utf-8")
        except OSError as e:
            messagebox.showerror("Open", str(e))
            return
        self._editor.delete("1.0", tk.END)
        self._editor.insert("1.0", text)
        self._append_log(f"Opened: {p}")

    def _source(self) -> str:
        return self._editor.get("1.0", tk.END)

    def _play(self):
        self._stop()
        src = self._source()
        try:
            program = parse_source(src)
        except (LexerError, ParseError) as e:
            messagebox.showerror("Parse error", str(e))
            self._append_log(f"Parse error: {e}")
            return

        self._interp = Interpreter(verbose=False)
        self._last_applied = src

        def run():
            try:
                self._interp.execute(program)
            except Exception as e:
                self.after(0, lambda: self._append_log(f"Runtime: {e}"))

        threading.Thread(target=run, daemon=True).start()
        self._append_log("Playing.")
        if self._live_var.get():
            self._schedule_live_poll()

    def _stop(self):
        if self._live_after_id is not None:
            try:
                self.after_cancel(self._live_after_id)
            except tk.TclError:
                pass
            self._live_after_id = None
        had = self._interp is not None
        if self._interp is not None:
            self._interp.stop_all()
            self._interp = None
        if had:
            self._append_log("Stopped.")

    def _toggle_live(self):
        if self._live_var.get() and self._interp is not None:
            self._schedule_live_poll()

    def _schedule_live_poll(self):
        if self._live_after_id is not None:
            try:
                self.after_cancel(self._live_after_id)
            except tk.TclError:
                pass
        self._live_after_id = self.after(600, self._live_poll)

    def _live_poll(self):
        self._live_after_id = None
        if not self._live_var.get() or self._interp is None:
            return

        src = self._source()
        if src == self._last_applied:
            self._schedule_live_poll()
            return

        try:
            program = parse_source(src)
        except (LexerError, ParseError) as e:
            self._append_log(f"(live) Parse kept previous: {e}")
            self._schedule_live_poll()
            return

        try:
            self._interp.hot_update(program)
        except Exception as e:
            self._append_log(f"(live) Update error: {e}")
            self._schedule_live_poll()
            return

        self._last_applied = src
        self._append_log("(live) Applied editor to running engine.")
        self._schedule_live_poll()

    def _tick_meter(self):
        if self._interp is not None:
            b = self._interp.clock.current_beat()
            bpm = self._interp.clock.bpm
            self._meter.configure(text=f"Running — {bpm:.0f} BPM — beat {b:.2f}")
        else:
            self._meter.configure(text="Stopped — load code and press Play")
        self.after(120, self._tick_meter)

    def _on_close(self):
        self._stop()
        self.destroy()


def main():
    if sys.platform == "win32":
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError):
            pass
    CadenceLiveApp().mainloop()


if __name__ == "__main__":
    main()
