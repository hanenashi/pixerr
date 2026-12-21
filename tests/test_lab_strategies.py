import copy
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
import io
from unittest.mock import patch

from pixerr.engine import ValidationError, canonical, candidate, new_workspace
from pixerr.lab_artist import build_prompt, run_live
from pixerr.lab_core import digest, make_patch
from pixerr.lab_store import LabStore, mock_artist, response_for_grid
from pixerr.render import png
from test_workbench import CAPABILITIES, source_png

ROOT = Path(__file__).resolve().parents[1]


class StrategyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        catalog = patch("pixerr.lab_store.catalog", return_value=CAPABILITIES)
        catalog.start()
        self.addCleanup(catalog.stop)
        self.calls = []

        def spy(state, seed, refine, cancel, strategy):
            self.calls.append((copy.deepcopy(state), copy.deepcopy(seed), strategy))
            return mock_artist(state, seed, refine, cancel, strategy)

        self.store = LabStore(self.temp.name, mock_runner=spy)
        self.addCleanup(self.store.close)

    def create(self, size):
        draft = self.store.setup.add(12, raw=(ROOT / "experiments/lab-l2/reference.png").read_bytes())
        return self.store.create({"source_id": draft["id"], "name": "Synthetic study", "size": size,
                                  "palette": draft["palette"], "framing": "match"})

    def start(self, state, strategy, mode="mock", region=None):
        import secrets, time
        refine = strategy == "refine"
        request = {"request_id": secrets.token_hex(16), "base_revision": state["revision"],
                   "mode": mode, "model": "gpt-6.1-terra", "effort": "medium",
                   "strategy": strategy, "refine": refine, "consent": mode == "live",
                   "accepted_id": state["accepted_id"] if refine else None,
                   "region": region, "direction": "Synthetic test direction"}
        self.store.start(state["id"], request)
        deadline = time.monotonic() + 5
        while self.store.active and time.monotonic() < deadline:
            time.sleep(.02)
        self.assertIsNone(self.store.active)
        job = self.store.load(state["id"])["jobs"][-1]
        self.assertEqual(job["status"], "completed", job.get("error"))
        return job

    def accept(self, experiment, job):
        return self.store.decide(experiment, job["id"], True, {"digest": job["review_digest"]})

    def test_three_strategies_use_same_base_and_accepted_refinement_is_separate(self):
        for size in (16,32,64):
            state = self.create(size)
            experiment = state["id"]
            original = copy.deepcopy(self.store.load(experiment))
            base = original["baseline"]
            baseline_preview = png(original["workspace"], base, 8)
            jobs = {}
            for strategy in ("freehand", "guided", "hybrid"):
                job = jobs[strategy] = self.start(state, strategy)
                snapshot, seed, sent_strategy = self.calls[-1]
                self.assertEqual(sent_strategy, strategy)
                self.assertEqual(snapshot, original["workspace"])
                self.assertEqual(job["proposal"]["base_revision"], 0)
                self.assertEqual(self.store.load(experiment)["workspace"], original["workspace"])
                if strategy == "freehand":
                    self.assertIsNone(seed)
                    self.assertIsNone(job["inputs"]["seed"])
                    self.assertEqual(job["inputs"]["image_attachments"], ["framed_reference"])
                    self.assertNotIn("Indexed baseline grid", job["input_prompt"])
                else:
                    self.assertEqual(seed, base)
                    evidence = job["inputs"]["seed"]
                    self.assertEqual(evidence["grid_sha256"], digest(canonical(base).encode()))
                    self.assertEqual(evidence["preview_sha256"], digest(baseline_preview))
                    self.assertEqual(job["inputs"]["image_attachments"], ["framed_reference","baseline_preview"])
                    self.assertEqual(job["inputs"]["grid_input"],"baseline_grid")
                    self.assertIn("Indexed baseline grid", job["input_prompt"])
            self.assertNotEqual(jobs["guided"]["proposal"], jobs["hybrid"]["proposal"])
            updated = self.accept(experiment, jobs["guided"])
            with self.assertRaises(ValidationError):
                self.accept(experiment, jobs["hybrid"])
            self.store.decide(experiment,jobs["freehand"]["id"],False,{})
            before = copy.deepcopy(self.store.load(experiment)["workspace"])
            second = self.start(updated, "hybrid")
            self.assertEqual(second["base_revision"],1)
            self.assertEqual(second["proposal"]["base_revision"],1)
            self.assertEqual(self.calls[-1][1],base)
            self.assertEqual(self.store.load(experiment)["workspace"],before)
            self.store.decide(experiment,second["id"],False,{})
            refined = self.start(updated,"refine",region=[2,2,size-3,size-3])
            self.assertEqual(refined["inputs"]["seed"]["kind"],"accepted")
            self.assertEqual(refined["inputs"]["seed"]["grid_sha256"],digest(canonical(before["grid"]).encode()))
            self.assertEqual(refined["inputs"]["seed"]["preview_sha256"],digest(png(before,before["grid"],8)))
            self.assertEqual(self.calls[-1][1],before["grid"])
            self.assertTrue(all(2<=x<=size-3 and 2<=y<=size-3 for x,y,_ in refined["proposal"]["cells"]))
            self.accept(experiment,refined)
            self.assertEqual(self.store.load(experiment)["baseline"],base)
            with zipfile.ZipFile(io.BytesIO(self.store.export(experiment, True))) as bundle:
                saved=json.loads(bundle.read("experiment.json"))
                self.assertEqual(saved["baseline"],base)
                self.assertEqual(bundle.read("baseline-8x.png"),baseline_preview)
                self.assertEqual(saved["jobs"][1]["inputs"],jobs["guided"]["inputs"])
                self.assertIn("input_prompt",saved["jobs"][1])

    def test_live_mock_receives_exact_seed_without_changing_canonical(self):
        state = self.create(32)
        original = self.store.load(state["id"])
        observed = []
        def simulated_live(reference, snapshot, direction, framing, model, effort, previous, cancel, **kwargs):
            observed.append((snapshot,previous,kwargs))
            return response_for_grid(kwargs["seed_grid"],snapshot), {"usage":{"input_tokens":10}}
        self.store.live_enabled = True
        self.store.live_runner = simulated_live
        job = self.start(state,"guided",mode="live")
        snapshot, previous, kwargs = observed[0]
        self.assertIsNone(previous)
        self.assertEqual(kwargs["strategy"],"guided")
        self.assertEqual(kwargs["seed_grid"], original["baseline"])
        self.assertEqual(kwargs["seed_preview"],png(snapshot,original["baseline"],8))
        self.assertEqual(self.store.load(state["id"])["workspace"],original["workspace"])
        self.assertTrue(job["consent"])

    def test_adapter_rejects_wrong_preview_before_invocation(self):
        import threading
        state = new_workspace(16,16,[[0,0,0,0],[1,2,3,255]])
        seed = [[1]*16 for _ in range(16)]
        with patch("pixerr.lab_artist.execute") as execute:
            with self.assertRaises(ValidationError):
                run_live(ROOT/"experiments/lab-l2/reference.png",state,"test","match",
                         "gpt-6.1-terra","medium",None,threading.Event(),
                         strategy="guided",seed_grid=seed,seed_preview=b"tampered")
            execute.assert_not_called()


if __name__ == "__main__":
    unittest.main()
