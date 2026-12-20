"""Original synthetic bird proposal and a deliberately invalid variant."""
from .engine import require

BIRD = (
    "..........###.....",
    ".........#ooo#....",
    "........#oo@o##...",
    ".......#oooooyy#..",
    "...##..#ooooo##...",
    "..#bb##oooooo#....",
    ".#bbbbboooooo#....",
    "#bbbbbbboooo#.....",
    ".#bbbbbbbrrr#.....",
    "..#bbbbrrrr#......",
    "...##rrrr##.......",
    ".....####.........",
    "......#.#.........",
    ".....##.##........",
)
SETTINGS = {
    "width": 32, "height": 32,
    "palette": [[0, 0, 0, 0], [45, 38, 52, 255], [239, 162, 83, 255],
                [90, 122, 139, 255], [193, 87, 68, 255], [255, 219, 112, 255],
                [255, 250, 229, 255]],
    "selection": None, "locked": [],
}


def bird(workspace, invalid=False):
    require(workspace["width"] == 32 and workspace["height"] == 32 and
            workspace["palette"] == SETTINGS["palette"], "mock requires bird settings")
    indices = {"#": 1, "o": 2, "b": 3, "r": 4, "y": 5, "@": 6}
    cells = [[x + 7, y + 9, indices[symbol]]
             for y, row in enumerate(BIRD) for x, symbol in enumerate(row) if symbol != "."]
    if invalid:
        cells.append([32, 0, 1])
    return {"version": 1, "base_revision": workspace["revision"], "cells": cells}
