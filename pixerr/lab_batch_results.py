"""Batch review, reproducible private exports and isolated accepted forks."""
import secrets
import shutil
import statistics
import time

from .__main__ import atomic_write
from .engine import apply, canonical, candidate, integer, require
from .lab_core import digest, receipt
from .render import png

RATINGS = ("recognizability", "shapes", "palette", "appeal")


def summary(values):
    known = [value for value in values if type(value) in (int, float)]
    return {"known": len(known), "unknown": len(values)-len(known),
            "median": statistics.median(known) if known else None,
            "min": min(known) if known else None, "max": max(known) if known else None}


def groups(record):
    grouped = {}
    for run, attempt in zip(record["plan"]["runs"], record["attempts"]):
        keys = ("condition", "strategy", "model", "effort", "prompt")
        key = tuple(run[k] for k in keys)
        grouped.setdefault(key, []).append(attempt)
    result = []
    for key, attempts in grouped.items():
        successful = [a for a in attempts if a["status"] == "succeeded"]
        usage = [(a.get("metadata") or {}).get("usage") or {} for a in attempts]
        usage_keys = sorted(set().union(*(u.keys() for u in usage)))
        result.append(dict(zip(keys, key)) | {
            "samples": len(attempts), "success": len(successful),
            "invalid": sum(a.get("failure_kind") == "invalid" for a in attempts),
            "failed": sum(a["status"] == "failed" for a in attempts),
            "statuses": {s: sum(a["status"] == s for a in attempts) for s in sorted({a["status"] for a in attempts})},
            "elapsed": summary([a.get("elapsed_seconds", (a.get("metadata") or {}).get("elapsed_seconds")) for a in attempts]),
            "usage": {k: summary([u.get(k) for u in usage]) for k in usage_keys},
            "usage_unknown": sum(not u for u in usage),
            "ratings": {k: summary([a.get("ratings", {}).get(k) for a in successful]) for k in RATINGS}})
    return result


