"""Shared deterministic M2/Lab grid conversion, quantization and reviews."""
import hashlib
import subprocess

from .engine import canonical, fields, integer, require

SYMBOLS = "0123456789ABCDEFG"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def area_samples(rgba, source_size, target_size):
    require(source_size % target_size == 0 and len(rgba) == source_size**2 * 4,
            "invalid framed source")
    step = source_size // target_size
    grid = []
    for y in range(target_size):
        row = []
        for x in range(target_size):
            coverage = 0
            weighted = [0, 0, 0]
            for sy in range(y * step, (y + 1) * step):
                for sx in range(x * step, (x + 1) * step):
                    offset = (sy * source_size + sx) * 4
                    r, g, b, alpha = rgba[offset:offset + 4]
                    coverage += alpha
                    for channel, value in enumerate((r, g, b)):
                        weighted[channel] += value * alpha
            if coverage < 128 * step**2:
                row.append(None)
            else:
                row.append([channel / coverage for channel in weighted])
        grid.append(row)
    return grid


def quantize_samples(samples, palette):
    return [[0 if rgb is None else min(range(1, len(palette)),
             key=lambda index: sum((rgb[c] - palette[index][c])**2 for c in range(3)))
             for rgb in row] for row in samples]


def area_grid(rgba, source_size, target_size, palette):
    return quantize_samples(area_samples(rgba, source_size, target_size), palette)


def read_frame(reference):
    rgba = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "png_pipe",
                           "-i", str(reference), "-frames:v", "1", "-f", "rawvideo",
                           "-pix_fmt", "rgba", "-"], capture_output=True, check=True, timeout=20).stdout
    require(len(rgba) == 512 * 512 * 4, "invalid framed source")
    return rgba


def baseline(reference, palette, target_size=32):
    return area_grid(read_frame(reference), 512, target_size, palette)


def model_grid(response, state):
    fields(response, ("version", "base_revision", "rows", "artistic_notes"))
    require(integer(response["version"], 1, 1), "invalid response version")
    require(integer(response["base_revision"], 0, 2**63 - 1) and
            response["base_revision"] == state["revision"], "stale artist response")
    require(type(response["artistic_notes"]) is str and len(response["artistic_notes"]) <= 2000,
            "invalid artistic notes")
    rows = response["rows"]
    require(type(rows) is list and len(rows) == state["height"], "wrong number of rows")
    symbols = SYMBOLS[:len(state["palette"])]
    require(len(symbols) == len(state["palette"]), "unsupported palette size")
    grid = []
    for row in rows:
        require(type(row) is str and len(row) == state["width"], "wrong row length")
        require(all(symbol in symbols for symbol in row), "unexpected palette symbol")
        grid.append([symbols.index(symbol) for symbol in row])
    return grid


def make_patch(state, grid):
    require(len(grid) == state["height"] and all(len(row) == state["width"] for row in grid),
            "invalid grid dimensions")
    return {"version": 1, "base_revision": state["revision"],
            "cells": [[x, y, index] for y, row in enumerate(grid)
                      for x, index in enumerate(row) if state["grid"][y][x] != index]}


def receipt(state, proposal, preview):
    return {"version": 1, "base_revision": state["revision"],
            "workspace_sha256": digest(canonical(state).encode()),
            "proposal_sha256": digest(canonical(proposal).encode()),
            "preview_sha256": digest(preview), "scale": 8}


def grid_metrics(grid):
    counts = {}
    bounds = None
    for y, row in enumerate(grid):
        for x, index in enumerate(row):
            counts[str(index)] = counts.get(str(index), 0) + 1
            if index:
                bounds = [x, y, x, y] if bounds is None else [
                    min(bounds[0], x), min(bounds[1], y), max(bounds[2], x), max(bounds[3], y)]
    return {"bounds": bounds, "opaque": sum(count for key, count in counts.items() if key != "0"),
            "palette_usage": counts}
