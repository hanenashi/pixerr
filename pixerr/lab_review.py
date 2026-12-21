"""Portable analysis-ready review bundles. All rendering is local."""
import base64
import csv
import html
import io
import json
import struct
import subprocess
import time
import tempfile
from pathlib import Path
import zipfile
import zlib

from .engine import canonical, require
from .lab_artist import USAGE_KEYS
from .lab_core import digest
from .render import png

VERSION = 2
RATING_KEYS = ("recognizability", "shapes", "palette", "appeal")
FIELDS = ("order", "attempt_id", "condition_id", "condition_name", "width", "height",
          "palette_id", "palette_name", "opaque_colours", "strategy", "model", "effort",
          "prompt_id", "repeat", "mode", "started", "finished", "status", "failure_kind",
          "elapsed_seconds", *USAGE_KEYS, "rating_recognizability", "rating_shapes",
          "rating_palette", "rating_appeal", "manual_rating", "favourite", "comments",
          "native_png", "preview_png", "grid_json", "manifest_ref")


def csv_value(value):
    # Preserve exact text in JSON; spreadsheet-safe CSV is a derived view.
    if isinstance(value, str) and (value.lstrip().startswith(("=", "+", "-", "@")) or
                                      value.startswith(("\t", "\r", "\n"))):
        return "'" + value
    return value


def report(rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=FIELDS)
    writer.writeheader()
    for row in rows:
        writer.writerow({key: csv_value(row.get(key)) for key in FIELDS})
    return stream.getvalue()


def row_for(attempt, run, condition, mode, prefix, index, manual=False):
    success = attempt["status"] in ("completed", "succeeded")
    palette = condition["palette"]
    ratings = attempt.get("ratings", {})
    usage = (attempt.get("metadata") or {}).get("usage") or {}
    return {"order": run["order"], "attempt_id": attempt["id"], "condition_id": condition["id"],
            "condition_name": condition["name"], "width": condition["size"], "height": condition["size"],
            "palette_id": condition.get("palette_id", condition["id"]), "palette_name": condition["name"],
            "opaque_colours": len(palette)-1, "strategy": run.get("strategy"), "model": run.get("model"),
            "effort": run.get("effort"), "prompt_id": run.get("prompt"), "repeat": run.get("repeat"),
            "mode": mode, "started": attempt.get("started"), "finished": attempt.get("finished"),
            "status": attempt["status"], "prior_status":attempt.get("prior_status"), "failure_kind": attempt.get("failure_kind"),
            "elapsed_seconds": attempt.get("elapsed_seconds", (attempt.get("metadata") or {}).get("elapsed_seconds")),
            **{key: usage.get(key) for key in USAGE_KEYS},
            **{"rating_"+key: ratings.get(key) for key in RATING_KEYS},
            "manual_rating": attempt.get("rating") if manual else None,
            "favourite": attempt.get("favourite"), "comments": attempt.get("comments"),
            "native_png": prefix+"-1x.png" if success else None,
            "preview_png": prefix+"-8x.png" if success else None, "grid_json": prefix+"-grid.json" if success else None,
            "manifest_ref": f"{'jobs' if manual else 'attempts'}/{index}"}


def counts(rows):
    dispatched = sum(r["started"] is not None for r in rows)
    return {"planned": len(rows), "dispatched": dispatched,
            "success": sum(r["status"] in ("completed", "succeeded") for r in rows),
            "invalid": sum(r["failure_kind"] == "invalid" for r in rows),
            "failed": sum(r["status"] == "failed" for r in rows),
            "aborted": sum(r["status"] in ("cancelled", "interrupted") for r in rows),
            "pruned": sum(r["status"]=="pruned" for r in rows),
            "remaining": len(rows)-dispatched,
            "unknown_outcome": sum(r["started"] is not None and
                ((r.get("prior_status") or r["status"]) in ("running", "interrupted", "cancelled") or
                 r["failure_kind"] in ("timeout", "provider")) for r in rows)}


def usage_totals(rows):
    return {key: {"total": sum(known) if known else None, "known": len(known),
                  "unknown": len(rows)-len(known)}
            for key in USAGE_KEYS
            for known in [[r[key] for r in rows if type(r.get(key)) is int]]}


