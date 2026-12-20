"""Offline CLI. Workspace writes are serialized and replaced atomically."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import sys
import tempfile

from .engine import (MAX_WORKSPACE_BYTES, ValidationError, apply, candidate, canonical,
                     move_history, new_workspace, read_json, require, validate_workspace)
from .render import png
from .mock import bird


def atomic_write(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def parser():
    root = argparse.ArgumentParser(description=__doc__)
    commands = root.add_subparsers(dest="command", required=True)
    for name in ("init", "inspect", "preview", "apply", "reject", "undo", "redo", "export", "mock"):
        cmd = commands.add_parser(name)
        cmd.add_argument("workspace", type=Path)
        if name == "mock":
            cmd.add_argument("--invalid", action="store_true")
        if name == "init":
            cmd.add_argument("settings", type=Path)
        if name in ("preview", "apply", "reject"):
            cmd.add_argument("patch", type=Path)
        if name in ("preview", "export"):
            cmd.add_argument("output", type=Path)
            cmd.add_argument("--scale", type=int, default=1)
    return root


def run(args):
    path = args.workspace.resolve()
    lock = path.with_name(path.name + ".lock")
    with lock.open("a") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        if args.command == "init":
            require(not path.exists(), "workspace already exists")
            settings = read_json(args.settings)
            require(type(settings) is dict and set(settings) == {
                "width", "height", "palette", "selection", "locked"}, "invalid settings fields")
            workspace = new_workspace(**settings)
            atomic_write(path, canonical(workspace).encode())
            return {"revision": 0, "created": True}
        workspace = read_json(path, MAX_WORKSPACE_BYTES)
        validate_workspace(workspace)
        if args.command == "inspect":
            return workspace
        if args.command == "mock":
            return bird(workspace, invalid=args.invalid)
        if args.command == "reject":
            read_json(args.patch)
            return {"revision": workspace["revision"], "rejected": True}
        if args.command in ("preview", "export"):
            grid = candidate(workspace, read_json(args.patch)) if args.command == "preview" else workspace["grid"]
            require(args.output.resolve() not in (path, lock), "output overlaps workspace")
            require(not args.output.exists(), "output already exists")
            atomic_write(args.output, png(workspace, grid, args.scale))
            return {"revision": workspace["revision"], "changed": grid != workspace["grid"]}
        if args.command == "apply":
            changed = apply(workspace, read_json(args.patch))
        else:
            changed = move_history(workspace, args.command)
        if changed:
            atomic_write(path, canonical(workspace).encode())
        return {"revision": workspace["revision"], "changed": changed}


def main():
    try:
        result = run(parser().parse_args())
        print(canonical(result), end="")
    except (ValidationError, OSError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
