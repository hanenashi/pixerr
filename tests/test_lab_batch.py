"""Synthetic batch acceptance and accounting regressions; no real inference."""
import copy
import csv
from scripts.verify_review_zip import verify
import io
import json
import zipfile
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from pixerr.engine import ValidationError, canonical, candidate
from pixerr.lab_artist import ArtistFailure
from pixerr.lab_core import digest
from pixerr.lab_store import LabStore, mock_artist, response_for_grid
from pixerr.render import png

ROOT = Path(__file__).resolve().parents[1]
CAPABILITIES = {"choices": [{"model":"gpt-6.2-sol","effort":"medium"}],
                "authenticated":True,"cli":"test"}
SESSION = "synthetic-test-login"


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.catalog = patch("pixerr.lab_store.catalog", return_value=CAPABILITIES)
        self.catalog.start()
        self.addCleanup(self.catalog.stop)
        self.calls = []
        self.store = LabStore(self.directory.name, mock_runner=self.mock)
        self.addCleanup(lambda: self.store.close())
        draft = self.store.setup.add(12, raw=(ROOT/"experiments/lab-l2/reference.png").read_bytes())
        self.source = self.store.create({"source_id":draft["id"],"name":"Synthetic","size":32,
                                         "palette":draft["palette"],"framing":"match"})
        self.original = self.store.safe_file(self.source["id"],"state.json").read_bytes()
        retro = __import__("json").loads((ROOT/"experiments/m2/settings.json").read_text())["palette"]
        self.options = {"name":"Starter","source_experiment":self.source["id"],"mode":"mock",
                        "sizes":[32],"strategies":["freehand","guided","hybrid"],
                        "palettes":[{"name":"Source","palette":draft["palette"],"locks":[False]*12,
                                     "provenance":"source-derived"},
                                    {"name":"M2","palette":retro,"locks":[False]*12,"provenance":"explicit preset"}],
                        "models":[{"model":"gpt-6.2-sol","effort":"medium"}],
                        "prompts":["Same direction"],"repeats":4,"timeout":10,"deadline":120}

    def mock(self, state, seed, refine, cancel, strategy):
        self.calls.append((copy.deepcopy(state),copy.deepcopy(seed),strategy))
        return mock_artist(state, seed, refine, cancel, strategy)

    def create(self, **kwargs):
        data=copy.deepcopy(self.options)
        data.update(kwargs)
        return self.store.batches.create(data, SESSION)

    def launch(self, record, session=SESSION, **kwargs):
        approval={"digest":record["plan_digest"],"nonce":record["approval_nonce"],"consent":True}
        approval.update(kwargs)
        return self.store.batches.launch(record["id"],approval,session)

    def wait(self, batch_id, timeout=30):
        deadline=time.monotonic()+timeout
        while self.store.active and time.monotonic()<deadline:
            time.sleep(.03)
        self.assertIsNone(self.store.active)
        return self.store.batches.load(batch_id)

    def assert_source_unchanged(self):
        self.assertEqual(self.store.safe_file(self.source["id"],"state.json").read_bytes(),self.original)

    def test_full_starter_24_sequential_independent_exact_pixels(self):
        record=self.create()
        self.assertEqual(record["counts"]["total"],24)
        self.assertEqual(len(self.calls),0)
        self.launch(record)
        with self.assertRaises(ValidationError):
            self.launch(record)
        saved=self.wait(record["id"])
        self.assertEqual(saved["status"],"completed")
        self.assertEqual(len(self.calls),24)
        self.assertEqual(sum(a["status"]=="succeeded" for a in saved["attempts"]),24)
        for run,attempt,call in zip(saved["plan"]["runs"],saved["attempts"],self.calls):
            condition=saved["plan"]["conditions"][run["condition"]]
            state,seed,strategy=call
            self.assertEqual(state["revision"],0)
            self.assertTrue(all(not any(row) for row in state["grid"]))
            self.assertEqual(state["palette"],condition["palette"])
            self.assertEqual(strategy,run["strategy"])
            self.assertEqual(seed,None if strategy=="freehand" else condition["baseline"])
            self.assertEqual(attempt["grid"],candidate(state,attempt["proposal"]))
            self.assertEqual(self.store.batches.file(saved["id"],run["id"]+"-1.png").read_bytes(),png(state,attempt["grid"]))
            self.assertEqual(self.store.batches.file(saved["id"],run["id"]+"-8.png").read_bytes(),png(state,attempt["grid"],8))
            self.assertEqual(attempt["review_digest"],digest(canonical(attempt["review"]).encode()))
            self.assertIsNotNone(attempt["started"])
        self.assert_source_unchanged()
        self.assertEqual(len(self.store.list()),1)
        path=Path(self.directory.name)/"review.zip"
        path.write_bytes(self.store.batches.export(saved["id"],False))
        self.assertEqual(verify(path),(24,26,3))

    def test_results_rating_fork_and_export(self):
        record=self.create(repeats=1)
        self.launch(record)
        saved=self.wait(record["id"])
        attempt=saved["attempts"][0]
        batch=self.store.batches
        bid, aid=saved["id"], attempt["id"]
        ratings={"recognizability":4,"shapes":None,"palette":3,"appeal":5}
        batch.rate(bid,aid,{"ratings":ratings,"comments":"=Synthetic \"quote\"\nline","favourite":True},SESSION)
        view=batch.get(bid,SESSION)
        self.assertEqual(view["attempts"][0]["ratings"],ratings)
        group=next(g for g in view["groups"] if g["ratings"]["appeal"]["known"])
        self.assertEqual(group["ratings"]["shapes"]["unknown"],1)
        self.assertEqual(group["usage_unknown"],1)
        self.assertGreater(group["elapsed"]["median"],0)
        with self.assertRaises(ValidationError):
            batch.fork(bid,aid,{"digest":"incorrect"})
        self.assertEqual(len(self.store.list()),1)
        fork=batch.fork(bid,aid,{"digest":attempt["review_digest"]})
        self.assertEqual(fork["revision"],1)
        self.assertEqual(fork["parent"]["attempt_id"],aid)
        self.assertEqual(self.store.load(fork["id"])["workspace"]["grid"],attempt["grid"])
        self.assertEqual(batch.fork(bid,aid,{"digest":attempt["review_digest"]})["id"],fork["id"])
        second=batch.fork(bid,aid,{"digest":attempt["review_digest"],"request_id":"a"*32})
        self.assertNotEqual(second["id"],fork["id"])
        self.assertEqual(self.store.load(second["id"])["workspace"]["grid"],attempt["grid"])
        self.assert_source_unchanged()
        # Simulate a pre-L2D stored plan and confirm export never rewrites it.
        legacy=batch.load(bid)
        legacy["plan"].pop("question",None)
        legacy["plan"].pop("source_profile",None)
        legacy["plan_digest"]=digest(canonical(legacy["plan"]).encode())
        batch.save(legacy)
        before=batch.file(bid,"batch.json").read_bytes()
        for include in (False,True):
            raw=batch.export(bid,include)
            path=Path(self.directory.name)/"legacy.zip"
            path.write_bytes(raw)
            verify(path)
            self.assertEqual(batch.file(bid,"batch.json").read_bytes(),before)
            with zipfile.ZipFile(io.BytesIO(raw)) as bundle:
                self.assertEqual("source.png" in bundle.namelist(),include)
                manifest=json.loads(bundle.read("manifest.json"))
                self.assertNotIn("approval",manifest)
                self.assertEqual(manifest["attempts"][0]["ratings"],ratings)
                self.assertIn("contact-sheet.svg",bundle.namelist())
                rows=list(csv.DictReader(io.StringIO(bundle.read("report.csv").decode())))
                self.assertTrue(rows[0]["comments"].startswith("'="))
                self.assertEqual(manifest["attempts"][0]["comments"],'=Synthetic "quote"\nline')
                self.assertEqual(bundle.read(f"candidates/{aid}-1x.png"),batch.image(bid,"candidate",1,aid))

    def test_manager_prune_batch_result_and_delete(self):
        record=self.create(repeats=1)
        self.launch(record)
        saved=self.wait(record["id"])
        attempt=saved["attempts"][0]
        manager=self.store.manager
        manager.delete_jobs("batch",record["id"],{"confirmation":"DELETE","ids":[attempt["id"]]})
        after=self.store.batches.load(record["id"])
        self.assertEqual(after["plan_digest"],saved["plan_digest"])
        self.assertEqual(after["attempts"][0]["status"],"pruned")
        self.assertEqual(after["attempts"][0]["prior_status"],"succeeded")
        self.assertNotIn("grid",after["attempts"][0])
        self.assertFalse(self.store.batches.file(record["id"],attempt["id"]+"-1.png").exists())
        self.assertEqual(self.store.batches.get(record["id"],SESSION)["counts"]["started"],6)
        path=Path(self.directory.name)/"pruned.zip"
        path.write_bytes(self.store.batches.export(record["id"],False))
        self.assertEqual(verify(path)[0],6)
        manager.delete_records({"confirmation":"DELETE","records":[{"kind":"batch","id":record["id"]}]})
        self.assertFalse((self.store.batches.root/record["id"]).exists())
        self.assert_source_unchanged()

    def test_delete_remaining_plan_disables_replay(self):
        parent=self.create(repeats=1,deadline=1)
        self.launch(parent)
        self.wait(parent["id"])
        child=self.store.batches.resume(parent["id"],SESSION)
        self.store.manager.delete_records({"confirmation":"DELETE","records":[{"kind":"batch","id":child["id"]}]})
        with self.assertRaises(ValidationError):
            self.store.batches.resume(parent["id"],SESSION)
        self.assertEqual(len(self.calls),0)

    def test_deadline_does_not_dispatch_outside_budget(self):
        record=self.create(repeats=1,deadline=1)
        self.launch(record)
        saved=self.wait(record["id"])
        self.assertEqual(saved["status"],"deadline")
        self.assertEqual(len(self.calls),0)
        self.assertEqual(sum(a.get("started") is not None for a in saved["attempts"]),0)

    def test_consent_binding_tamper_and_cap(self):
        record=self.create(repeats=1)
        for overrides in ({"digest":"bad"},{"nonce":"bad"},{"mode":"live"}):
            with self.assertRaises(ValidationError):self.launch(record,**overrides)
        with self.assertRaises(ValidationError):self.launch(record,session="different")
        path=self.store.batches.file(record["id"],"baseline-0-8.png")
        original=path.read_bytes()
        path.write_bytes(original+b"tamper")
        with self.assertRaises(ValidationError):self.launch(record)
        path.write_bytes(original)
        with self.assertRaises(ValidationError):self.create(repeats=64)
        self.assertFalse(self.store.batches.load(record["id"])["approval"]["consumed"])
        fresh=self.store.batches.refresh_approval(record["id"],"new-login")
        with self.assertRaises(ValidationError):self.launch(record)
        self.assertNotEqual(fresh["approval_nonce"],record["approval_nonce"])
        self.assertEqual(fresh["plan_digest"],record["plan_digest"])
        self.assertEqual(len(self.calls),0)

    def test_live_fake_validation_timeout_provider_failure_and_slot(self):
        self.store.live_enabled=True
        self.store.choices=CAPABILITIES["choices"]
        invocations=[]
        entered=threading.Event()
        proceed=threading.Event()
        def fake(reference,state,direction,framing,model,effort,previous,cancel,**kwargs):
            invocations.append((state,kwargs))
            if len(invocations)==1:
                entered.set()
                proceed.wait(4)
                grid=response_for_grid([[1]*32 for _ in range(32)],state)
                grid["rows"][0]="Z"*32
                return grid,{"usage":None}
            if len(invocations)==2:
                raise ArtistFailure("Job timed out",kind="timeout")
            raise ArtistFailure("Provider refused",kind="provider")
        self.store.live_runner=fake
        record=self.create(mode="live",repeats=1)
        with self.assertRaises(ValidationError):self.launch(record,consent=False)
        self.launch(record)
        self.assertTrue(entered.wait(3))
        with self.assertRaises(ValidationError):
            self.store.start(self.source["id"],{"request_id":"a"*32})
        proceed.set()
        saved=self.wait(record["id"])
        self.assertEqual(len(invocations),3)
        self.assertEqual(saved["status"],"halted")
        self.assertEqual([a["failure_kind"] for a in saved["attempts"][:3]],["invalid","timeout","provider"])
        self.assertEqual(sum(a.get("started") is not None for a in saved["attempts"]),3)
        self.assertEqual(sum(a["status"]=="cancelled" for a in saved["attempts"]),3)
        path=Path(self.directory.name)/"failed.zip"
        path.write_bytes(self.store.batches.export(record["id"],False))
        self.assertEqual(verify(path)[0],6)
        self.assert_source_unchanged()

    def test_cancel_restart_and_remaining_reapproval(self):
        record=self.create(repeats=1)
        # Simulate an abrupt process loss after durable dispatch, without replaying it.
        saved=self.store.batches.load(record["id"])
        saved["status"]="running"
        for a in saved["attempts"]:a["status"]="queued"
        saved["attempts"][0].update(status="running",started=time.time())
        saved["approval"]["consumed"]=True
        self.store.batches.save(saved)
        path=Path(self.directory.name)/"partial.zip"
        path.write_bytes(self.store.batches.export(record["id"],False))
        self.assertEqual(verify(path)[0],6)
        self.store.close()
        self.store=LabStore(self.directory.name,mock_runner=self.mock)
        interrupted=self.store.batches.get(record["id"],SESSION)
        self.assertEqual(interrupted["status"],"interrupted")
        path.write_bytes(self.store.batches.export(record["id"],False))
        self.assertEqual(verify(path)[0],6)
        self.assertEqual(interrupted["counts"]["started"],1)
        self.assertEqual(interrupted["counts"]["unknown"],1)
        self.assertEqual(len(self.calls),0)
        child=self.store.batches.resume(record["id"],SESSION)
        self.assertEqual(child["counts"]["total"],5)
        self.assertEqual(child["plan"]["resumed_from"]["unknown"],1)
        self.assertEqual(child["id"],self.store.batches.resume(record["id"],SESSION)["id"])
        self.assertNotIn(saved["attempts"][0]["id"],[r["parent_attempt_id"] for r in child["plan"]["runs"]])
        entered=threading.Event()
        def blocked(state,seed,refine,cancel,strategy):
            entered.set()
            cancel.wait(5)
            raise ArtistFailure("Cancelled",kind="cancelled")
        self.store.mock_runner=blocked
        self.launch(child)
        self.assertTrue(entered.wait(3))
        self.store.batches.cancel(child["id"],SESSION)
        finished=self.wait(child["id"])
        self.assertEqual(finished["status"],"cancelled")
        self.assertEqual(sum(a.get("started") is not None for a in finished["attempts"]),1)
        self.assert_source_unchanged()


if __name__ == "__main__":
    unittest.main()
