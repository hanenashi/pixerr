import copy
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

from pixerr.engine import (ValidationError, apply, candidate, canonical, move_history,
                           new_workspace, read_json, validate_workspace)
from pixerr.mock import SETTINGS, bird
from pixerr.render import png


def workspace():
    return new_workspace(**copy.deepcopy(SETTINGS))


def patch(cells, revision=0):
    return {"version": 1, "base_revision": revision, "cells": cells}


def decoded_png(data):
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    position = 8
    compressed = b""
    while position < len(data):
        length, kind = struct.unpack_from(">I4s", data, position)
        payload = data[position + 8:position + 8 + length]
        crc, = struct.unpack_from(">I", data, position + 8 + length)
        assert zlib.crc32(kind + payload) == crc
        position += 12 + length
        if kind == b"IHDR":
            width, height, depth, color, compression, filtering, interlace = struct.unpack(">IIBBBBB", payload)
            assert (depth, color, compression, filtering, interlace) == (8, 6, 0, 0, 0)
        elif kind == b"IDAT":
            compressed += payload
        elif kind == b"IEND":
            assert position == len(data)
    raw = zlib.decompress(compressed)
    stride = width * 4 + 1
    assert len(raw) == stride * height
    rows = []
    for y in range(height):
        assert raw[y * stride] == 0
        rows.append([list(raw[y * stride + 1 + x * 4:y * stride + 5 + x * 4])
                     for x in range(width)])
    return width, height, rows


