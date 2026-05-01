#!/usr/bin/env python3
"""
Cadence — Live Music Coding Language
Usage:
    python main.py                       # interactive REPL
    python main.py song.cad              # run a file once
    python main.py song.cad --watch      # run + hot-swap on save
"""
import sys
import time
import argparse

from cadence import Interpreter, FileWatcher, parse_source
from cadence.lexer   import LexerError
from cadence.parser  import ParseError


# ------------------------------------------------------------------ file mode

def run_file(filepath: str, watch: bool):
    with open(filepath, 'r') as f:
        source = f.read()

    interp = Interpreter()

    try:
        interp.execute(parse_source(source))
    except (LexerError, ParseError) as e:
        print(f"[cadence] Parse error: {e}")
        return

    if watch:
        def on_change(new_source: str):
            print("\n[cadence] ── file changed, hot-swapping ──")
            try:
                interp.hot_update(parse_source(new_source))
            except (LexerError, ParseError) as e:
                print(f"[cadence] Parse error (keeping current): {e}")

        watcher = FileWatcher(filepath, on_change)
        watcher.start()
        print("[cadence] Press Ctrl+C to stop\n")
        try:
            while True:
                time.sleep(0.1)
        except KeyboardInterrupt:
            print("\n[cadence] Shutting down...")
            watcher.stop()
            interp.stop_all()
    else:
        try:
            while any(r.is_alive() for r in interp._tracks.values()):
                time.sleep(0.1)
        except KeyboardInterrupt:
            interp.stop_all()


# ------------------------------------------------------------------- REPL mode

REPL_HELP = """\
Cadence REPL
  Type Cadence code and press Enter twice to run.
  Commands:  quit | stop | help
"""

def run_repl():
    print(REPL_HELP)
    interp = Interpreter()

    while True:
        lines = []
        try:
            first = input("cadence> ").strip()
        except (EOFError, KeyboardInterrupt):
            break

        if first.lower() == 'quit':
            break
        if first.lower() == 'stop':
            interp.stop_all()
            continue
        if first.lower() == 'help':
            print(REPL_HELP)
            continue

        lines.append(first)
        while True:
            try:
                line = input("       > ")
            except (EOFError, KeyboardInterrupt):
                line = ''
            if line == '':
                break
            lines.append(line)

        source = '\n'.join(lines)
        if not source.strip():
            continue

        try:
            interp.hot_update(parse_source(source))
        except (LexerError, ParseError) as e:
            print(f"[cadence] Error: {e}")

    interp.stop_all()
    print("[cadence] Bye.")


# ---------------------------------------------------------------------- entry

def main():
    ap = argparse.ArgumentParser(description='Cadence live music language')
    ap.add_argument('file',    nargs='?',       help='.cad file to run')
    ap.add_argument('--watch', action='store_true', help='hot-swap on save')
    ap.add_argument('--repl',  action='store_true', help='interactive REPL')
    args = ap.parse_args()

    if args.repl or not args.file:
        run_repl()
    else:
        run_file(args.file, args.watch)


if __name__ == '__main__':
    main()
