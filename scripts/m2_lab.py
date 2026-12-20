"""M2 artifact preparation, hash-bound approval, and deterministic validation."""
import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pixerr.__main__ import atomic_write
from pixerr.engine import (MAX_WORKSPACE_BYTES, apply, candidate, canonical, fields,
                           integer, new_workspace, read_json, require, validate_workspace)
from pixerr.render import png

SYMBOLS = "0123456789ABC"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    require(not path.exists(), "artifact already exists")
    atomic_write(path, canonical(value).encode())


@contextmanager
def locked_workspace(path):
    path = path.resolve()
    with path.with_name(path.name + ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = read_json(path, MAX_WORKSPACE_BYTES)
        validate_workspace(state)
        yield state


def baseline(reference, palette):
    """Area average in premultiplied sRGB; threshold coverage, then nearest RGB."""
    rgba = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(reference),
                           "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgba", "-"],
                          capture_output=True, check=True).stdout
    require(len(rgba) == 512 * 512 * 4, "expected the 512x512 RGBA reference")
    grid = []
    for y in range(32):
        row = []
        for x in range(32):
            coverage = 0
            weighted = [0, 0, 0]
            for sy in range(y * 16, (y + 1) * 16):
                for sx in range(x * 16, (x + 1) * 16):
                    offset = (sy * 512 + sx) * 4
                    r, g, b, alpha = rgba[offset:offset + 4]
                    coverage += alpha
                    for channel, value in enumerate((r, g, b)):
                        weighted[channel] += value * alpha
            if coverage < 128 * 256:
                row.append(0)
            else:
                rgb = [channel / coverage for channel in weighted]
                row.append(min(range(1, len(palette)),
                               key=lambda index: sum((rgb[c] - palette[index][c]) ** 2 for c in range(3))))
        grid.append(row)
    return grid


def model_grid(response, state):
    fields(response, ("version", "base_revision", "rows", "artistic_notes"))
    require(integer(response["version"], 1, 1), "invalid response version")
    require(integer(response["base_revision"], 0, 2**63 - 1) and
            response["base_revision"] == state["revision"], "stale artist response")
    require(type(response["artistic_notes"]) is str and len(response["artistic_notes"]) <= 2000,
            "invalid artistic notes")
    rows = response["rows"]
    require(type(rows) is list and len(rows) == 32, "expected 32 rows")
    grid = []
    for row in rows:
        require(type(row) is str and len(row) == 32, "expected each row to contain 32 symbols")
        require(all(symbol in SYMBOLS for symbol in row), "unexpected palette symbol")
        grid.append([SYMBOLS.index(symbol) for symbol in row])
    return grid


def make_patch(state, grid):
    return {"version": 1, "base_revision": state["revision"],
            "cells": [[x, y, index] for y, row in enumerate(grid)
                      for x, index in enumerate(row) if state["grid"][y][x] != index]}


def receipt(state, proposal, preview):
    return {"version": 1, "base_revision": state["revision"],
            "workspace_sha256": digest(canonical(state).encode()),
            "proposal_sha256": digest(canonical(proposal).encode()),
            "preview_sha256": digest(preview), "scale": 8}


def prepare(workspace, output, reference=None, response=None):
    require((reference is None) != (response is None), "choose reference or response")
    with locked_workspace(workspace) as state:
        grid = baseline(reference, state["palette"]) if reference else model_grid(read_json(response), state)
        patch = make_patch(state, grid)
        validated = candidate(state, patch)
        preview = png(state, validated, 8)
        output.mkdir(parents=True, exist_ok=False)
        write_json(output / "proposal.json", patch)
        atomic_write(output / "preview-8x.png", preview)
        review = receipt(state, patch, preview)
        write_json(output / "review.json", review)
        print("Review preview-8x.png, then approve digest", digest(canonical(review).encode()))


def accept(workspace, output, approval):
    with locked_workspace(workspace) as state:
        proposal = read_json(output / "proposal.json")
        review = read_json(output / "review.json")
        require(digest(canonical(review).encode()) == approval, "approval digest differs")
        grid = candidate(state, proposal)
        exact_preview = png(state, grid, 8)
        require(review == receipt(state, proposal, exact_preview), "reviewed state or proposal differs")
        require((output / "preview-8x.png").read_bytes() == exact_preview, "preview differs")
        require(not (output / "native.png").exists() and not (output / "acceptance.json").exists(),
                "candidate already accepted")
        require(apply(state, proposal), "unchanged proposal")
        atomic_write(workspace, canonical(state).encode())
        atomic_write(output / "native.png", png(state, state["grid"]))
        write_json(output / "acceptance.json", {"review_sha256": approval,
                    "accepted_revision": state["revision"], "native_sha256": digest(
                        (output / "native.png").read_bytes()), "reviewer": "development coordinator"})
        print(f"Accepted revision {state['revision']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init")
    init.add_argument("workspace", type=Path)
    init.add_argument("settings", type=Path)
    preview = commands.add_parser("preview")
    preview.add_argument("workspace", type=Path)
    preview.add_argument("output", type=Path)
    group = preview.add_mutually_exclusive_group(required=True)
    group.add_argument("--reference", type=Path)
    group.add_argument("--response", type=Path)
    approve = commands.add_parser("approve")
    approve.add_argument("workspace", type=Path)
    approve.add_argument("output", type=Path)
    approve.add_argument("digest")
    args = parser.parse_args()
    if args.command == "init":
        write_json(args.workspace, new_workspace(**read_json(args.settings)))
    elif args.command == "preview":
        prepare(args.workspace, args.output, args.reference, args.response)
    else:
        accept(args.workspace, args.output, args.digest)


if __name__ == "__main__":
    main()
