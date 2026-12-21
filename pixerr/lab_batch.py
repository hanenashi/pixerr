"""Private frozen batch plans and a single sequential, consent-bound runner."""
import copy
import itertools
import math
from pathlib import Path
import random
import secrets
import shutil
import threading
import time

from .__main__ import atomic_write
from .engine import ValidationError, canonical, candidate, integer, read_json, require
from .lab_artist import (ALLOWLIST, DRAFT_STRATEGIES, SEEDED_STRATEGIES, ArtistFailure, build_prompt)
from .lab_core import area_samples, digest, grid_metrics, make_patch, model_grid, quantize_samples, read_frame, receipt
from .lab_setup import setup_workspace
from .render import png

from .lab_batch_results import BatchResults, groups

CAP = 64
APPROVAL_SECONDS = 1800
RECORD_LIMIT = 16 * 1024 * 1024
TERMINAL = ("completed", "cancelled", "interrupted", "halted", "deadline")


def unique_choices(values, allowed, message):
    require(type(values) is list and 0 < len(values) <= len(allowed), message)
    require(all(type(value) in (str, int) and value in allowed for value in values), message)
    require(len(set(values)) == len(values), message)
    return values


def text(value, maximum, label):
    require(type(value) is str and bool(value.strip()) and len(value) <= maximum, "Invalid " + label)
    return value


def attempt_counts(record):
    attempts = record["attempts"]
    counts = {}
    for attempt in attempts:
        status = attempt["status"]
        counts[status] = counts.get(status, 0) + 1
    started = sum(attempt.get("started") is not None for attempt in attempts)
    unknown = sum(attempt.get("started") is not None and
                  (attempt.get("prior_status",attempt["status"]) in ("interrupted", "cancelled") or
                   attempt.get("failure_kind") in ("timeout", "provider"))
                  for attempt in attempts)
    return {"total": len(attempts), "started": started,
            "live_attempts": started if record["plan"]["mode"] == "live" else 0,
            "unstarted": len(attempts) - started, "unknown": unknown, **counts}


