"""Minimal lossless RGBA PNG encoding with integer pixel replication."""
import struct
import zlib

from .engine import integer, require


def chunk(kind, data):
    return (struct.pack(">I", len(data)) + kind + data +
            struct.pack(">I", zlib.crc32(kind + data)))


def png(workspace, grid, scale=1):
    require(integer(scale, 1, 16), "scale must be an integer from 1 to 16")
    width, height = workspace["width"] * scale, workspace["height"] * scale
    palette = [bytes(color) for color in workspace["palette"]]
    rows = []
    for row in grid:
        scanline = b"\x00" + b"".join(palette[index] * scale for index in row)
        rows.extend([scanline] * scale)
    return (b"\x89PNG\r\n\x1a\n" +
            chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(b"".join(rows))) + chunk(b"IEND", b""))
