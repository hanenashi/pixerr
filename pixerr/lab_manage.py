"""Authenticated, explicit destructive operations on private Lab records."""
import shutil
import time

from .engine import require


class LabManager:
    def __init__(self, store):
        self.store = store
        # Finish only removals previously committed by an explicit user action.
        for root in (store.root, store.batches.root):
            for path in root.glob(".delete-*"):
                if store.batches.valid_id(path.name[8:]) and path.is_dir() and not path.is_symlink():
                    shutil.rmtree(path)
        for row in store.list():
            state = store.load(row["id"])
            self.cleanup_jobs(state)
        for row in store.batches.list():
            self.cleanup_attempts(store.batches.load(row["id"]))

    def cleanup_jobs(self, state):
        for job_id in state.get("pruned_jobs", []):
            require(self.store.batches.valid_id(job_id), "Invalid deletion record")
            for suffix in ("-native.png", "-preview.png"):
                self.store.safe_file(state["id"], job_id+suffix).unlink(missing_ok=True)

    def cleanup_attempts(self, record):
        for attempt in record["attempts"]:
            if attempt["status"] == "pruned":
                for suffix in ("-1.png", "-8.png"):
                    self.store.batches.file(record["id"], attempt["id"]+suffix).unlink(missing_ok=True)

    def busy(self, identifier):
        return bool(self.store.active and self.store.active[0] == identifier)

    def records(self):
        with self.store.lock:
            manual = []
            for row in self.store.list():
                state = self.store.load(row["id"])
                manual.append(row | {"kind":"experiment", "jobs":len(state["jobs"]),
                                     "active":self.busy(row["id"])})
            batches = [row | {"kind":"batch","jobs":row["counts"]["total"],
                              "active":self.busy(row["id"]) or row["status"]=="running"}
                       for row in self.store.batches.list()]
            return sorted(manual+batches,key=lambda r:r["created"],reverse=True)

    def details(self, kind, identifier):
        with self.store.lock:
            require(kind in ("experiment","batch"), "Unknown record kind")
            if kind == "experiment":
                state = self.store.load(identifier)
                active = self.busy(identifier)
                return {"kind":kind, "id":identifier, "name":state["name"], "active":active,
                        "jobs":[{"id":j["id"],"order":i+1,"status":j["status"],"strategy":j.get("strategy"),
                                 "mode":j.get("mode"),"decision":j.get("decision"),
                                 "protected":active or j.get("decision")=="accepted" or j["id"]==state.get("accepted_id") or j["status"] in ("queued","running"),
                                 "size":state["workspace"]["width"]}
                                for i,j in enumerate(state["jobs"])]}
            record = self.store.batches.load(identifier)
            active = self.busy(identifier) or record["status"]=="running"
            return {"kind":kind,"id":identifier,"name":record["plan"]["name"],"active":active,
                    "jobs":[{"id":a["id"],"order":r["order"],"status":a["status"],"strategy":r["strategy"],
                             "mode":record["plan"]["mode"],"size":record["plan"]["conditions"][r["condition"]]["size"],
                             "protected":active or a.get("started") is None or a["status"] in ("pruned","running","queued")}
                            for r,a in zip(record["plan"]["runs"],record["attempts"])]}

    def delete_jobs(self, kind, identifier, data):
        require(data.get("confirmation") == "DELETE", "Confirm permanent deletion")
        ids=data.get("ids")
        require(type(ids) is list and 0<len(ids)<=64 and
                all(self.store.batches.valid_id(i) for i in ids) and len(ids)==len(set(ids)),
                "Choose valid unique jobs")
        with self.store.lock:
            details=self.details(kind,identifier)
            allowed={j["id"] for j in details["jobs"] if not j["protected"]}
            require(set(ids)<=allowed, "Active, accepted-history or unavailable jobs cannot be pruned")
            if kind=="experiment":
                state=self.store.load(identifier)
                state.setdefault("pruned_requests",[]).extend(j["request_id"] for j in state["jobs"] if j["id"] in ids and j.get("request_id"))
                state["jobs"]=[j for j in state["jobs"] if j["id"] not in ids]
                state.setdefault("pruned_jobs",[]).extend(ids)
                self.store.save(state)
                self.cleanup_jobs(state)
            else:
                record=self.store.batches.load(identifier)
                for attempt in record["attempts"]:
                    if attempt["id"] in ids:
                        retained={k:attempt[k] for k in ("id","started","finished","elapsed_seconds",
                                                         "failure_kind","metadata","timeout") if k in attempt}
                        retained.update(status="pruned",prior_status=attempt["status"],pruned_at=time.time())
                        attempt.clear()
                        attempt.update(retained)
                self.store.batches.save(record)
                self.cleanup_attempts(record)
            return self.details(kind,identifier)

    def delete_records(self, data):
        require(data.get("confirmation")=="DELETE", "Confirm permanent deletion")
        selected=data.get("records")
        require(type(selected) is list and 0<len(selected)<=128, "Choose records to delete")
        with self.store.lock:
            paths=[]
            seen=set()
            for entry in selected:
                require(type(entry) is dict and entry.get("kind") in ("experiment","batch"), "Unknown record kind")
                kind,identifier=entry["kind"],entry.get("id")
                details=self.details(kind,identifier)
                require(not details["active"] and (kind,identifier) not in seen, "Record is active or duplicated")
                seen.add((kind,identifier))
                directory=(self.store.directory(identifier) if kind=="experiment"
                           else self.store.batches.directory(identifier))
                paths.append((kind,identifier,directory))
            # Deleting a resumed child must not reopen its parent's approval/replay path.
            batch_ids={identifier for kind,identifier,_ in paths if kind=="batch"}
            if batch_ids:
                for row in self.store.batches.list():
                    if row["id"] in batch_ids:
                        continue
                    parent=self.store.batches.load(row["id"])
                    if parent.get("remaining_plan_id") in batch_ids:
                        parent["remaining_plan_deleted"]=True
                        self.store.batches.save(parent)
            for _,identifier,directory in paths:
                pending=directory.parent/(".delete-"+identifier)
                require(not pending.exists(), "Deletion already pending")
                directory.rename(pending)
                shutil.rmtree(pending)
            return self.records()