class EngineTests(unittest.TestCase):
    def test_invalid_batches_atomic(self):
        state = workspace()
        before = canonical(state)
        bad_cells = ([32, 0, 1], [-1, 0, 1], [0, 0, 99], [0, 0, -1],
                     [True, 0, 1], [0, 1.0, 1], [0, 0, False], [0, 0, 1],
                     [0, 0], {"x": 0})
        for bad in bad_cells:
            with self.subTest(bad=bad), self.assertRaises(ValidationError):
                apply(state, patch([[0, 0, 1], bad]))
            self.assertEqual(canonical(state), before)
        for proposal in (patch([], True), patch([], 1), dict(patch([]), operation="shell"),
                         patch([[0, 0, 1]] * 1025), dict(patch([]), version=True)):
            with self.subTest(proposal=str(proposal)[:100]), self.assertRaises(ValidationError):
                apply(state, proposal)
            self.assertEqual(canonical(state), before)

    def test_selection_lock_and_empty_selection(self):
        state = workspace()
        state["selection"] = [[0, 0], [1, 0]]
        state["locked"] = [[1, 0]]
        before = canonical(state)
        for cell in ([1, 0, 1], [2, 0, 1]):
            with self.assertRaises(ValidationError):
                apply(state, patch([[0, 0, 1], cell]))
            self.assertEqual(canonical(state), before)
        self.assertTrue(apply(state, patch([[0, 0, 1]])))
        state["selection"] = []
        with self.assertRaises(ValidationError):
            apply(state, patch([[0, 0, 0]], 1))

    def test_history_stale_and_noop(self):
        state = workspace()
        original = copy.deepcopy(state["grid"])
        proposal = bird(state)
        preview = candidate(state, proposal)
        self.assertEqual(state["grid"], original)
        self.assertTrue(apply(state, patch([[0, 0, 1]])))
        with self.assertRaises(ValidationError):
            apply(state, proposal)
        self.assertTrue(move_history(state, "undo"))
        self.assertEqual(state["grid"], original)
        with self.assertRaises(ValidationError):
            apply(state, proposal)
        before = canonical(state)
        self.assertFalse(apply(state, patch([], 2)))
        self.assertEqual(canonical(state), before)
        self.assertTrue(move_history(state, "redo"))
        self.assertEqual(state["grid"][0][0], 1)
        self.assertTrue(move_history(state, "undo"))
        self.assertTrue(apply(state, bird(state)))
        self.assertEqual(state["grid"], preview)
        self.assertFalse(move_history(state, "redo"))
        self.assertTrue(move_history(state, "undo"))
        self.assertEqual(state["grid"], original)
        self.assertTrue(move_history(state, "redo"))
        self.assertEqual(state["grid"], preview)

    def test_workspace_validation(self):
        for field, value in (("width", True), ("height", 65), ("revision", 1.0),
                             ("palette", [[0,0,0,0],[1,2,3,128]]),
                             ("grid", [[0]]), ("locked", [[32, 0]])):
            state = workspace()
            state[field] = value
            with self.subTest(field=field), self.assertRaises(ValidationError):
                validate_workspace(state)

    def test_png_exact_native_and_preview(self):
        state = workspace()
        apply(state, bird(state))
        grid = state["grid"]
        native = decoded_png(png(state, grid))
        self.assertEqual(native[:2], (32, 32))
        self.assertEqual(native[2], [[state["palette"][index] for index in row] for row in grid])
        width, height, enlarged = decoded_png(png(state, grid, 8))
        self.assertEqual((width, height), (256, 256))
        for y, row in enumerate(enlarged):
            self.assertEqual(row, [native[2][y // 8][x // 8] for x in range(width)])
        self.assertEqual(native[2][0][0], [0, 0, 0, 0])
        for scale in (0, True, 1.5, 17):
            with self.assertRaises(ValidationError):
                png(state, grid, scale)

    def test_committed_fixtures(self):
        root = Path(__file__).resolve().parents[1] / "fixtures"
        state = new_workspace(**read_json(root / "bird-settings.json"))
        proposal = read_json(root / "bird-patch.json")
        self.assertEqual(proposal, bird(state))
        self.assertEqual(read_json(root / "bird-invalid.json"), bird(state, invalid=True))
        grid = candidate(state, proposal)
        for filename, scale in (("bird.png", 1), ("bird-8x.png", 8)):
            self.assertEqual((root / filename).read_bytes(), png(state, grid, scale))

    def test_json_limits(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            for data in (b"{", b'{"x":NaN}', b'{"x":1,"x":2}', b"[" * 2000, b" " * (128 * 1024 + 1)):
                path.write_bytes(data)
                with self.assertRaises(ValidationError):
                    read_json(path)


class CliTests(unittest.TestCase):
    def test_concurrent_accept_only_one_revision_wins(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "workspace.json"
            state.write_text(canonical(workspace()))
            commands = []
            for x in (0, 1):
                proposal = root / f"patch-{x}.json"
                proposal.write_text(canonical(patch([[x, 0, 1]])))
                commands.append([sys.executable, "-m", "pixerr", "apply", str(state), str(proposal)])
            processes = [subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                         for command in commands]
            for process in processes:
                process.communicate(timeout=10)
            self.assertEqual(sorted(process.returncode for process in processes), [0, 1])
            final = read_json(state)
            self.assertEqual(final["revision"], 1)
            self.assertEqual(sum(final["grid"][0]), 1)
            self.assertEqual(len(final["undo"]), 1)

    def test_review_reject_apply_export_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "workspace.json"
            settings = root / "settings.json"
            proposal = root / "patch.json"
            bad = root / "bad.json"
            settings.write_text(canonical(SETTINGS))
            proposal.write_text(canonical(bird(workspace())))
            bad.write_text(canonical(bird(workspace(), invalid=True)))

            def cli(*args, ok=True):
                result = subprocess.run([sys.executable, "-m", "pixerr", *map(str, args)],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 0 if ok else 1, result.stderr)
                return json.loads(result.stdout if ok else result.stderr)

            cli("init", state, settings)
            original = state.read_bytes()
            self.assertEqual(cli("mock", state), bird(workspace()))
            self.assertEqual(cli("mock", state, "--invalid"), bird(workspace(), invalid=True))
            cli("preview", state, proposal, root / "candidate.png", "--scale", 8)
            cli("reject", state, proposal)
            cli("apply", state, bad, ok=False)
            cli("preview", state, bad, root / "invalid.png", ok=False)
            self.assertFalse((root / "invalid.png").exists())
            self.assertEqual(state.read_bytes(), original)
            self.assertTrue(cli("apply", state, proposal)["changed"])
            accepted = cli("inspect", state)
            cli("export", state, root / "native.png")
            self.assertEqual(decoded_png((root / "native.png").read_bytes())[2],
                             [[accepted["palette"][index] for index in row] for row in accepted["grid"]])
            cli("undo", state)
            self.assertEqual(cli("inspect", state)["grid"], workspace()["grid"])
            cli("apply", state, proposal, ok=False)
            cli("redo", state)
            self.assertEqual(cli("inspect", state)["grid"], accepted["grid"])
            cli("export", state, root / "again.png", "--scale", 8)
            self.assertEqual((root / "again.png").read_bytes(), (root / "candidate.png").read_bytes())


if __name__ == "__main__":
    unittest.main()
