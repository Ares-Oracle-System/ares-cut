"""Local editor CLI. Only an explicit live api command may contact a model."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from . import compile_job, render
from .plan import ReviewRequired

ERRORS = (ValueError, TypeError, OSError, subprocess.SubprocessError)


def api_command(opt):
    from .api import PlanningError, suggest
    result = {}
    try:
        dest = opt.out
        if dest is not None and (dest.suffix.lower() != ".json" or dest.exists()
                                 or dest.is_symlink() or not dest.parent.is_dir()):
            raise PlanningError("Choose a fresh .json file in an existing directory. No request sent.")
        result = suggest(opt.brief, model=opt.model, pace=opt.pace, seconds=opt.seconds,
                         timeout=opt.timeout, dry_run=opt.dry_run)
        if dest is not None:
            decision = result.pop("decision")
            result["shots"] = len(decision["shots"])
            with dest.open("x", encoding="utf-8", newline="\n") as stream:
                json.dump(decision, stream, indent=2)
                stream.write("\n")
        print(json.dumps({"ok": True, **result}, separators=(",", ":")))
        return 0
    except PlanningError as exc:
        error, usage = str(exc), exc.usage
    except OSError:
        error, usage = "Cannot save the decision. Check the destination.", result.get("usage")
    print(json.dumps({"ok": False, "error": error, "usage": usage}), file=sys.stderr)
    return 1


def command():
    parser = argparse.ArgumentParser(prog="arescut", description="Ares Cut | local 9:16 edits")
    commands = parser.add_subparsers(dest="action", required=True)
    actions = {
        "demo": "generate an original synthetic scene and a finished MP4",
        "summary": "print a compact, path-free timeline for an agent",
        "plan": "validate a brief and print the full edit plan",
        "render": "render one brief into a fresh directory",
        "batch": "render up to 32 briefs into separate subdirectories",
    }
    for name, description in actions.items():
        cmd = commands.add_parser(name, help=description)
        if name != "demo":
            cmd.add_argument("brief", type=Path, nargs="+" if name == "batch" else None)
        if name in ("plan", "render"):
            cmd.add_argument("--decision", type=Path, help="optional local JSON containing shots only")
        if name in ("render", "batch", "demo"):
            cmd.add_argument("-o", "--out", required=True, type=Path)
            cmd.add_argument("--width", type=int, choices=(360, 540, 720, 1080),
                             default=360 if name == "demo" else 720)
    api = commands.add_parser("api", help="preview or request a shot list via Chat Completions",
                              description="Optional AI planning. A live request may incur charges.")
    api.add_argument("brief", type=Path)
    api.add_argument("--model", help="model ID (or set ARESCUT_MODEL)")
    api.add_argument("--pace", choices=("balanced", "brisk", "calm"), default="balanced")
    api.add_argument("--seconds", type=int, help="exact output length, 1..120 whole seconds")
    api.add_argument("--timeout", type=int, default=60, help="socket timeout, 1..300 seconds")
    mode = api.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="inspect the JSON payload offline")
    mode.add_argument("-o", "--out", type=Path, help="make one request and save a new decision.json")
    opt = parser.parse_args()
    if opt.action == "api":
        return api_command(opt)
    if opt.action == "summary":
        print(json.dumps(compile_job(opt.brief).compact(), separators=(",", ":")))
        return 0
    if opt.action == "plan":
        print(json.dumps(compile_job(opt.brief, decision=opt.decision).summary(),
                         ensure_ascii=False, indent=2))
        return 0
    if opt.action == "demo":
        from .demo import demo
        print(json.dumps({"ok": True, "file": "edit.mp4", **demo(opt.out, opt.width)["output"]}))
        return 0
    jobs = [(opt.brief, opt.out)]
    if opt.action == "batch":
        if opt.out.exists() or opt.out.is_symlink():
            raise FileExistsError("Batch directory already exists")
        if len(opt.brief) > 32:
            raise ValueError("Maximum 32 jobs in a batch")
        jobs = [(path, opt.out/f"{n:02d}-{path.stem}") for n, path in enumerate(opt.brief, 1)]
    failed = False
    for i, (brief, target) in enumerate(jobs, 1):
        try:
            report = render(brief, target, opt.width, decision=getattr(opt, "decision", None))
            record = dict(job=i, ok=True, template=report["template"], file=target.name+"/edit.mp4",
                          seconds=report["seconds"], frames=report["frames"], warnings=report["warnings"])
        except ReviewRequired as exc:
            record = dict(job=i, ok=False, route="review", error=str(exc))
            failed = True
        except ERRORS as exc:
            record = dict(job=i, ok=False, error=str(exc))
            failed = True
        print(json.dumps(record, ensure_ascii=False), flush=True)
    return int(failed)


def main():
    try:
        return command()
    except ERRORS as exc:
        # Even a failing summary must not forward paths or ffprobe diagnostics.
        message = "Invalid local brief or unavailable tools" if sys.argv[1:2] == ["summary"] else str(exc)
        print(json.dumps({"ok": False, "error": message}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
