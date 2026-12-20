"""Deterministic source-derived opaque palette suggestions.

Use alpha-weighted actual framed pixels. A small source keeps all distinct
colours; a large source uses actual representatives of 4-bit RGB buckets.
Selection balances perceptual separation in OKLab against a weak frequency
weight, with stable tie breaks. No generated fallback colours.
"""
from collections import defaultdict
from functools import lru_cache
import math

from .engine import integer, require


@lru_cache(maxsize=256)
def linear(channel):
    value = channel / 255
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def oklab(rgb):
    r, g, b = map(linear, rgb)
    l = (0.4122214708*r + 0.5363325363*g + 0.0514459929*b) ** (1/3)
    m = (0.2119034982*r + 0.6806995451*g + 0.1073969566*b) ** (1/3)
    s = (0.0883024619*r + 0.2817188376*g + 0.6299787005*b) ** (1/3)
    return (0.2104542553*l + 0.7936177850*m - 0.0040720468*s,
            1.9779984951*l - 2.4285922050*m + 0.4505937099*s,
            0.0259040371*l + 0.7827717662*m - 0.8086757660*s)


def distance_squared(a, b):
    return sum((x-y)**2 for x, y in zip(a, b))


def check_locks(locks, count):
    require(integer(count, 4, 16), "Choose 4–16 opaque colours")
    require(type(locks) is list and len(locks) <= count, "Unlock swatches before reducing below the locked count")
    require(all(type(color) is list and len(color) == 4 and color[3] == 255 and
                all(integer(channel, 0, 255) for channel in color) for color in locks),
            "Invalid locked swatch")
    colors = [tuple(color[:3]) for color in locks]
    require(len(set(colors)) == len(colors), "Duplicate locked swatch")
    return colors


class SourcePalette:
    def __init__(self, rgba):
        weights = defaultdict(int)
        for r, g, b, alpha in zip(rgba[::4], rgba[1::4], rgba[2::4], rgba[3::4]):
            if alpha:
                weights[(r, g, b)] += alpha
        self.weights = dict(weights)
        if len(weights) <= 4096:
            self.candidates = self.weights
        else:
            buckets = defaultdict(list)
            for color, weight in weights.items():
                buckets[tuple(channel >> 4 for channel in color)].append((color, weight))
            candidates = {}
            for entries in buckets.values():
                total = sum(weight for _, weight in entries)
                mean = tuple(sum(color[c] * weight for color, weight in entries) / total for c in range(3))
                representative, _ = min(entries, key=lambda entry: (
                    distance_squared(entry[0], mean), -entry[1], entry[0]))
                candidates[representative] = total
            self.candidates = candidates
        self.coordinates = {color: oklab(color) for color in self.candidates}

    def suggest(self, count, locks):
        selected = check_locks(locks, count)
        # If a nearly monochromatic source falls into very few buckets, use
        # actual exact colours to reach the possible count, never invented ones.
        pool = self.candidates
        if len(set(pool) | set(selected)) < count:
            pool = self.weights
        remaining = {color: weight for color, weight in pool.items() if color not in selected}
        coords = self.coordinates if pool is self.candidates else {}
        selected_coords = [oklab(color) for color in selected]
        if not selected and remaining:
            first = min(remaining, key=lambda color: (-remaining[color], color))
            selected.append(first)
            selected_coords.append(oklab(first))
            del remaining[first]
        while remaining and len(selected) < count:
            def score(color):
                point = coords.get(color)
                if point is None:
                    point = oklab(color)
                separation = min(distance_squared(point, other) for other in selected_coords)
                return separation * math.sqrt(math.sqrt(remaining[color]))

            best = min(remaining, key=lambda color: (-score(color), color))
            selected.append(best)
            selected_coords.append(oklab(best))
            del remaining[best]
        locked_count = len(locks)
        selected[locked_count:] = sorted(selected[locked_count:], key=lambda color: (oklab(color)[0], color))
        return {"palette": [[0, 0, 0, 0]] + [list(color) + [255] for color in selected],
                "requested": count, "actual": len(selected), "source_colors": len(self.weights)}