class BatchResults:
    def find(self, record, attempt_id):
        require(self.valid_id(attempt_id), "Unknown attempt")
        for run, attempt in zip(record["plan"]["runs"], record["attempts"]):
            if run["id"] == attempt_id:
                return run, attempt, record["plan"]["conditions"][run["condition"]]
        require(False, "Unknown attempt")

    def reviewed(self, record, attempt_id):
        run, attempt, condition = self.find(record, attempt_id)
        require(attempt["status"] == "succeeded", "Candidate unavailable")
        workspace = self.condition_workspace(condition)
        grid = candidate(workspace, attempt["proposal"])
        native, preview = png(workspace, grid), png(workspace, grid, 8)
        review = receipt(workspace, attempt["proposal"], preview)
        require(grid == attempt["grid"] and review == attempt["review"] and
                digest(canonical(review).encode()) == attempt["review_digest"] and
                digest(native) == attempt["native_sha256"] and
                native == self.file(record["id"], attempt_id+"-1.png").read_bytes() and
                preview == self.file(record["id"], attempt_id+"-8.png").read_bytes(),
                "Reviewed candidate differs")
        return workspace, native, preview

    def image(self, batch_id, kind, scale, identifier):
        require(scale in (1, 8), "Invalid image scale")
        with self.store.lock:
            record = self.load(batch_id)
            if kind == "source":
                source = self.file(batch_id, "source.png").read_bytes()
                require(digest(source) == record["plan"]["reference_sha256"], "Reference differs")
                return source
            if kind == "baseline":
                index = int(identifier)
                require(0 <= index < len(record["plan"]["conditions"]), "Unknown condition")
                self.verify_condition(batch_id, record["plan"]["conditions"][index])
                return self.file(batch_id, f"baseline-{index}-{scale}.png").read_bytes()
            require(kind == "candidate", "Unknown image")
            _, native, preview = self.reviewed(record, identifier)
            return native if scale == 1 else preview

    def rate(self, batch_id, attempt_id, data, session):
        with self.store.lock:
            record = self.load(batch_id)
            _, attempt, _ = self.find(record, attempt_id)
            require(attempt["status"] == "succeeded", "Candidate unavailable")
            ratings = data.get("ratings")
            require(type(ratings) is dict and set(ratings) == set(RATINGS) and
                    all(v is None or integer(v, 1, 5) for v in ratings.values()), "Invalid ratings")
            comments, favourite = data.get("comments"), data.get("favourite")
            require(type(comments) is str and len(comments) <= 2000 and type(favourite) is bool, "Invalid evaluation")
            attempt.update(ratings=ratings, comments=comments, favourite=favourite)
            self.save(record)
            return self.view(record, session)

    def fork(self, batch_id, attempt_id, data):
        with self.store.lock:
            record = self.load(batch_id)
            run, attempt, condition = self.find(record, attempt_id)
            workspace, native, preview = self.reviewed(record, attempt_id)
            require(data.get("digest") == attempt["review_digest"], "Approval digest differs")
            plan = record["plan"]
            source = self.image(batch_id, "source", 1, "0")
            original = self.file(batch_id, "original.bin").read_bytes()
            require(digest(original) == plan["original_sha256"], "Original differs")
            require(apply(workspace, attempt["proposal"]), "Unchanged candidate")
            request_id = data.get("request_id", attempt_id)
            require(self.valid_id(request_id), "Invalid fork request")
            forks = attempt.setdefault("forks", {})
            require(request_id in forks or len(forks) < 64, "Candidate fork limit reached")
            fork_id = forks.get(request_id) or secrets.token_hex(16)
            target = self.store.root / fork_id
            if target.exists():
                return self.store.get(fork_id)
            forks[request_id] = fork_id
            self.save(record)
            directory = self.store.root / (".create-" + secrets.token_hex(16))
            directory.mkdir(mode=0o700)
            try:
                job = {k: attempt[k] for k in ("proposal", "review", "review_digest", "notes", "metrics",
                                               "changed_cells", "metadata", "started", "finished")}
                job.update(id=attempt_id, request_id=secrets.token_hex(16), mode=plan["mode"],
                           model=run["model"], effort=run["effort"], strategy=run["strategy"], refine=False,
                           region=None, direction=plan["prompts"][run["prompt"]], base_revision=0,
                           status="completed", decision="accepted", created=attempt["started"],
                           input_prompt=run["input_prompt"], accepted_revision=1, decided=time.time(),
                           acceptance={"review_sha256":attempt["review_digest"],"native_sha256":digest(native)},
                           inputs={"reference_sha256":plan["reference_sha256"],"seed":run["seed"],
                                   "image_attachments":["reference"] + (["baseline_preview"] if run["seed"] else []),
                                   "grid_input":"baseline_grid" if run["seed"] else None})
                state = {"id":fork_id,"name":plan["name"][:55]+" · candidate "+str(run["order"]),
                         "created":time.time(),"source":plan["source"],"framing":plan["framing"],
                         "instructions":plan["instructions"],"palette_locks":condition["locks"],
                         "workspace":workspace,"baseline":condition["baseline"],"jobs":[job],
                         "accepted_id":attempt_id,"rating":None,"comments":"",
                         "parent":{"batch_id":batch_id,"attempt_id":attempt_id,"plan_digest":record["plan_digest"],
                                   "review_digest":attempt["review_digest"],"reference_sha256":plan["reference_sha256"],
                                   "grid_sha256":digest(canonical(attempt["grid"]).encode())}}
                for name, content in (("source.png",source),("original.bin",original),
                                      (attempt_id+"-native.png",native),(attempt_id+"-preview.png",preview),
                                      ("state.json",canonical(state).encode())):
                    atomic_write(directory/name, content)
                directory.rename(target)
                return self.store.view(state)
            except Exception:
                shutil.rmtree(directory)
                raise

    def export(self, batch_id, include_source):
        from .lab_review import ReviewBundle, row_for
        with self.store.lock:
            record = self.load(batch_id)
            plan = record["plan"]
            manifest = {k:v for k,v in record.items() if k != "approval"}
            bundle = ReviewBundle("batch", manifest)
            if include_source:
                bundle.add("source.png", self.image(batch_id,"source",1,"0"))
            for condition in plan["conditions"]:
                workspace, preview = self.verify_condition(batch_id,condition)
                image = bundle.artwork(f"baselines/{condition['id']}",workspace,condition["baseline"],
                                       self.image(batch_id,"baseline",1,str(condition["id"])),preview)
                bundle.controls.append({"condition_id":condition["id"],"size":condition["size"],
                    "labels":[f"Baseline C{condition['id']}",condition["name"]],"image":image})
            for index,(run,a) in enumerate(zip(plan["runs"],record["attempts"])):
                c=plan["conditions"][run["condition"]]
                prefix="candidates/"+a["id"]
                row=row_for(a,run,c|{"palette_id":next(i for i,p in enumerate(plan["palettes"]) if p["name"]==c["name"])},plan["mode"],prefix,index)
                bundle.rows.append(row)
                image=None
                if a["status"]=="succeeded":
                    workspace,native,preview=self.reviewed(record,a["id"])
                    image=bundle.artwork(prefix,workspace,a["grid"],native,preview)
                bundle.entries.append({"order":run["order"],"attempt_id":a["id"],"condition_id":c["id"],
                    "size":c["size"],"labels":[f"#{run['order']} {run['strategy']} r{run['repeat']}",
                    f"C{c['id']} {c['name']}",a["status"]],"image":image,
                    "sort":[c["id"],run["strategy"],run["model"],run["effort"],run["prompt"],run["repeat"]]})
            return bundle.finish(include_source,groups(record))