def decode_grid(workspace, native):
    """Read the engine's lossless filter-zero RGBA PNG; verify canonical bytes."""
    require(native[:8] == b"\x89PNG\r\n\x1a\n", "Invalid native PNG")
    offset, compressed = 8, bytearray()
    while offset < len(native):
        length, kind = struct.unpack(">I4s", native[offset:offset+8])
        if kind == b"IDAT":
            compressed.extend(native[offset+8:offset+8+length])
        offset += length+12
    width, height = workspace["width"], workspace["height"]
    stride = 1+4*width
    raw = zlib.decompress(compressed)
    require(len(raw) == stride*height, "Native dimensions differ")
    lookup = {bytes(c): i for i,c in enumerate(workspace["palette"])}
    grid = [[lookup[raw[y*stride+1+x*4:y*stride+5+x*4]] for x in range(width)] for y in range(height)]
    require(native == png(workspace, grid), "Native pixels differ")
    return grid


def raster(svg):
    with tempfile.TemporaryDirectory(prefix="pixerr-sheet-") as temporary:
        source = Path(temporary)/"sheet.svg"
        source.write_text(svg)
        result = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(source),
                                 "-frames:v", "1", "-f", "image2pipe", "-c:v", "png",
                                 "-threads", "1", "pipe:1"], capture_output=True, timeout=25, check=True)
    require(result.stdout.startswith(b"\x89PNG"), "Contact sheet rendering failed")
    return result.stdout


def sheet_svg(entries, scale, columns, align_groups=False):
    # All artwork is pre-rendered at the precise integer scale. Compact cells
    # retain actual dimension differences; labels use the same report numbers.
    tile_w = max(168, 64*scale+16)
    tile_h = 64*scale+58
    positions, slot, previous = [], 0, None
    for entry in entries:
        group=(tuple(entry.get("sort",[])[:-1]) if align_groups else ("candidates",)) if "order" in entry else ("controls",)
        if previous is not None and group!=previous and slot%columns:
            slot += columns-slot%columns
        positions.append(slot)
        slot+=1
        previous=group
    width, height = columns*tile_w, max(1, (slot+columns-1)//columns)*tile_h
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{width}" height="{height}">',
             f'<rect width="{width}" height="{height}" fill="#f1f0eb"/>']
    mapping = []
    for index, entry in zip(positions,entries):
        x,y = index%columns*tile_w+8,index//columns*tile_h+5
        size = entry["size"]*scale
        image = entry.get("image")
        if image:
            data = base64.b64encode(image).decode()
            parts.append(f'<image x="{x}" y="{y}" width="{size}" height="{size}" xlink:href="data:image/png;base64,{data}"/>')
        for line, label in enumerate(entry["labels"]):
            # Truncation is display-only; full text and IDs are in the index.
            parts.append(f'<text x="{x}" y="{y+64*scale+13+line*15}" font-family="sans-serif" font-size="12" fill="#20252b">{html.escape(label[:25])}</text>')
        mapping.append({k:v for k,v in entry.items() if k != "image"} |
                       {"x":x,"y":y,"width":size,"height":size,"scale":scale})
    return "".join(parts)+"</svg>", mapping


