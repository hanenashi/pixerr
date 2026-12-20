"""Decode only bounded raster uploads in a time-limited child process."""
import json
from pathlib import Path
import sys

MAX_UPLOAD = 8 * 1024 * 1024
MAX_DIMENSION = 4096
FRAME_SIZE = 512


def format_name(data):
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    raise ValueError("Upload PNG, JPEG or WebP raster data")


def normalize(source, output):
    import gi
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf
    if not 0 < source.stat().st_size <= MAX_UPLOAD:
        raise ValueError("Upload exceeds 8 MiB")
    fmt = format_name(source.read_bytes())
    detected, width, height = GdkPixbuf.Pixbuf.get_file_info(str(source))
    if detected is None or detected.get_name() != fmt:
        raise ValueError("Invalid image header")
    if not 1 <= width <= MAX_DIMENSION or not 1 <= height <= MAX_DIMENSION:
        raise ValueError("Image exceeds 4096 pixels per side")
    image = GdkPixbuf.Pixbuf.new_from_file(str(source)).apply_embedded_orientation()
    oriented = [image.get_width(), image.get_height()]
    scale = min(FRAME_SIZE / oriented[0], FRAME_SIZE / oriented[1])
    w, h = [max(1, round(n * scale)) for n in oriented]
    fitted = image.scale_simple(w, h, GdkPixbuf.InterpType.BILINEAR)
    if not fitted.get_has_alpha():
        fitted = fitted.add_alpha(False, 0, 0, 0)
    frame = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, FRAME_SIZE, FRAME_SIZE)
    frame.fill(0)
    x, y = (FRAME_SIZE - w) // 2, (FRAME_SIZE - h) // 2
    fitted.copy_area(0, 0, w, h, frame, x, y)
    frame.savev(str(output), "png", [], [])
    raw, stride = frame.get_pixels(), frame.get_rowstride()
    bounds = None
    for py in range(FRAME_SIZE):
        for px in range(FRAME_SIZE):
            if raw[py * stride + px * 4 + 3] >= 128:
                bounds = [px, py, px, py] if bounds is None else [
                    min(bounds[0], px), min(bounds[1], py), max(bounds[2], px), max(bounds[3], py)]
    return {"format": fmt, "original_dimensions": [width, height], "oriented_dimensions": oriented,
            "frame_dimensions": [FRAME_SIZE, FRAME_SIZE], "fit": [x, y, w, h],
            "opaque_bounds": bounds, "mode": "contain"}


if __name__ == "__main__":
    try:
        print(json.dumps(normalize(Path(sys.argv[1]), Path(sys.argv[2]))))
    except Exception:
        print(json.dumps({"error": "Invalid, unsupported or oversized image"}))
        raise SystemExit(1)
