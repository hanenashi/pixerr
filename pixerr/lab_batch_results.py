"""Batch review, reproducible private exports and isolated accepted forks."""
import base64
import csv
import html
import io
import secrets
import shutil
import statistics
import time
import zipfile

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
        usage = [a.get("metadata", {}).get("usage") or {} for a in attempts]
        usage_keys = sorted(set().union(*(u.keys() for u in usage)))
        result.append(dict(zip(keys, key)) | {
            "samples": len(attempts), "success": len(successful),
            "invalid": sum(a.get("failure_kind") == "invalid" for a in attempts),
            "failed": sum(a["status"] == "failed" for a in attempts),
            "statuses": {s: sum(a["status"] == s for a in attempts) for s in sorted({a["status"] for a in attempts})},
            "elapsed": summary([a.get("elapsed_seconds", a.get("metadata", {}).get("elapsed_seconds")) for a in attempts]),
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
        with self.store.lock:
            record = self.load(batch_id)
            plan = record["plan"]
            manifest = {k:v for k,v in record.items() if k != "approval"}
            manifest["limitations"] = "Live models may vary. Missing usage is unknown. Mock output is simulated."
            manifest["source_included"] = include_source
            buffer, table = io.BytesIO(), io.StringIO()
            fields = ["order","attempt_id","size","palette","strategy","model","effort","prompt","repeat",
                      "status","failure_kind","elapsed_seconds","usage",*RATINGS,"favourite","comments"]
            writer = csv.DictWriter(table, fieldnames=fields)
            writer.writeheader()
            sheet = []
            with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
                archive.writestr("manifest.json", canonical(manifest))
                archive.writestr("groups.json", canonical(groups(record)))
                if include_source:
                    archive.writestr("source.png", self.image(batch_id,"source",1,"0"))
                for condition in plan["conditions"]:
                    for scale in (1,8):
                        archive.writestr(f"baselines/{condition['id']}-{scale}x.png",
                                         self.image(batch_id,"baseline",scale,str(condition["id"])))
                for run, a in zip(plan["runs"],record["attempts"]):
                    c = plan["conditions"][run["condition"]]
                    row = {k:run[k] for k in ("order","strategy","model","effort","prompt","repeat")}
                    row.update(attempt_id=a["id"],size=c["size"],palette=c["name"],status=a["status"],
                               failure_kind=a.get("failure_kind"),elapsed_seconds=a.get("elapsed_seconds", a.get("metadata", {}).get("elapsed_seconds")),
                               usage=canonical(a.get("metadata",{}).get("usage")),
                               favourite=a.get("favourite"),comments=a.get("comments"))
                    writer.writerow(row | a.get("ratings",{}))
                    sheet_png = None
                    if a["status"] == "succeeded":
                        workspace, native, preview = self.reviewed(record,a["id"])
                        sheet_png = png(workspace, a["grid"], 4)
                        prefix = "candidates/"+a["id"]
                        archive.writestr(prefix+"-1x.png",native)
                        archive.writestr(prefix+"-8x.png",preview)
                        archive.writestr(prefix+"-grid.json",canonical(a["grid"]))
                    sheet.append((run,c,a,sheet_png))
                archive.writestr("report.csv",table.getvalue())
                archive.writestr("contact-sheet.svg",contact_sheet(sheet))
            return buffer.getvalue()


def contact_sheet(rows):
    width, height = 4*280, ((len(rows)+3)//4)*308
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{width}" height="{height}">',
           f'<rect width="{width}" height="{height}" fill="#20252b"/>']
    for i,(run,c,a,native) in enumerate(rows):
        x,y = (i%4)*280,(i//4)*308
        size = c["size"]*4
        if native:
            data = base64.b64encode(native).decode()
            svg.append(f'<image x="{x+12}" y="{y+8}" width="{size}" height="{size}" image-rendering="pixelated" xlink:href="data:image/png;base64,{data}"/>')
        label = html.escape(f'#{run["order"]} {run["strategy"]} · {c["size"]}px · {a["status"]}')
        palette = html.escape(c["name"])
        svg.extend([f'<text x="{x+12}" y="{y+278}" fill="white" font-size="14">{label}</text>',
                    f'<text x="{x+12}" y="{y+296}" fill="white" font-size="12">{palette}</text>'])
    return "".join(svg)+"</svg>"