class ReviewBundle:
    def __init__(self, kind, manifest):
        self.kind, self.manifest = kind, manifest
        self.files = {}
        self.rows = []
        self.controls = []
        self.entries = []

    def add(self, name, data):
        self.files[name] = data.encode() if isinstance(data, str) else data

    def artwork(self, prefix, workspace, grid, native=None, preview=None):
        native = png(workspace,grid) if native is None else native
        preview = png(workspace,grid,8) if preview is None else preview
        require(native == png(workspace,grid) and preview == png(workspace,grid,8), "Artwork pixels differ")
        self.add(prefix+"-1x.png",native)
        self.add(prefix+"-8x.png",preview)
        self.add(prefix+"-grid.json",canonical(grid))
        return png(workspace,grid,2)

    def finish(self, include_source, groups):
        snapshot = time.time()
        totals = counts(self.rows)
        manifest = self.manifest
        manifest.update(export_version=VERSION, kind=self.kind, snapshot_at=snapshot,
                        source_included=include_source, counts=totals, usage_totals=usage_totals(self.rows),
                        limitations="Mock output is simulated. Live outputs may vary. Unknown usage is null. Reference omission limits likeness review.")
        start, end = manifest.get("started"), manifest.get("finished")
        if start is None:
            starts=[r["started"] for r in self.rows if r["started"] is not None]
            start=min(starts) if starts else None
        if end is None and start is not None:
            end=snapshot if manifest.get("status")=="running" or any(r["status"] in ("running","queued") for r in self.rows) else max((r["finished"] or start for r in self.rows),default=start)
        manifest["elapsed_wall_seconds"] = max(0,end-start) if start is not None and end is not None else None
        self.add("report.csv",report(self.rows))
        self.add("groups.json",canonical(groups))
        # Condition-sorted rows, repeat aligned. Overview and pages use 2× pixels.
        entries=self.controls+sorted(self.entries,key=lambda e:e["sort"])
        columns=min(6,max(3,manifest.get("plan",{}).get("repeats",4)))
        align=manifest.get("plan",{}).get("repeats",1)>=3
        svg,index=sheet_svg(entries,2,columns,align)
        self.add("contact-sheet.svg",svg)
        self.add("contact-sheet.png",raster(svg))
        pages=[{"path":"contact-sheet.png","entries":index}]
        for i in range(0,len(entries),24):
            page=f"contact-sheets/page-{i//24+1:02d}.png"
            svg, mapping=sheet_svg(entries[i:i+24],2,4,align)
            self.add(page,raster(svg));pages.append({"path":page,"entries":mapping})
        self.add("contact-sheets/index.json",canonical(pages))
        plan=manifest.get("plan",{})
        lines=["# PIXERR review bundle", "", f"Format version {VERSION} · {self.kind}",
               f"Question: {plan.get('question') or plan.get('name') or manifest.get('name','Manual experiment')}",
               f"Snapshot UTC epoch: {snapshot}", f"Mode: {plan.get('mode','See each manual job')}",
               f"Counts: {json.dumps(totals)}",f"Wall seconds: {manifest['elapsed_wall_seconds']}",
               "", "## Resolved settings", ""]
        if plan:
            for key in ("sizes","strategies","palettes","models","prompts","repeats","framing"):
                value=plan.get(key)
                if key=="palettes":value=[p["name"] for p in value or []]
                lines.append(f"- {key}: {json.dumps(value,ensure_ascii=False)}")
        else:
            ws=manifest["workspace"]
            lines.append(f"- {ws['width']}×{ws['height']}, {len(ws['palette'])-1} opaque colours, framing {manifest.get('framing')}")
            lines.append(f"- Profile: {manifest.get('profile')}")
            lines.append(f"- Instructions: {manifest.get('instructions')}")
            for index, job in enumerate(manifest["jobs"],1):
                lines.append(f"- #{index}: {job.get('mode')} {job.get('strategy','legacy')} {job.get('model')}/{job.get('effort')}; {job.get('direction','')}")
        lines += ["", "## Usage and groups", "", "Provider-reported usage fields are separate, not additive cost estimates.",
                  "\n".join(f"- {k}: {v['total']} ({v['known']} known, {v['unknown']} unknown)" for k,v in manifest["usage_totals"].items()),
                  "",f"Groups: {len(groups)}; see groups.json for complete sample counts, timing and ratings.",
                  "\n".join(f"- C{g.get('condition',0)} {g.get('strategy','manual')} {g.get('model','')}/{g.get('effort','')}: {g['success']}/{g['samples']} success; median seconds {g['elapsed']['median']}" for g in groups),
                  "", "## File map", "", "- manifest.json: full settings, attempts, provenance and integrity hashes.",
                  "- report.csv: one row per attempt, spreadsheet-safe text; exact text in JSON.",
                  "- groups.json: grouped measures; unknown values remain null.",
                  "- contact-sheet.png / .svg and contact-sheets/: 2× review artwork and numbered mapping.",
                  "- candidates/, baselines/ or baseline-/accepted- files: native and 8× PNGs, grids.",
                  "- experiment.json (manual only): original experiment record.",
                  "- source.png: normalized artist reference, only when explicitly included.",
                  "", "Reference included." if include_source else "\nReference omitted; likeness evaluation is limited.",
                  "Review before sharing. This full export reveals all condition labels. No automatic upload."]
        self.add("README.md","\n".join(lines)+"\n")
        manifest["report_rows"]=self.rows
        manifest["artifact_sha256"]={name:digest(data) for name,data in sorted(self.files.items())}
        self.add("manifest.json",canonical(manifest))
        buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,"w",zipfile.ZIP_DEFLATED) as archive:
            for name,data in sorted(self.files.items()):
                archive.writestr(name,data)
        return buffer.getvalue()
