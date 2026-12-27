"""Command-line interface for local editing and agent workflows."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from arescut.media import tool
from .dialogue import tighten
from .plan import CURVES, PRESETS, RATIOS, make_plan
from .reference import analyze
from .render import render
from .visual import GRADES, MASKS, TRANSITIONS


def main(argv=None):
    parser = argparse.ArgumentParser(description="AresCut local effects and timing")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("catalog", help="List supported effects")
    ref = commands.add_parser("analyze", help="Extract timing stats only")
    ref.add_argument("reference", type=Path)
    ref.add_argument("--threshold", type=float, default=.25)
    plan = commands.add_parser("plan", help="Build an editable timeline next to your media")
    plan.add_argument("clips", nargs="+", type=Path)
    plan.add_argument("-o", "--output", required=True, type=Path)
    timing = plan.add_mutually_exclusive_group()
    timing.add_argument("--reference", type=Path, help="Use cut times from a local reference")
    timing.add_argument("--timing-report", type=Path, help="Reuse exact cuts from a prior montage report")
    timing.add_argument("--bpm", type=float, help="Snap to an explicit beat grid")
    plan.add_argument("--audio", type=Path, help="Replacement audio; detect onsets if timing unset")
    plan.add_argument("--offset", type=float, default=0, help="Beat offset in seconds")
    plan.add_argument("--duration", type=float)
    plan.add_argument("--ratio", choices=RATIOS, default="9:16")
    plan.add_argument("--preset", choices=PRESETS)
    plan.add_argument("--threshold", type=float, default=.25)
    movie = commands.add_parser("render", help="Verify and render a timeline")
    movie.add_argument("plan_path", type=Path)
    movie.add_argument("-o", "--output", type=Path, required=True)
    movie.add_argument("--width", type=int, default=540)
    talk = commands.add_parser("tighten", help="Remove long silences while retaining original audio")
    talk.add_argument("path", type=Path)
    talk.add_argument("-o", "--output", required=True, type=Path)
    talk.add_argument("--threshold-db", type=float, default=-38.0)
    talk.add_argument("--min-silence", type=float, default=.55)
    talk.add_argument("--padding", type=float, default=.12)
    options = vars(parser.parse_args(argv))
    command = options.pop("command")
    try:
        if command == "catalog":
            result = dict(transitions=("cut", *TRANSITIONS), masks=MASKS, grades=GRADES,
                          curves=CURVES, presets=list(PRESETS), ratios=list(RATIOS),
                          layouts=["full", "split", "stack", "pip"])
        elif command == "analyze":
            result = analyze(options["reference"], ffmpeg=tool("ffmpeg"), threshold=options["threshold"])
        elif command == "plan":
            result = make_plan(**options)
        elif command == "tighten":
            info = tighten(**options)
            result = {key: info[key] for key in ("frames", "seconds", "removed_frames")}
        else:
            result = render(**options)
        print(json.dumps(result, ensure_ascii=False, separators=(",", ":"), allow_nan=False))
        return 0
    except (OSError, ValueError, TypeError, OverflowError, subprocess.SubprocessError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
