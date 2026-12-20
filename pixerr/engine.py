"""Versioned workspace and atomic proposals."""
import json
from pathlib import Path

MAX_PATCH_BYTES = 128 * 1024
MAX_WORKSPACE_BYTES = 2 * 1024 * 1024
HISTORY_LIMIT = 32


class ValidationError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def integer(value, minimum, maximum):
    return type(value) is int and minimum <= value <= maximum


def fields(value, expected):
    require(type(value) is dict and set(value) == set(expected), "unexpected object fields")


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def invalid_constant(value):
    raise ValidationError(f"invalid JSON constant: {value}")


def read_json(path, limit=MAX_PATCH_BYTES):
    with Path(path).open("rb") as stream:
        data = stream.read(limit + 1)
    require(len(data) <= limit, "JSON input too large")
    try:
        return json.loads(data, object_pairs_hook=unique_object, parse_constant=invalid_constant)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise ValidationError("invalid JSON") from exc


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"


def new_workspace(width, height, palette, selection=None, locked=None):
    require(integer(width, 1, 64) and integer(height, 1, 64), "invalid dimensions")
    workspace = {
        "version": 1, "width": width, "height": height, "palette": palette,
        "selection": selection, "locked": [] if locked is None else locked,
        "revision": 0, "grid": [[0] * width for _ in range(height)],
        "undo": [], "redo": [],
    }
    validate_workspace(workspace)
    return workspace


def coordinates(value, width, height):
    require(type(value) is list and len(value) == 2, "invalid coordinate")
    x, y = value
    require(integer(x, 0, width - 1) and integer(y, 0, height - 1), "coordinate out of bounds")
    return x, y


def region(value, width, height):
    require(type(value) is list and len(value) <= width * height, "invalid region")
    points = [coordinates(point, width, height) for point in value]
    require(len(set(points)) == len(points), "duplicate region coordinate")
    return set(points)


def validate_workspace(workspace):
    fields(workspace, ("version", "width", "height", "palette", "selection", "locked",
                       "revision", "grid", "undo", "redo"))
    require(integer(workspace["version"], 1, 1), "unsupported workspace version")
    width, height = workspace["width"], workspace["height"]
    require(integer(width, 1, 64) and integer(height, 1, 64), "invalid dimensions")
    palette = workspace["palette"]
    require(type(palette) is list and 2 <= len(palette) <= 256, "invalid palette")
    for index, color in enumerate(palette):
        require(type(color) is list and len(color) == 4 and
                all(integer(channel, 0, 255) for channel in color), "invalid RGBA")
        require(color == [0, 0, 0, 0] if index == 0 else color[3] == 255, "invalid alpha")
    require(len({tuple(color) for color in palette}) == len(palette), "duplicate palette color")
    require(integer(workspace["revision"], 0, 2**63 - 1), "invalid revision")
    region(workspace["locked"], width, height)
    if workspace["selection"] is not None:
        region(workspace["selection"], width, height)
    for key in ("undo", "redo"):
        require(type(workspace[key]) is list and len(workspace[key]) <= HISTORY_LIMIT,
                "invalid history")
    for grid in [workspace["grid"], *workspace["undo"], *workspace["redo"]]:
        require(type(grid) is list and len(grid) == height, "invalid grid height")
        for row in grid:
            require(type(row) is list and len(row) == width and
                    all(integer(cell, 0, len(palette) - 1) for cell in row), "invalid grid row")


def candidate(workspace, proposal):
    fields(proposal, ("version", "base_revision", "cells"))
    require(integer(proposal["version"], 1, 1), "unsupported patch version")
    require(integer(proposal["base_revision"], 0, 2**63 - 1) and
            proposal["base_revision"] == workspace["revision"], "stale or invalid revision")
    width, height = workspace["width"], workspace["height"]
    cells = proposal["cells"]
    require(type(cells) is list and len(cells) <= width * height, "invalid batch size")
    locked = region(workspace["locked"], width, height)
    selection = workspace["selection"]
    selected = None if selection is None else region(selection, width, height)
    grid = [row.copy() for row in workspace["grid"]]
    seen = set()
    for cell in cells:
        require(type(cell) is list and len(cell) == 3, "invalid cell")
        x, y = coordinates(cell[:2], width, height)
        require(integer(cell[2], 0, len(workspace["palette"]) - 1), "unknown palette index")
        require((x, y) not in seen, "duplicate cell")
        require((x, y) not in locked, "locked cell")
        require(selected is None or (x, y) in selected, "outside selection")
        seen.add((x, y))
        grid[y][x] = cell[2]
    return grid


def advance(workspace):
    require(workspace["revision"] < 2**63 - 1, "revision exhausted")
    workspace["revision"] += 1


def apply(workspace, proposal):
    grid = candidate(workspace, proposal)
    if grid == workspace["grid"]:
        return False
    advance(workspace)
    workspace["undo"] = (workspace["undo"] + [workspace["grid"]])[-HISTORY_LIMIT:]
    workspace["redo"] = []
    workspace["grid"] = grid
    return True


def move_history(workspace, direction):
    source, target = ("undo", "redo") if direction == "undo" else ("redo", "undo")
    if not workspace[source]:
        return False
    advance(workspace)
    workspace[target] = (workspace[target] + [workspace["grid"]])[-HISTORY_LIMIT:]
    workspace["grid"] = workspace[source].pop()
    return True
