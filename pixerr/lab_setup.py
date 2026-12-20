"""Bounded private, temporary normalized references for live setup previews."""
import base64
from collections import OrderedDict
import json
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading

from .__main__ import atomic_write
from .engine import ValidationError, integer, new_workspace, require
from .lab_core import area_samples, grid_metrics, quantize_samples, read_frame
from .lab_image import FRAME_SIZE, MAX_UPLOAD, format_name
from .lab_palette import SourcePalette
from .render import png

ID = re.compile(r"[a-f0-9]{32}\Z")
MAX_DRAFTS = 4


def decode_upload(encoded):
    require(type(encoded) is str and len(encoded) <= MAX_UPLOAD * 4 // 3 + 4,
            "Upload exceeds 8 MiB")
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (ValueError, TypeError) as exc:
        raise ValidationError("Invalid image encoding") from exc
    require(0 < len(raw) <= MAX_UPLOAD, "Upload exceeds 8 MiB")
    format_name(raw)
    return raw


def normalize_files(directory, raw):
    atomic_write(directory / "original.bin", raw)
    try:
        result = subprocess.run([sys.executable, "-m", "pixerr.lab_image",
                                 str(directory / "original.bin"), str(directory / "source.png")],
                                capture_output=True, text=True, check=True, timeout=20)
        return json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise ValidationError("Invalid, unsupported or oversized reference") from exc


def setup_workspace(size, palette):
    require(type(size) is int and size in (16, 32, 64), "Choose 16, 32 or 64")
    require(type(palette) is list and 5 <= len(palette) <= 17, "Choose 4–16 opaque colours")
    return new_workspace(size, size, palette)


class SetupDraft:
    def __init__(self, directory, source):
        self.directory = directory
        self.source = source
        self.rgba = read_frame(directory / "source.png")
        self.palette = SourcePalette(self.rgba)
        self.samples = {}

    def grid(self, size, palette):
        if size not in self.samples:
            self.samples[size] = area_samples(self.rgba, FRAME_SIZE, size)
        return quantize_samples(self.samples[size], palette)

    def sample(self, x, y):
        require(integer(x, 0, FRAME_SIZE-1) and integer(y, 0, FRAME_SIZE-1), "Invalid source coordinate")
        offset = (y * FRAME_SIZE + x) * 4
        r, g, b, alpha = self.rgba[offset:offset+4]
        require(alpha > 0, "Transparent reference pixel has no opaque colour")
        return {"color": [r, g, b, 255], "source_alpha": alpha, "x": x, "y": y}


class SetupCache:
    def __init__(self, root):
        self.temp = tempfile.TemporaryDirectory(prefix=".setup-", dir=root)
        self.root = Path(self.temp.name)
        self.lock = threading.RLock()
        self.drafts = OrderedDict()

    def close(self):
        with self.lock:
            self.drafts.clear()
            self.temp.cleanup()

    def get(self, source_id):
        require(type(source_id) is str and ID.fullmatch(source_id) and source_id in self.drafts,
                "Setup reference expired; reload the image")
        self.drafts.move_to_end(source_id)
        return self.drafts[source_id]

    def add(self, count, raw=None, existing=None, source=None):
        with self.lock:
            require(integer(count, 4, 16), "Choose 4–16 opaque colours")
            source_id = secrets.token_hex(16)
            directory = self.root / source_id
            directory.mkdir(mode=0o700)
            try:
                if existing is None:
                    source = normalize_files(directory, raw)
                else:
                    for name in ("original.bin", "source.png"):
                        shutil.copyfile(existing / name, directory / name)
                draft = SetupDraft(directory, source)
                result = draft.palette.suggest(count, [])
                self.drafts[source_id] = draft
                while len(self.drafts) > MAX_DRAFTS:
                    _, evicted = self.drafts.popitem(last=False)
                    shutil.rmtree(evicted.directory)
                return {"id": source_id, "source": source, **result}
            except Exception:
                shutil.rmtree(directory)
                raise

    def remove(self, source_id):
        with self.lock:
            if source_id in self.drafts:
                draft = self.drafts.pop(source_id)
                shutil.rmtree(draft.directory)

    def suggest(self, source_id, count, locks):
        with self.lock:
            return self.get(source_id).palette.suggest(count, locks)

    def sample(self, source_id, x, y):
        with self.lock:
            return self.get(source_id).sample(x, y)

    def image(self, source_id):
        with self.lock:
            return (self.get(source_id).directory / "source.png").read_bytes()

    def preview(self, source_id, size, palette):
        workspace = setup_workspace(size, palette)
        with self.lock:
            grid = self.get(source_id).grid(size, palette)
            native = png(workspace, grid)
            return {"native": base64.b64encode(native).decode(),
                    "preview": base64.b64encode(png(workspace, grid, 8)).decode(),
                    "metrics": grid_metrics(grid), "size": size}

    def copy_into(self, source_id, directory, size, palette):
        with self.lock:
            draft = self.get(source_id)
            for name in ("original.bin", "source.png"):
                shutil.copyfile(draft.directory / name, directory / name)
            return draft.source, draft.grid(size, palette)
