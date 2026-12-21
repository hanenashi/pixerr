"""Private experiment persistence and serialized, single-shot artist jobs."""
import copy
import fcntl
from pathlib import Path
import re
import secrets
import shutil
import threading
import time

from .__main__ import atomic_write
from .engine import (ValidationError, apply, candidate, canonical, integer, new_workspace,
                     read_json, require, validate_workspace)
from .lab_artist import (ALLOWLIST, DEFAULT_DIRECTION, DRAFT_STRATEGIES, SEEDED_STRATEGIES,
                         ArtistFailure, build_prompt, catalog, run_live)
from .lab_core import SYMBOLS, baseline, digest, grid_metrics, make_patch, model_grid, receipt
from .lab_setup import SetupCache, decode_upload, normalize_files, setup_workspace
from .render import png

ID = re.compile(r"[a-f0-9]{32}\Z")
MAX_STATE = 16 * 1024 * 1024
MAX_JOBS = 64


def identifier():
    return secrets.token_hex(16)


def text_field(value, maximum, label):
    require(type(value) is str and len(value) <= maximum, f"Invalid {label}")
    return value


def selection_points(region, size):
    if region is None:
        return None
    require(type(region) is list and len(region) == 4 and
            all(integer(v, 0, size - 1) for v in region), "Invalid selection")
    x0, y0, x1, y1 = region
    require(x0 <= x1 and y0 <= y1, "Selection bounds are reversed")
    return [[x, y] for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)]


def scoped_workspace(state, region):
    workspace = copy.deepcopy(state["workspace"])
    workspace["selection"] = selection_points(region, workspace["width"])
    validate_workspace(workspace)
    return workspace