class BatchLab(BatchResults):
    def __init__(self, store, cap=CAP):
        require(integer(cap, 1, CAP), "Invalid batch safety ceiling")
        self.store = store
        self.cap = cap
        self.root = store.root / ".batches"
        self.root.mkdir(mode=0o700, exist_ok=True)
        require(not self.root.is_symlink(), "Invalid batch storage")
        with store.lock:
            for directory in self.root.iterdir():
                if self.valid_id(directory.name) and directory.is_dir() and not directory.is_symlink():
                    record = self.load(directory.name)
                    if record["status"] == "running":
                        record.update(status="interrupted", finished=time.time(),
                                      error="Interrupted by server restart; no automatic replay")
                        for attempt in record["attempts"]:
                            if attempt["status"] in ("running", "queued"):
                                attempt.update(status="interrupted", finished=time.time(),
                                               error="Interrupted by server restart")
                        self.save(record)

    @staticmethod
    def valid_id(value):
        return type(value) is str and len(value) == 32 and all(c in "0123456789abcdef" for c in value)

    def directory(self, batch_id):
        require(self.valid_id(batch_id), "Unknown batch")
        directory = self.root / batch_id
        require(directory.is_dir() and not directory.is_symlink(), "Unknown batch")
        return directory

    def file(self, batch_id, name):
        directory = self.directory(batch_id)
        path = directory / name
        require(path.parent == directory and not path.is_symlink(), "Invalid batch artifact")
        return path

    def load(self, batch_id):
        record = read_json(self.file(batch_id, "batch.json"), RECORD_LIMIT)
        require(record["id"] == batch_id and record["plan_digest"] == digest(canonical(record["plan"]).encode()),
                "Frozen batch plan differs")
        require([attempt["id"] for attempt in record["attempts"]] ==
                [run["id"] for run in record["plan"]["runs"]], "Frozen attempt list differs")
        return record

    def save(self, record):
        data = canonical(record).encode()
        require(len(data) <= RECORD_LIMIT, "Batch storage limit reached")
        atomic_write(self.file(record["id"], "batch.json"), data)

    def approval(self, session):
        return {"nonce": secrets.token_hex(16), "session": digest(session.encode()),
                "expires": time.time() + APPROVAL_SECONDS, "consumed": False}

    def view(self, record, session):
        # The browser receives the frozen plan and outcomes, but never the
        # session binding or a nonce belonging to a different login.
        public = {key: value for key, value in record.items() if key != "approval"}
        approval = record["approval"]
        eligible = (record["status"] == "planned" and not approval["consumed"] and
                    approval["expires"] > time.time() and approval["session"] == digest(session.encode()))
        public["approval_nonce"] = approval["nonce"] if eligible else None
        public["counts"] = attempt_counts(record)
        public["groups"] = groups(record)
        public["active"] = record["status"] == "running"
        return public

    def get(self, batch_id, session):
        with self.store.lock:
            return self.view(self.load(batch_id), session)

    def list(self):
        with self.store.lock:
            rows = []
            for directory in self.root.iterdir():
                if self.valid_id(directory.name) and directory.is_dir() and not directory.is_symlink():
                    record = self.load(directory.name)
                    rows.append({"id": record["id"], "name": record["plan"]["name"],
                                 "mode": record["plan"]["mode"], "status": record["status"],
                                 "created": record["created"], "counts": attempt_counts(record)})
            return sorted(rows, key=lambda row: row["created"], reverse=True)

    def source_suggestion(self, experiment):
        from .lab_palette import SourcePalette
        with self.store.lock:
            state = self.store.load(experiment)
            rgba = read_frame(self.store.safe_file(experiment, "source.png"))
            suggested = SourcePalette(rgba).suggest(12, [])
            return {"source": state["source"], "name": state["name"], "framing": state["framing"],
                    "instructions": state["instructions"], "suggested": suggested,
                    "saved_palette": state["workspace"]["palette"],
                    "saved_locks": state.get("palette_locks", [False] * (len(state["workspace"]["palette"])-1))}

    def settings(self, data):
        mode = data.get("mode")
        require(mode in ("mock", "live"), "Choose mock or live")
        sizes = unique_choices(data.get("sizes"), (16, 32, 64), "Choose unique target sizes")
        strategies = unique_choices(data.get("strategies"), DRAFT_STRATEGIES, "Choose unique draft strategies")
        palettes = data.get("palettes")
        require(type(palettes) is list and 1 <= len(palettes) <= 8, "Choose 1–8 explicit palettes")
        names = set()
        for variant in palettes:
            require(type(variant) is dict, "Invalid palette variant")
            name = text(variant.get("name"), 64, "palette name")
            require(name not in names, "Duplicate palette name")
            names.add(name)
            setup_workspace(32, variant.get("palette"))
            locks = variant.get("locks")
            require(type(locks) is list and len(locks) == len(variant["palette"])-1 and
                    all(type(lock) is bool for lock in locks), "Invalid palette locks")
            text(variant.get("provenance"), 200, "palette provenance")
        pairs = data.get("models")
        require(type(pairs) is list and 1 <= len(pairs) <= 4, "Choose model/effort pairs")
        seen = set()
        for pair in pairs:
            require(type(pair) is dict, "Invalid model/effort")
            model, effort = pair.get("model"), pair.get("effort")
            require(type(model) is str and type(effort) is str and effort in ALLOWLIST.get(model, ()),
                    "Unsupported model/effort")
            require((model, effort) not in seen, "Duplicate model/effort")
            seen.add((model, effort))
            if mode == "live":
                require(self.store.live_enabled and {"model":model,"effort":effort} in self.store.choices,
                        "Live artist unavailable for selected pair")
        prompts = data.get("prompts")
        require(type(prompts) is list and 1 <= len(prompts) <= 8, "Enter 1–8 art directions")
        for prompt in prompts:
            text(prompt, 2000, "art direction")
        require(len(set(prompts)) == len(prompts), "Duplicate direction")
        repeats = data.get("repeats")
        require(integer(repeats, 1, self.cap), "Invalid repeat count")
        total = len(sizes)*len(strategies)*len(palettes)*len(pairs)*len(prompts)*repeats
        require(total <= self.cap, f"Plan exceeds the server ceiling of {self.cap} attempts")
        per_job, deadline = data.get("timeout"), data.get("deadline")
        require(integer(per_job, 1, 180), "Per-job timeout must be 1–180 seconds")
        require(integer(deadline, 1, self.cap*180), "Invalid total batch deadline")
        # Only canonical validated values are retained, not arbitrary client metadata.
        return {"mode": mode, "sizes": sizes, "strategies": strategies,
                "palettes": [{key: variant[key] for key in ("name", "palette", "locks", "provenance")}
                             for variant in palettes],
                "models": [{"model": pair["model"], "effort": pair["effort"]} for pair in pairs],
                "prompts": prompts, "repeats": repeats, "timeout": per_job, "deadline": deadline,
                "attempt_cap": total}

    def condition_workspace(self, condition):
        return setup_workspace(condition["size"], condition["palette"])

    def create(self, data, session):
        settings = self.settings(data)
        experiment = data.get("source_experiment")
        with self.store.lock:
            source = self.store.load(experiment)
            frame = self.store.safe_file(experiment, "source.png").read_bytes()
            original = self.store.safe_file(experiment, "original.bin").read_bytes()
        batch_id = secrets.token_hex(16)
        directory = self.root / (".prepare-" + batch_id)
        directory.mkdir(mode=0o700)
        try:
            atomic_write(directory / "source.png", frame)
            atomic_write(directory / "original.bin", original)
            rgba = read_frame(directory / "source.png")
            conditions = []
            for size in settings["sizes"]:
                samples = area_samples(rgba, 512, size)
                for variant in settings["palettes"]:
                    workspace = setup_workspace(size, variant["palette"])
                    grid = quantize_samples(samples, variant["palette"])
                    index = len(conditions)
                    preview, native = png(workspace, grid, 8), png(workspace, grid)
                    atomic_write(directory / f"baseline-{index}-8.png", preview)
                    atomic_write(directory / f"baseline-{index}-1.png", native)
                    conditions.append({"id": index, "size": size, **variant, "baseline": grid,
                                       "grid_sha256": digest(canonical(grid).encode()),
                                       "preview_sha256": digest(preview), "native_sha256": digest(native)})
            runs = []
            for condition, strategy, pair, prompt_index, repeat in itertools.product(
                    conditions, settings["strategies"], settings["models"],
                    range(len(settings["prompts"])), range(1, settings["repeats"]+1)):
                seed = condition["baseline"] if strategy in SEEDED_STRATEGIES else None
                prompt = build_prompt(self.condition_workspace(condition), settings["prompts"][prompt_index],
                                      source["framing"], strategy, source["instructions"], seed)
                runs.append({"id": secrets.token_hex(16), "condition": condition["id"], "strategy":strategy,
                             **pair, "prompt":prompt_index, "repeat":repeat, "input_prompt":prompt,
                             "seed": None if seed is None else {"kind":"baseline",
                                 "grid_sha256": condition["grid_sha256"],
                                 "preview_sha256":condition["preview_sha256"], "scale":8}})
            random.Random(0).shuffle(runs)
            for order, run in enumerate(runs, 1):
                run["order"] = order
            plan = {"version": 1, **settings, "name": text(data.get("name"),80,"batch name"),
                    "source_experiment": experiment, "source": source["source"], "source_profile":source.get("profile"),
                    "framing": source["framing"], "instructions":source["instructions"],
                    "reference_sha256":digest(frame), "original_sha256":digest(original),
                    "question": text(data.get("question","Custom"),120,"research question"),
                    "conditions": conditions, "runs":runs, "execution_order":"deterministic shuffle"}
            record = self.new_record(batch_id, plan, session)
            atomic_write(directory / "batch.json", canonical(record).encode())
            with self.store.lock:
                directory.rename(self.root / batch_id)
                return self.view(record, session)
        except Exception:
            if directory.exists():
                shutil.rmtree(directory)
            raise

    def new_record(self, batch_id, plan, session):
        blind_order = [run["id"] for run in plan["runs"]]
        random.Random(int(batch_id, 16)).shuffle(blind_order)
        return {"id":batch_id, "created":time.time(), "status":"planned",
                "plan":plan, "plan_digest":digest(canonical(plan).encode()),
                "approval":self.approval(session), "blind_order":blind_order,
                "attempts":[{"id":run["id"], "status":"planned"} for run in plan["runs"]]}

    def refresh_approval(self, batch_id, session):
        with self.store.lock:
            record = self.load(batch_id)
            require(record["status"] == "planned" and not record["approval"]["consumed"], "Plan already launched")
            record["approval"] = self.approval(session)
            self.save(record)
            return self.view(record, session)

    def verify_condition(self, batch_id, condition):
        workspace = self.condition_workspace(condition)
        grid = condition["baseline"]
        candidate(workspace, make_patch(workspace, grid))
        require(digest(canonical(grid).encode()) == condition["grid_sha256"], "Baseline grid differs")
        preview = self.file(batch_id, f"baseline-{condition['id']}-8.png").read_bytes()
        native = self.file(batch_id, f"baseline-{condition['id']}-1.png").read_bytes()
        require(preview == png(workspace, grid, 8) and digest(preview) == condition["preview_sha256"] and
                native == png(workspace, grid) and digest(native) == condition["native_sha256"], "Baseline PNG differs")
        return workspace, preview

    def verify_prompt(self, plan, run, workspace, condition):
        seed = condition["baseline"] if run["strategy"] in SEEDED_STRATEGIES else None
        expected = build_prompt(workspace, plan["prompts"][run["prompt"]], plan["framing"],
                                run["strategy"], plan["instructions"], seed)
        expected_seed = None if seed is None else {"kind":"baseline","grid_sha256":condition["grid_sha256"],
                                                  "preview_sha256":condition["preview_sha256"],"scale":8}
        require(expected == run["input_prompt"] and run["seed"] == expected_seed, "Frozen artist inputs differ")

    def verify_plan(self, record):
        plan, batch_id = record["plan"], record["id"]
        require(0 < len(plan["runs"]) == plan["attempt_cap"] <= self.cap, "Attempt cap differs")
        require(plan["mode"] in ("live", "mock") and integer(plan["timeout"], 1, 180) and
                integer(plan["deadline"], 1, self.cap*180), "Invalid frozen limits")
        require(digest(self.file(batch_id, "source.png").read_bytes()) == plan["reference_sha256"],
                "Frozen reference differs")
        for condition in plan["conditions"]:
            self.verify_condition(batch_id, condition)
        for run in plan["runs"]:
            require(run["strategy"] in DRAFT_STRATEGIES and run["effort"] in ALLOWLIST.get(run["model"], ()),
                    "Frozen strategy or model differs")
            if plan["mode"] == "live":
                require(self.store.live_enabled and {"model":run["model"],"effort":run["effort"]} in self.store.choices,
                        "Live artist unavailable for frozen plan")
            condition = plan["conditions"][run["condition"]]
            self.verify_prompt(plan, run, self.condition_workspace(condition), condition)

    def launch(self, batch_id, data, session):
        with self.store.lock:
            record = self.load(batch_id)
            approval, plan = record["approval"], record["plan"]
            require(record["status"] == "planned" and not approval["consumed"], "Batch approval already consumed")
            require(approval["session"] == digest(session.encode()) and approval["expires"] > time.time(),
                    "Batch approval expired; explicitly refresh the frozen plan")
            require(data.get("digest") == record["plan_digest"] and data.get("nonce") == approval["nonce"],
                    "Batch plan or approval differs")
            require(set(data) <= {"digest","nonce","consent"}, "Unexpected approval field")
            if plan["mode"] == "live":
                require(data.get("consent") is True, "Explicit live batch consent required")
            require(self.store.active is None, "Another artist job is still active")
            self.verify_plan(record)
            approval["consumed"] = True
            record.update(status="running", started=time.time(), deadline_at=time.time()+plan["deadline"])
            for attempt in record["attempts"]:
                attempt["status"] = "queued"
            self.save(record)
            cancel = threading.Event()
            self.store.active = (batch_id, "batch", cancel)
            thread = threading.Thread(target=self.run, args=(batch_id, cancel, time.monotonic()+plan["deadline"]),
                                      daemon=True)
            self.store.threads.add(thread)
            try:
                thread.start()
            except RuntimeError:
                self.store.active = None
                self.store.threads.discard(thread)
                self.finish(record, "halted", "Unable to start batch worker")
            return self.view(record, session)

    def finish(self, record, status, message=None):
        record.update(status=status, finished=time.time(), error=message)
        for attempt in record["attempts"]:
            if attempt["status"] == "queued":
                attempt.update(status="cancelled", finished=time.time(), error=message or "Batch ended")
        self.save(record)

    def cancel(self, batch_id, session):
        with self.store.lock:
            record = self.load(batch_id)
            require(record["status"] == "running" and self.store.active and
                    self.store.active[:2] == (batch_id, "batch"), "Batch is not active")
            record["cancel_requested"] = True
            self.store.active[2].set()
            for attempt in record["attempts"]:
                if attempt["status"] == "queued":
                    attempt.update(status="cancelled", finished=time.time(), error="Cancelled by owner")
            self.save(record)
            return self.view(record, session)

    def run(self, batch_id, cancel, deadline):
        try:
            while True:
                with self.store.lock:
                    record = self.load(batch_id)
                    if cancel.is_set():
                        self.finish(record, "cancelled", "Cancelled"); return
                    index = next((i for i,a in enumerate(record["attempts"]) if a["status"] == "queued"), None)
                    if index is None:
                        self.finish(record, "completed"); return
                    if deadline-time.monotonic() < 1:
                        self.finish(record, "deadline", "Total batch deadline reached"); return
                    plan = record["plan"]
                    run = plan["runs"][index]
                    condition = plan["conditions"][run["condition"]]
                    try:
                        require(digest(self.file(batch_id,"source.png").read_bytes()) == plan["reference_sha256"],
                                "Frozen source differs")
                        workspace, seed_preview = self.verify_condition(batch_id, condition)
                        self.verify_prompt(plan, run, workspace, condition)
                    except (ValidationError, OSError):
                        self.finish(record, "halted", "Frozen input verification failed"); return
                    remaining = math.floor(deadline-time.monotonic())
                    if remaining < 1:
                        self.finish(record, "deadline", "Total batch deadline reached"); return
                    # Persist dispatch before entering the bounded invocation.
                    attempt = record["attempts"][index]
                    attempt.update(status="running", started=time.time(),
                                   timeout=min(plan["timeout"], remaining))
                    self.save(record)
                began = time.monotonic()
                outcome, halt = self.run_attempt(batch_id, plan, run, condition, workspace, seed_preview,
                                                cancel, attempt["timeout"])
                with self.store.lock:
                    record = self.load(batch_id)
                    current = record["attempts"][index]
                    outcome.setdefault("metadata", {"usage":None})
                    elapsed = round(time.monotonic()-began, 3)
                    outcome["metadata"].setdefault("elapsed_seconds", elapsed)
                    if cancel.is_set():
                        outcome = {"status":"cancelled", "error":"Cancelled",
                                   "metadata":outcome["metadata"]}
                    current.update(outcome, finished=time.time(), elapsed_seconds=elapsed)
                    self.save(record)
                    if halt and not cancel.is_set():
                        self.finish(record, "halted", "Stopped after provider or safety failure")
                        return
        except Exception:
            # An unexpected internal failure must never replay a dispatched attempt.
            with self.store.lock:
                try:
                    record = self.load(batch_id)
                    for attempt in record["attempts"]:
                        if attempt["status"] == "running":
                            attempt.update(status="interrupted", finished=time.time(),
                                           error="Uncertain outcome after worker failure")
                    self.finish(record, "halted", "Batch worker failed")
                except (ValidationError, OSError):
                    pass
        finally:
            with self.store.lock:
                if self.store.active and self.store.active[:2] == (batch_id, "batch"):
                    self.store.active = None
                self.store.threads.discard(threading.current_thread())

    def run_attempt(self, batch_id, plan, run, condition, workspace, seed_preview, cancel, timeout):
        strategy = run["strategy"]
        seed = condition["baseline"] if strategy in SEEDED_STRATEGIES else None
        metadata = {"usage": None}
        try:
            if cancel.is_set():
                raise ArtistFailure("Cancelled", kind="cancelled")
            if plan["mode"] == "mock":
                response, metadata = self.store.mock_runner(workspace, seed, False, cancel, strategy=strategy)
            else:
                response, metadata = self.store.live_runner(
                    self.file(batch_id, "source.png"), workspace, plan["prompts"][run["prompt"]],
                    plan["framing"], run["model"], run["effort"], None, cancel,
                    timeout=timeout, instructions=plan["instructions"], strategy=strategy,
                    seed_grid=seed, seed_preview=seed_preview if seed is not None else None)
            grid = model_grid(response, workspace)
            proposal = make_patch(workspace, grid)
            grid = candidate(workspace, proposal)
            require(proposal["cells"], "Artist returned unchanged artwork")
            preview, native = png(workspace, grid, 8), png(workspace, grid)
            review = receipt(workspace, proposal, preview)
            atomic_write(self.file(batch_id, run["id"]+"-8.png"), preview)
            atomic_write(self.file(batch_id, run["id"]+"-1.png"), native)
            return {"status":"succeeded","grid":grid,"proposal":proposal,"review":review,
                    "review_digest":digest(canonical(review).encode()),"native_sha256":digest(native),
                    "notes":response["artistic_notes"],"metrics":grid_metrics(grid),
                    "changed_cells":len(proposal["cells"]),"metadata":metadata}, False
        except ValidationError:
            return {"status":"failed","failure_kind":"invalid","error":"Artist output failed pixel validation",
                    "metadata":metadata}, False
        except ArtistFailure as exc:
            kind = exc.kind
            metadata = exc.metadata or metadata
            return {"status":"failed","failure_kind":kind,"error":{
                        "invalid":"Invalid artist response","timeout":"Artist timed out",
                        "cancelled":"Cancelled","provider":"Artist provider or safety failure"}.get(kind,"Artist failed"),
                    "metadata":metadata}, kind not in ("invalid","timeout","cancelled")
        except Exception:
            return {"status":"failed","failure_kind":"provider","error":"Artist invocation failed",
                    "metadata":metadata}, True

    def resume(self, batch_id, session):
        with self.store.lock:
            parent = self.load(batch_id)
            require(parent["status"] in TERMINAL, "Wait until the batch stops")
            require(not parent.get("remaining_plan_deleted"), "Remaining plan was permanently deleted")
            if parent.get("remaining_plan_id"):
                child_id = parent["remaining_plan_id"]
                if (self.root / child_id).is_dir():
                    return self.view(self.load(child_id), session)
            else:
                child_id = secrets.token_hex(16)
            unstarted = {attempt["id"] for attempt in parent["attempts"] if attempt.get("started") is None}
            require(unstarted, "No unstarted attempts remain")
            plan = copy.deepcopy(parent["plan"])
            plan["runs"] = [dict(run, parent_attempt_id=run["id"], id=secrets.token_hex(16))
                            for run in plan["runs"] if run["id"] in unstarted]
            for order, run in enumerate(plan["runs"],1):
                run["order"] = order
            counts = attempt_counts(parent)
            plan.update(name=plan["name"][:68]+" (remaining)", attempt_cap=len(plan["runs"]),
                        resumed_from={"batch_id":batch_id,"consumed":counts["started"],
                                      "unknown":counts["unknown"]})
            parent["remaining_plan_id"] = child_id
            self.save(parent)
            directory = self.root / (".prepare-" + secrets.token_hex(16))
            directory.mkdir(mode=0o700)
            try:
                names = ["source.png", "original.bin"]
                for condition in plan["conditions"]:
                    names += [f"baseline-{condition['id']}-1.png",f"baseline-{condition['id']}-8.png"]
                for name in names:
                    shutil.copyfile(self.file(batch_id,name), directory/name)
                record = self.new_record(child_id,plan,session)
                atomic_write(directory/"batch.json",canonical(record).encode())
                directory.rename(self.root/child_id)
                return self.view(record,session)
            except Exception:
                shutil.rmtree(directory)
                raise
