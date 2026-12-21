import base64
import copy
import http.client
import io
import json
from pathlib import Path
import secrets
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
import zipfile

from pixerr.engine import ValidationError, canonical, new_workspace
from pixerr.lab import LabServer
from pixerr.lab_artist import ArtistFailure, execute
from pixerr.lab_core import SYMBOLS, model_grid
from pixerr.lab_store import LabStore, mock_artist, response_for_grid
from pixerr.render import png
from test_lab import decoded_png

PALETTE = [[0, 0, 0, 0], [20, 30, 40, 255], [70, 120, 130, 255],
           [160, 195, 170, 255], [220, 140, 70, 255]]
CAPABILITIES = {"choices": [{"model": "gpt-6.1-terra", "effort": "medium"}],
                "authenticated": True, "cli": "test"}
NAME = "gpt-6.1-terra"


def source_png():
    state = new_workspace(4, 2, PALETTE)
    state["grid"] = [[0, 1, 2, 0], [0, 3, 4, 0]]
    return png(state, state["grid"], 8)


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.catalog = patch("pixerr.lab_store.catalog", return_value=CAPABILITIES)
        self.catalog.start()
        self.addCleanup(self.catalog.stop)
        self.store = LabStore(self.temp.name)
        self.addCleanup(lambda: self.store.close())

    def create(self, size=32, palette=PALETTE, image=None, **kwargs):
        return self.store.create({"name": "Test", "size": size, "palette": palette,
                                  "framing": "match", "image": base64.b64encode(
                                      source_png() if image is None else image).decode(), **kwargs})

    def request(self, state, refine=False, region=None, **kwargs):
        data = {"request_id": secrets.token_hex(16), "mode": "mock", "model": NAME,
                "effort": "medium", "base_revision": state["revision"], "refine": refine,
                "accepted_id": state["accepted_id"] if refine else None, "region": region,
                "direction": "test"}
        data.update(kwargs)
        return data

    def wait(self, experiment):
        deadline = time.monotonic() + 5
        while self.store.active and time.monotonic() < deadline:
            time.sleep(.02)
        self.assertIsNone(self.store.active)
        return self.store.get(experiment)["jobs"][-1]

    def generate(self, state, **kwargs):
        self.store.start(state["id"], self.request(state, **kwargs))
        return self.wait(state["id"])

    def approve(self, experiment, job):
        return self.store.decide(experiment, job["id"], True, {"digest": job["review_digest"]})

    def test_sizes_palette_frame_and_exports(self):
        palette16 = PALETTE + [[i, i + 1, i + 2, 255] for i in range(12)]
        for size, palette in ((16, PALETTE), (32, palette16), (64, palette16)):
            with self.subTest(size=size):
                state = self.create(size, palette)
                self.assertEqual(state["source"]["fit"], [0, 128, 512, 256])
                job = self.generate(state)
                self.assertEqual(job["status"], "completed")
                self.assertEqual(state["revision"], 0)
                accepted = self.approve(state["id"], job)
                self.assertEqual(accepted["revision"], 1)
                for kind, ident in (("baseline", None), ("accepted", None), ("candidate", job["id"])):
                    width, height, native = decoded_png(self.store.image(state["id"], kind, 1, ident))
                    self.assertEqual((width, height), (size, size))
                    self.assertTrue(all(pixel in palette for row in native for pixel in row))
                    width, height, preview = decoded_png(self.store.image(state["id"], kind, 8, ident))
                    self.assertEqual((width, height), (size * 8, size * 8))
                    self.assertTrue(all(pixel == native[y//8][x//8]
                                        for y, row in enumerate(preview) for x, pixel in enumerate(row)))
                with zipfile.ZipFile(io.BytesIO(self.store.export(state["id"]))) as archive:
                    self.assertNotIn("source.png", archive.namelist())
                    self.assertNotIn("original.bin", archive.namelist())
                    self.assertIn("experiment.json", archive.namelist())
                with zipfile.ZipFile(io.BytesIO(self.store.export(state["id"], True))) as archive:
                    self.assertIn("source.png", archive.namelist())

    def test_raster_formats_orientation_and_bad_uploads(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "input.png"
            source.write_bytes(source_png())
            for ext in ("jpg", "webp"):
                output = source.with_suffix("." + ext)
                subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(source),
                                "-frames:v", "1", str(output)], check=True)
                raw = output.read_bytes()
                if ext == "jpg":
                    # EXIF orientation 6: rotate 90° clockwise.
                    exif = b"Exif\0\0" + b"MM\0*\0\0\0\x08" + struct.pack(">H", 1)
                    exif += struct.pack(">HHIHH", 0x0112, 3, 1, 6, 0) + b"\0\0\0\0"
                    raw = raw[:2] + b"\xff\xe1" + struct.pack(">H", len(exif) + 2) + exif + raw[2:]
                state = self.create(image=raw)
                self.assertEqual(state["source"]["format"], "jpeg" if ext == "jpg" else "webp")
                if ext == "jpg":
                    self.assertEqual(state["source"]["oriented_dimensions"], [16, 32])
                    self.assertEqual(state["source"]["fit"], [128, 0, 256, 512])
        count = len(self.store.list())
        for bad in (b"<svg></svg>", b"\x89PNG\r\n\x1a\ntruncated", b"x" * (8*1024*1024+1)):
            with self.assertRaises(ValueError):
                self.create(image=bad)
        self.assertEqual(len(self.store.list()), count)
        with self.assertRaises(ValidationError):
            self.create(palette=PALETTE + [PALETTE[1]])
        with self.assertRaises(ValidationError):
            self.create(palette=PALETTE[:-1] + [[1, 1, 1, 127]])

    def test_reject_digest_tampering_stale_and_selection(self):
        state = self.create()
        one = self.generate(state)
        two = self.generate(state)
        before = self.store.load(state["id"])["workspace"]
        with self.assertRaises(ValidationError):
            self.store.decide(state["id"], one["id"], True, {"digest": "0"*64})
        preview = self.store.safe_file(state["id"], one["id"] + "-preview.png")
        raw = preview.read_bytes()
        preview.write_bytes(raw + b"x")
        with self.assertRaises(ValidationError):
            self.approve(state["id"], one)
        preview.write_bytes(raw)
        record = self.store.load(state["id"])
        original_proposal = copy.deepcopy(record["jobs"][0]["proposal"])
        record["jobs"][0]["proposal"]["cells"][0][2] = 0
        self.store.save(record)
        with self.assertRaises(ValidationError):
            self.approve(state["id"], one)
        record["jobs"][0]["proposal"] = original_proposal
        self.store.save(record)
        self.assertEqual(before, self.store.load(state["id"])["workspace"])
        accepted = self.approve(state["id"], one)
        with self.assertRaises(ValidationError):
            self.approve(state["id"], two)
        self.store.decide(state["id"], two["id"], False, {})
        prior = copy.deepcopy(self.store.load(state["id"])["workspace"])
        def malicious(workspace, baseline, refine, cancel, strategy=None):
            grid = copy.deepcopy(workspace["grid"])
            grid[0][0] = (grid[0][0] + 1) % len(workspace["palette"])
            return response_for_grid(grid, workspace), {"usage": None}
        self.store.mock_runner = malicious
        failed = self.generate(accepted, refine=True, region=[10, 8, 21, 23])
        self.assertEqual(failed["status"], "failed")
        self.assertIn("selection", failed["error"])
        self.assertEqual(prior, self.store.load(state["id"])["workspace"])
        self.store.mock_runner = mock_artist
        job = self.generate(accepted, refine=True, region=[10, 8, 21, 23])
        self.assertEqual(job["status"], "completed")
        refined = self.approve(state["id"], job)
        self.assertEqual(refined["revision"], 2)
        current = self.store.load(state["id"])["workspace"]
        for y in range(32):
            for x in range(32):
                if not (10 <= x <= 21 and 8 <= y <= 23):
                    self.assertEqual(prior["grid"][y][x], current["grid"][y][x])
        self.assertIsNone(current["selection"])
        before=self.store.safe_file(state["id"],"state.json").read_bytes()
        with self.assertRaises(ValidationError):
            self.store.fork_candidate(state["id"],two["id"],{"digest":"wrong"})
        fork=self.store.fork_candidate(state["id"],two["id"],{"digest":two["review_digest"]})
        self.assertEqual(fork["parent"]["attempt_id"],two["id"])
        self.assertEqual(self.store.image(fork["id"],"accepted",1),
                         self.store.image(state["id"],"candidate",1,two["id"]))
        self.assertEqual(self.store.safe_file(state["id"],"state.json").read_bytes(),before)
        from scripts.verify_review_zip import verify
        path=Path(self.temp.name)/"manual-review.zip"
        path.write_bytes(self.store.export(state["id"]))
        self.assertEqual(verify(path)[0],len(refined["jobs"]))

    def test_manager_prune_and_delete(self):
        state=self.create()
        accepted=self.generate(state)
        state=self.approve(state["id"],accepted)
        request=self.request(state)
        self.store.start(state["id"],request)
        discarded=self.wait(state["id"])
        manager=self.store.manager
        before=copy.deepcopy(self.store.load(state["id"])["workspace"])
        with self.assertRaises(ValidationError):
            manager.delete_jobs("experiment",state["id"],{"ids":[accepted["id"]],"confirmation":"DELETE"})
        with self.assertRaises(ValidationError):
            manager.delete_jobs("experiment",state["id"],{"ids":[discarded["id"]]})
        manager.delete_jobs("experiment",state["id"],{"ids":[discarded["id"]],"confirmation":"DELETE"})
        self.assertEqual(self.store.load(state["id"])["workspace"],before)
        self.assertFalse(self.store.safe_file(state["id"],discarded["id"]+"-native.png").exists())
        self.assertEqual(len(self.store.get(state["id"])["jobs"]),1)
        self.store.start(state["id"],request)
        self.assertIsNone(self.store.active)  # consumed request cannot be dispatched again
        self.assertEqual(len(self.store.get(state["id"])["jobs"]),1)
        second=self.create()
        self.store.start(second["id"],self.request(second))
        with self.assertRaises(ValidationError):
            manager.delete_records({"confirmation":"DELETE","records":[{"kind":"experiment","id":second["id"]}]})
        self.wait(second["id"])
        manager.delete_records({"confirmation":"DELETE","records":[{"kind":"experiment","id":second["id"]}]})
        self.assertFalse((self.store.root/second["id"]).exists())
        self.assertEqual(len(manager.records()),1)
        # Recover a persisted deletion whose artifact unlink was interrupted.
        orphan=self.store.safe_file(state["id"],discarded["id"]+"-native.png")
        orphan.write_bytes(b"synthetic orphan")
        pending=self.store.root/(".delete-"+"a"*32)
        pending.mkdir()
        (pending/"synthetic").write_text("pending cleanup")
        self.store.close()
        self.store=LabStore(self.temp.name)
        self.assertFalse(orphan.exists())
        self.assertFalse(pending.exists())
        self.assertEqual(self.store.load(state["id"])["workspace"],before)

    def test_duplicate_cancel_restart_and_live_consent(self):
        state = self.create()
        data = self.request(state)
        first = self.store.start(state["id"], data)
        duplicate = self.store.start(state["id"], data)
        self.assertEqual(len(duplicate["jobs"]), 1)
        with self.assertRaises(ValidationError):
            self.store.start(state["id"], self.request(state))
        self.store.cancel(state["id"], first["jobs"][0]["id"])
        job = self.wait(state["id"])
        self.assertEqual(job["status"], "cancelled")
        self.assertEqual(self.store.get(state["id"])["revision"], 0)
        with self.assertRaises(ValidationError):
            self.store.start(state["id"], self.request(state, mode="live", consent=True))
        calls = []
        def simulated_live(reference, workspace, direction, framing, model, effort, previous, cancel, **kwargs):
            calls.append((model, effort, previous))
            result = response_for_grid([[1]*32 for _ in range(32)], workspace)
            return result, {"elapsed_seconds": .1, "usage": {"input_tokens": 10}}
        self.store.live_enabled = True
        self.store.live_runner = simulated_live
        with self.assertRaises(ValidationError):
            self.store.start(state["id"], self.request(state, mode="live", consent=False))
        live = self.request(state, mode="live", consent=True)
        self.store.start(state["id"], live)
        job = self.wait(state["id"])
        self.assertEqual(job["status"], "completed")
        self.store.start(state["id"], live)
        self.assertEqual(len(calls), 1)
        record = self.store.load(state["id"])
        record["jobs"][-1]["status"] = "running"
        self.store.save(record)
        self.store.close()
        self.store = LabStore(self.temp.name)
        restored = self.store.get(state["id"])
        self.assertEqual(restored["jobs"][-1]["status"], "failed")
        self.assertEqual(restored["revision"], 0)
        self.assertEqual(len(calls), 1)

    def test_http_host_origin_auth_and_no_source_default(self):
        token = secrets.token_urlsafe(32)
        server = LabServer(0, self.store, token)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)
        port = server.server_port
        origin = f"http://127.0.0.1:{port}"
        def request(method, route, body=None, cookie=None, host=None, other_origin=None):
            headers = {"Host": host or f"127.0.0.1:{port}"}
            if body is not None:
                headers.update({"Content-Type":"application/json", "Origin":other_origin or origin,
                                "X-PIXERR-Request":"1"})
                body = json.dumps(body)
            if cookie:
                headers["Cookie"] = cookie
            connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            connection.request(method, route, body, headers)
            response = connection.getresponse()
            result = response.status, dict(response.getheaders()), response.read()
            connection.close()
            return result
        self.assertEqual(request("GET", "/api/status")[0], 401)
        self.assertEqual(request("GET", "/", host="evil.example")[0], 403)
        self.assertEqual(request("POST", "/api/login", {"token": token}, other_origin="http://evil.example")[0], 403)
        status, headers, _ = request("POST", "/api/login", {"token": token})
        self.assertEqual(status, 200)
        self.assertIn("HttpOnly", headers["Set-Cookie"])
        self.assertIn("SameSite=Strict", headers["Set-Cookie"])
        cookie = headers["Set-Cookie"].split(";")[0]
        self.assertEqual(request("GET", "/api/status", cookie=cookie)[0], 200)
        state = self.create()
        self.assertEqual(request("GET", f"/api/experiments/{state['id']}/image/source/1")[0], 401)
        self.assertEqual(request("POST", f"/api/experiments/{state['id']}/jobs", self.request(state),
                                 cookie=cookie, other_origin="http://evil.example")[0], 403)
        self.assertEqual(request("POST", f"/api/experiments/{state['id']}", {"size": 64}, cookie=cookie)[0], 404)
        status, _, raw = request("GET", f"/api/experiments/{state['id']}/export", cookie=cookie)
        self.assertEqual(status, 200)
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            self.assertNotIn("source.png", archive.namelist())
        self.assertEqual(request("GET", "/api/experiments/../image/source/1", cookie=cookie)[0], 400)
        upload = {"count": 12, "image": base64.b64encode(source_png()).decode()}
        self.assertEqual(request("POST", "/api/setup", upload)[0], 401)
        self.assertEqual(request("POST", "/api/setup", upload, cookie=cookie,
                                 other_origin="http://evil.example")[0], 403)
        before = len(self.store.list())
        status, _, raw = request("POST", "/api/setup", upload, cookie=cookie)
        self.assertEqual(status, 201)
        setup_id = json.loads(raw)["id"]
        self.assertEqual(len(self.store.list()), before)
        self.assertEqual(request("GET", f"/api/setup/{setup_id}/source")[0], 401)
        self.assertEqual(request("GET", f"/api/setup/{setup_id}/source", cookie=cookie)[0], 200)
        self.assertEqual(request("POST", f"/api/setup/{setup_id}/suggest",
                                 {"count": 4, "locks": [PALETTE[1]] * 2}, cookie=cookie)[0], 400)
        self.assertEqual(request("POST", f"/api/setup/{setup_id}/discard", {}, cookie=cookie)[0], 200)
        self.assertEqual(request("GET", f"/api/setup/{setup_id}/source", cookie=cookie)[0], 400)


class ArtistProcessTests(unittest.TestCase):
    def test_timeout_and_cancellation(self):
        with tempfile.TemporaryDirectory() as directory:
            command = [sys.executable, "-c", "import time;time.sleep(10)"]
            start = time.monotonic()
            with self.assertRaisesRegex(ArtistFailure, "timed out"):
                execute(command, "", Path(directory), threading.Event(), timeout=1)
            self.assertLess(time.monotonic() - start, 5)
            cancel = threading.Event()
            timer = threading.Timer(.2, cancel.set)
            timer.start()
            try:
                with self.assertRaisesRegex(ArtistFailure, "Cancelled"):
                    execute(command, "", Path(directory), cancel, timeout=5)
            finally:
                timer.cancel()

    def test_dynamic_invalid_response(self):
        state = new_workspace(64, 64, PALETTE)
        data = {"version": 1, "base_revision": 0, "artistic_notes": "test",
                "rows": ["0"*64]*64}
        self.assertEqual(len(model_grid(data, state)), 64)
        for row in ("0"*63, "G"+"0"*63):
            invalid = dict(data, rows=[row]+["0"*64]*63)
            with self.assertRaises(ValidationError):
                model_grid(invalid, state)


if __name__ == "__main__":
    unittest.main()