def mock_artist(state, seed_grid, refine, cancel, strategy="freehand"):
    """Deterministic simulation, not an aesthetic model."""
    if cancel.wait(0.45):
        raise ArtistFailure("Cancelled")
    size = state["width"]
    if refine:
        grid = copy.deepcopy(state["grid"])
    elif strategy in SEEDED_STRATEGIES:
        require(seed_grid is not None, "Missing mock seed")
        grid = copy.deepcopy(seed_grid)
        if strategy == "hybrid":
            # Move the seed one cell as a simple deterministic reshaping simulation.
            grid = [[0] + row[:-1] for row in grid]
    else:
        require(seed_grid is None, "Freehand mock must not receive baseline")
        # An independent synthetic shape, intentionally not an inferred likeness.
        grid = []
        radius = size * 0.7
        for y in range(size):
            row = []
            for x in range(size):
                distance = (2*x-size+1)**2 + (2*y-size+1)**2
                if distance >= radius**2:
                    row.append(0)
                elif distance >= (radius-4)**2:
                    row.append(1)
                else:
                    row.append(2 if x < size//2 else 3)
            grid.append(row)
    selected = None if state["selection"] is None else {tuple(p) for p in state["selection"]}
    locked = {tuple(p) for p in state["locked"]}
    for y in range(size):
        for x in range(size):
            point = (x, y)
            if point in locked or (selected is not None and point not in selected):
                grid[y][x] = state["grid"][y][x]
                continue
            if refine and (x + y) % 7 == 0 and grid[y][x]:
                grid[y][x] = grid[y][x] % (len(state["palette"]) - 1) + 1
            elif strategy in SEEDED_STRATEGIES and grid[y][x] and (x + y) % 9 == 0:
                grid[y][x] = grid[y][x] % (len(state["palette"]) - 1) + 1
    if grid == state["grid"]:
        for y in range(size):
            for x in range(size):
                if (x, y) not in locked and (selected is None or (x, y) in selected):
                    grid[y][x] = (grid[y][x] + 1) % len(state["palette"])
                    return mock_response(grid, state, strategy), {"elapsed_seconds": 0.45, "usage": None}
    return mock_response(grid, state, strategy), {"elapsed_seconds": 0.45, "usage": None}


def mock_response(grid, state, strategy):
    response = response_for_grid(grid, state)
    response["artistic_notes"] = {
        "freehand": "Mock-only independent geometric shape. No baseline seed.",
        "guided": "Mock-only palette changes over the supplied baseline grid.",
        "hybrid": "Mock-only one-cell reshaping and palette changes over the supplied baseline.",
        "refine": "Mock-only palette changes inside the permitted accepted-grid region.",
    }[strategy]
    return response


def response_for_grid(grid, state):
    return {"version": 1, "base_revision": state["revision"],
            "rows": ["".join(SYMBOLS[index] for index in row) for row in grid],
            "artistic_notes": "Deterministic mock palette changes for testing the workflow."}


class LabStore:
    def __init__(self, root, enable_live=False, verified_choices=None, live_runner=run_live,
                 timeout=180, mock_runner=mock_artist, batch_cap=64):
        self.root = Path(root).resolve()
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.root.chmod(0o700)
        self.instance_lock = (self.root / ".instance.lock").open("a")
        try:
            fcntl.flock(self.instance_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            self.instance_lock.close()
            raise ValidationError("Lab storage is already in use")
        self.lock = threading.RLock()
        self.setup = SetupCache(self.root)
        self.active = None
        self.timeout = timeout
        self.live_runner = live_runner
        self.mock_runner = mock_runner
        self.capabilities = catalog()
        self.choices = [choice for choice in self.capabilities["choices"]
                        if verified_choices is None or (choice["model"], choice["effort"]) in verified_choices]
        self.live_enabled = bool(enable_live and verified_choices and self.capabilities["authenticated"]
                                 and self.choices)
        self.threads = set()
        with self.lock:
            for directory in self.root.iterdir():
                if not ID.fullmatch(directory.name) or directory.is_symlink() or not directory.is_dir():
                    continue
                state = self.load(directory.name)
                changed = False
                for job in state["jobs"]:
                    if job["status"] in ("queued", "running"):
                        job.update(status="failed", error="Interrupted by server restart", finished=time.time())
                        changed = True
                if changed:
                    self.save(state)

        from .lab_batch import BatchLab
        self.batches = BatchLab(self, batch_cap)
        from .lab_manage import LabManager
        self.manager = LabManager(self)

    def close(self):
        with self.lock:
            if self.active:
                self.active[2].set()
            threads = list(self.threads)
        for thread in threads:
            thread.join(timeout=self.timeout + 5)
        self.setup.close()
        self.instance_lock.close()

    def directory(self, experiment):
        require(type(experiment) is str and ID.fullmatch(experiment), "Unknown experiment")
        path = self.root / experiment
        require(path.is_dir() and not path.is_symlink(), "Unknown experiment")
        return path

    def safe_file(self, experiment, name):
        path = self.directory(experiment) / name
        require(path.parent == self.directory(experiment) and not path.is_symlink(), "Invalid artifact path")
        return path

    def load(self, experiment):
        state = read_json(self.safe_file(experiment, "state.json"), MAX_STATE)
        require(state["id"] == experiment, "Invalid experiment record")
        validate_workspace(state["workspace"])
        return state

    def save(self, state):
        data = canonical(state).encode()
        require(len(data) <= MAX_STATE, "Experiment storage limit reached")
        atomic_write(self.safe_file(state["id"], "state.json"), data)

    def create(self, data):
        name = text_field(data.get("name", ""), 80, "experiment name").strip() or "Untitled experiment"
        size = data.get("size")
        palette = data.get("palette")
        workspace = setup_workspace(size, palette)
        locks = data.get("palette_locks", [False] * (len(palette) - 1))
        require(type(locks) is list and len(locks) == len(palette) - 1 and
                all(type(locked) is bool for locked in locks), "Invalid palette locks")
        framing = data.get("framing")
        require(framing in ("match", "freedom"), "Invalid framing guidance")
        instructions = text_field(data.get("instructions", DEFAULT_DIRECTION), 2000, "instructions")
        source_id = data.get("source_id")
        if source_id is None:
            raw = decode_upload(data.get("image"))
        else:
            require(data.get("image") is None, "Choose one reference")
        experiment = identifier()
        directory = self.root / (".create-" + experiment)
        directory.mkdir(mode=0o700)
        try:
            if source_id is None:
                source = normalize_files(directory, raw)
                grid = baseline(directory / "source.png", palette, size)
            else:
                source, grid = self.setup.copy_into(source_id, directory, size, palette)
            candidate(workspace, make_patch(workspace, grid))
            state = {"id": experiment, "name": name, "created": time.time(),
                     "source": source, "framing": framing, "instructions": instructions, "palette_locks": locks,
                     "workspace": workspace, "baseline": grid, "jobs": [],
                     "accepted_id": None, "rating": None, "comments": ""}
            profile=data.get("profile")
            if profile is not None:
                require(type(profile) is dict and profile.get("id") in
                        ("character","faithful","sprite","retro","scene","custom") and profile.get("version")==1
                        and profile.get("strategy") in DRAFT_STRATEGIES, "Invalid artwork profile")
                state["profile"]={k:profile[k] for k in ("id","version","strategy")}
                state["profile"]["palette_source"]=text_field(profile.get("palette_source","Fixed palette"),64,"palette source")
            atomic_write(directory / "state.json", canonical(state).encode())
            with self.lock:
                directory.rename(self.root / experiment)
                return self.view(state)
        except Exception:
            if directory.exists():
                shutil.rmtree(directory)
            raise

    def duplicate_setup(self, experiment):
        with self.lock:
            state = self.load(experiment)
            for name in ("original.bin", "source.png"):
                self.safe_file(experiment, name)
            workspace = state["workspace"]
            result = self.setup.add(len(workspace["palette"]) - 1, existing=self.directory(experiment),
                                    source=state["source"])
            return result | {"name": state["name"][:73] + " (copy)", "size": workspace["width"],
                             "palette": workspace["palette"],
                             "palette_locks": state.get("palette_locks", [False] * (len(workspace["palette"]) - 1)),
                             "framing": state["framing"], "instructions": state["instructions"], "profile":state.get("profile")}

    def list(self):
        with self.lock:
            result = []
            for directory in self.root.iterdir():
                if ID.fullmatch(directory.name) and directory.is_dir() and not directory.is_symlink():
                    state = self.load(directory.name)
                    result.append({"id": state["id"], "name": state["name"], "created": state["created"],
                                   "size": state["workspace"]["width"], "revision": state["workspace"]["revision"]})
            return sorted(result, key=lambda item: item["created"], reverse=True)

    def view(self, state):
        workspace = state["workspace"]
        jobs = []
        for job in state["jobs"]:
            public = {key: value for key, value in job.items()
                      if key not in ("proposal", "review", "request_id", "input_prompt")}
            public["stale"] = job["base_revision"] != workspace["revision"] and job.get("decision") is None
            jobs.append(public)
        return {key: state[key] for key in ("id", "name", "created", "source", "framing",
                                           "instructions", "accepted_id", "rating", "comments")} | {
            "size": workspace["width"], "palette": workspace["palette"], "revision": workspace["revision"],
            "palette_locks": state.get("palette_locks", [False] * (len(workspace["palette"]) - 1)),
            "baseline_metrics": grid_metrics(state["baseline"]), "accepted_metrics": grid_metrics(workspace["grid"]),
            "jobs": jobs, "parent": state.get("parent"), "profile":state.get("profile")}

    def get(self, experiment):
        with self.lock:
            return self.view(self.load(experiment))

    def find_job(self, state, job_id):
        require(type(job_id) is str and ID.fullmatch(job_id), "Unknown job")
        job = next((item for item in state["jobs"] if item["id"] == job_id), None)
        require(job is not None, "Unknown job")
        return job

    def start(self, experiment, data):
        request_id = data.get("request_id")
        require(type(request_id) is str and ID.fullmatch(request_id), "Invalid request ID")
        with self.lock:
            state = self.load(experiment)
            if any(job["request_id"] == request_id for job in state["jobs"]) or request_id in state.get("pruned_requests",[]):
                return self.view(state)
            require(self.active is None, "Another artist job is still active")
            require(len(state["jobs"]) < MAX_JOBS, "This experiment has reached its job limit")
            mode, model, effort = data.get("mode"), data.get("model"), data.get("effort")
            require(mode in ("mock", "live"), "Invalid artist mode")
            require(effort in ALLOWLIST.get(model, ()), "Unsupported model or effort")
            if mode == "live":
                require(self.live_enabled and {"model": model, "effort": effort} in self.choices,
                        "Live artist unavailable")
                require(data.get("consent") is True, "Explicit live-job consent required")
            refine = data.get("refine")
            require(type(refine) is bool, "Invalid job kind")
            strategy = data.get("strategy", "refine" if refine else "freehand")
            require(strategy == "refine" if refine else strategy in DRAFT_STRATEGIES,
                    "Invalid draft strategy or refinement input")
            revision = state["workspace"]["revision"]
            require(integer(data.get("base_revision"), 0, 2**63 - 1) and
                    data["base_revision"] == revision, "Stale experiment revision")
            require(not refine or (state["accepted_id"] is not None and
                    data.get("accepted_id") == state["accepted_id"]), "Select the current accepted version before refinement")
            region = data.get("region")
            require(region is None or refine, "Selection is available for refinement")
            snapshot = scoped_workspace(state, region)
            direction = text_field(data.get("direction", ""), 2000, "art direction")
            seed_grid = snapshot["grid"] if refine else state["baseline"] if strategy in SEEDED_STRATEGIES else None
            seed_preview = None
            seed = None
            images = ["framed_reference"]
            grid_input = None
            if seed_grid is not None:
                validate_workspace({**snapshot, "grid": seed_grid})
                seed_preview = png(snapshot, seed_grid, 8)
                kind = "accepted" if refine else "baseline"
                images.append(kind + "_preview")
                grid_input = kind + "_grid"
                seed = {"kind": kind, "grid_sha256": digest(canonical(seed_grid).encode()),
                        "preview_sha256": digest(seed_preview), "scale": 8}
                if refine:
                    seed["revision"] = revision
            inputs = {"reference_sha256": digest(self.safe_file(experiment, "source.png").read_bytes()),
                      "image_attachments": images, "grid_input": grid_input, "seed": seed}
            prompt = build_prompt(snapshot, direction, state["framing"], strategy, state["instructions"],
                                  seed_grid if strategy in SEEDED_STRATEGIES else None)
            job = {"id": identifier(), "request_id": request_id, "mode": mode, "model": model,
                   "effort": effort, "refine": refine, "region": region, "direction": direction,
                   "strategy": strategy, "inputs": inputs, "input_prompt": prompt,
                   "base_revision": revision, "status": "queued", "decision": None,
                   "created": time.time(), "error": None, "consent": mode == "live"}
            state["jobs"].append(job)
            self.save(state)
            cancel = threading.Event()
            self.active = (experiment, job["id"], cancel)
            thread = threading.Thread(target=self.run_job, args=(experiment, copy.deepcopy(job),
                                       snapshot, seed_grid, seed_preview, state["framing"], state["instructions"], cancel),
                                      daemon=True)
            self.threads.add(thread)
            try:
                thread.start()
            except RuntimeError:
                self.active = None
                self.threads.discard(thread)
                job.update(status="failed", error="Unable to start artist job", finished=time.time())
                self.save(state)
            return self.view(state)

    def run_job(self, experiment, job, snapshot, seed_grid, seed_preview, framing, instructions, cancel):
        started = time.monotonic()
        metadata = None
        try:
            with self.lock:
                state = self.load(experiment)
                current = self.find_job(state, job["id"])
                if cancel.is_set() or current["status"] != "queued":
                    return
                current.update(status="running", started=time.time())
                self.save(state)
            strategy = job["strategy"]
            reference = self.safe_file(experiment, "source.png")
            require(digest(reference.read_bytes()) == job["inputs"]["reference_sha256"],
                    "Framed reference differs from job input")
            if job["mode"] == "mock":
                response, metadata = self.mock_runner(snapshot, seed_grid, job["refine"], cancel, strategy=strategy)
            else:
                response, metadata = self.live_runner(reference, snapshot,
                    job["direction"], framing, job["model"], job["effort"],
                    seed_preview if job["refine"] else None, cancel, timeout=self.timeout,
                    instructions=instructions, strategy=strategy,
                    seed_grid=seed_grid if strategy in SEEDED_STRATEGIES else None,
                    seed_preview=seed_preview if strategy in SEEDED_STRATEGIES else None)
            grid = model_grid(response, snapshot)
            proposal = make_patch(snapshot, grid)
            validated = candidate(snapshot, proposal)
            require(proposal["cells"], "Artist returned unchanged artwork")
            preview = png(snapshot, validated, 8)
            native = png(snapshot, validated)
            review = receipt(snapshot, proposal, preview)
            with self.lock:
                state = self.load(experiment)
                current = self.find_job(state, job["id"])
                if cancel.is_set() or current["status"] != "running":
                    return
                require(state["workspace"]["revision"] == snapshot["revision"], "Stale artist proposal")
                atomic_write(self.safe_file(experiment, job["id"] + "-preview.png"), preview)
                atomic_write(self.safe_file(experiment, job["id"] + "-native.png"), native)
                current.update(status="completed", proposal=proposal, review=review,
                               review_digest=digest(canonical(review).encode()),
                               notes=response["artistic_notes"], metrics=grid_metrics(validated),
                               changed_cells=len(proposal["cells"]), metadata=metadata,
                               elapsed_seconds=round(time.monotonic()-started,3),finished=time.time())
                self.save(state)
        except Exception as exc:
            with self.lock:
                state = self.load(experiment)
                current = self.find_job(state, job["id"])
                if current["status"] in ("queued", "running"):
                    message = str(exc) if isinstance(exc, (ValidationError, ArtistFailure)) else "Artist job failed"
                    current.update(status="cancelled" if cancel.is_set() else "failed",
                                   error=message, finished=time.time(),
                                   failure_kind="invalid" if isinstance(exc,ValidationError) else getattr(exc,"kind","provider"),
                                   elapsed_seconds=round(time.monotonic()-started,3),
                                   metadata=metadata or getattr(exc, "metadata", None) or {"elapsed_seconds": round(time.monotonic() - started, 2), "usage": None})
                    self.save(state)
        finally:
            with self.lock:
                if self.active and self.active[:2] == (experiment, job["id"]):
                    self.active = None
                self.threads.discard(threading.current_thread())

    def cancel(self, experiment, job_id):
        with self.lock:
            state = self.load(experiment)
            job = self.find_job(state, job_id)
            require(job["status"] in ("queued", "running"), "Job is not active")
            require(self.active and self.active[:2] == (experiment, job_id), "Job is not active")
            self.active[2].set()
            job.update(status="cancelled", error="Cancelled by owner", finished=time.time(),
                       metadata={"elapsed_seconds": round(time.time() - job.get("started", job["created"]), 2),
                                 "usage": None})
            self.save(state)
            return self.view(state)

    def decide(self, experiment, job_id, accept, data):
        with self.lock:
            state = self.load(experiment)
            job = self.find_job(state, job_id)
            require(job["status"] == "completed" and job["decision"] is None, "Candidate is not pending")
            if accept:
                require(self.active is None, "Wait for the current job before accepting")
                workspace = scoped_workspace(state, job["region"])
                proposal = job["proposal"]
                grid = candidate(workspace, proposal)
                preview = png(workspace, grid, 8)
                native = png(workspace, grid)
                review = receipt(workspace, proposal, preview)
                require(data.get("digest") == digest(canonical(review).encode()) == job["review_digest"],
                        "Approval digest differs or candidate is stale")
                require(review == job["review"] and
                        self.safe_file(experiment, job_id + "-preview.png").read_bytes() == preview and
                        self.safe_file(experiment, job_id + "-native.png").read_bytes() == native,
                        "Reviewed artwork differs")
                require(apply(workspace, proposal), "Unchanged candidate")
                workspace["selection"] = state["workspace"]["selection"]
                validate_workspace(workspace)
                state["workspace"] = workspace
                state["accepted_id"] = job_id
                job.update(decision="accepted", accepted_revision=workspace["revision"],
                           acceptance={"review_sha256": job["review_digest"], "native_sha256": digest(native)})
            else:
                job["decision"] = "rejected"
            job["decided"] = time.time()
            self.save(state)
            return self.view(state)

    def fork_candidate(self, experiment, job_id, data):
        """Branch from the exact historical reviewed proposal and base revision."""
        with self.lock:
            state = self.load(experiment)
            job = self.find_job(state, job_id)
            require(job["status"] == "completed" and data.get("digest") == job.get("review_digest"),
                    "Reviewed candidate or digest unavailable")
            original = state["workspace"]
            workspace = new_workspace(original["width"], original["height"], original["palette"],
                                      locked=original["locked"])
            history = []
            for accepted in sorted((j for j in state["jobs"] if j.get("decision")=="accepted"
                                    and j.get("accepted_revision",0)<=job["base_revision"]),
                                   key=lambda j:j["accepted_revision"]):
                scoped = scoped_workspace({"workspace":workspace},accepted.get("region"))
                require(apply(scoped,accepted["proposal"]), "Historical revision differs")
                scoped["selection"] = workspace["selection"]
                workspace = scoped
                history.append(copy.deepcopy(accepted))
            scoped = scoped_workspace({"workspace":workspace},job.get("region"))
            grid = candidate(scoped,job["proposal"])
            preview,native = png(scoped,grid,8),png(scoped,grid)
            review=receipt(scoped,job["proposal"],preview)
            require(review==job["review"] and digest(canonical(review).encode())==job["review_digest"]
                    and native==self.safe_file(experiment,job_id+"-native.png").read_bytes()
                    and preview==self.safe_file(experiment,job_id+"-preview.png").read_bytes(),
                    "Historical reviewed artwork differs")
            require(apply(scoped,job["proposal"]), "Unchanged candidate")
            scoped["selection"]=workspace["selection"]
            branch=copy.deepcopy(job)
            branch.update(decision="accepted",accepted_revision=scoped["revision"],decided=time.time(),
                          acceptance={"review_sha256":job["review_digest"],"native_sha256":digest(native)})
            history.append(branch)
            fork_id=identifier()
            directory=self.root/(".create-"+fork_id)
            directory.mkdir(mode=0o700)
            try:
                new_state=copy.deepcopy(state)
                new_state.update(id=fork_id,name=state["name"][:65]+" (branch)",created=time.time(),
                                 workspace=scoped,jobs=history,accepted_id=job_id,rating=None,comments="",
                                 parent={"experiment_id":experiment,"attempt_id":job_id,
                                         "review_digest":job["review_digest"],
                                         "reference_sha256":digest(self.safe_file(experiment,"source.png").read_bytes()),
                                         "grid_sha256":digest(canonical(grid).encode())})
                for name in ["source.png","original.bin"]+[j["id"]+suffix for j in history
                          for suffix in ("-native.png","-preview.png")]:
                    shutil.copyfile(self.safe_file(experiment,name),directory/name)
                atomic_write(directory/"state.json",canonical(new_state).encode())
                directory.rename(self.root/fork_id)
                return self.view(new_state)
            except Exception:
                shutil.rmtree(directory)
                raise

    def rate(self, experiment, data):
        with self.lock:
            state = self.load(experiment)
            rating = data.get("rating")
            require(rating is None or integer(rating, 1, 5), "Invalid rating")
            comments = text_field(data.get("comments", ""), 2000, "comments")
            job_id = data.get("job_id")
            if job_id is not None:
                job = self.find_job(state, job_id)
                job.update(rating=rating, comments=comments)
            else:
                state.update(rating=rating, comments=comments)
            self.save(state)
            return self.view(state)

    def image(self, experiment, kind, scale, job_id=None):
        with self.lock:
            state = self.load(experiment)
            require(scale in (1, 8), "Invalid image scale")
            if kind == "source":
                return self.safe_file(experiment, "source.png").read_bytes()
            if kind in ("baseline", "accepted"):
                workspace = state["workspace"]
                grid = state["baseline"] if kind == "baseline" else workspace["grid"]
                return png(workspace, grid, scale)
            require(kind == "candidate", "Unknown image")
            job = self.find_job(state, job_id)
            require(job["status"] == "completed", "Candidate unavailable")
            suffix = "-native.png" if scale == 1 else "-preview.png"
            return self.safe_file(experiment, job_id + suffix).read_bytes()

    def export(self, experiment, include_source=False):
        from .lab_review import ReviewBundle, row_for, decode_grid
        from .lab_batch_results import summary
        with self.lock:
            state = self.load(experiment)
            workspace = state["workspace"]
            bundle = ReviewBundle("manual", dict(state)|{"reference_sha256":digest(self.safe_file(experiment,"source.png").read_bytes()),
                "baseline_grid_sha256":digest(canonical(state["baseline"]).encode())})
            bundle.add("experiment.json", canonical(state))
            if include_source:
                bundle.add("source.png",self.image(experiment,"source",1))
            for kind,grid in (("baseline",state["baseline"]),("accepted",workspace["grid"])):
                image=bundle.artwork(kind,workspace,grid)
                bundle.controls.append({"size":workspace["width"],"labels":[kind.title()],"image":image})
            condition={"id":0,"name":"Experiment palette","size":workspace["width"],"palette":workspace["palette"]}
            for index,job in enumerate(state["jobs"]):
                prefix="candidates/"+job["id"]
                run=dict(job,order=index+1,prompt=index)
                bundle.rows.append(row_for(job,run,condition,job.get("mode"),prefix,index,manual=True))
                image=None
                if job["status"]=="completed":
                    native=self.image(experiment,"candidate",1,job["id"])
                    preview=self.image(experiment,"candidate",8,job["id"])
                    grid=decode_grid(workspace,native)
                    if job.get("review") is not None:
                        require(digest(canonical(job["review"]).encode())==job["review_digest"] and
                                digest(preview)==job["review"]["preview_sha256"] and
                                digest(canonical(job["proposal"]).encode())==job["review"]["proposal_sha256"],
                                "Historical review digest differs")
                    image=bundle.artwork(prefix,workspace,grid,native,preview)
                bundle.entries.append({"order":index+1,"attempt_id":job["id"],"size":workspace["width"],
                    "labels":[f"#{index+1} {job.get('strategy','legacy')}",job["status"],job.get("decision") or "Unreviewed"],
                    "image":image,"sort":[index]})
            rows=bundle.rows
            from .lab_artist import USAGE_KEYS
            grouped={}
            for row in rows:
                grouped.setdefault((row["mode"],row["strategy"],row["model"],row["effort"]),[]).append(row)
            groups=[]
            for (mode,strategy,model,effort),items in grouped.items():
                groups.append({"mode":mode,"strategy":strategy,"model":model,"effort":effort,
                               "samples":len(items),"success":sum(r["status"]=="completed" for r in items),
                               "failed":sum(r["status"]=="failed" for r in items),
                               "invalid":sum(r["failure_kind"]=="invalid" for r in items),
                               "elapsed":summary([r["elapsed_seconds"] for r in items]),
                               "usage":{k:summary([r[k] for r in items]) for k in USAGE_KEYS},
                               "ratings":{"manual":summary([r["manual_rating"] for r in items])}})
            return bundle.finish(include_source,groups)
