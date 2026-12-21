"""Offline schema-2 review bundle verifier, using no Lab server or model."""
import argparse
import base64
import csv
import io
import json
from pathlib import Path
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pixerr.engine import canonical, new_workspace
from pixerr.lab_core import digest
from pixerr.lab_review import FIELDS, csv_value
from pixerr.render import png


def verify(path):
    with zipfile.ZipFile(path) as archive:
        files=set(archive.namelist())
        assert archive.testzip() is None
        manifest=json.loads(archive.read("manifest.json"))
        assert manifest["export_version"]==2 and "approval" not in manifest
        assert files==set(manifest["artifact_sha256"])|{"manifest.json"}
        assert all(digest(archive.read(name))==sha for name,sha in manifest["artifact_sha256"].items())
        assert ("source.png" in files)==manifest["source_included"]
        assert "original.bin" not in files
        if manifest["source_included"]:
            assert digest(archive.read("source.png"))==manifest.get("plan",manifest)["reference_sha256"]
        table=csv.DictReader(io.StringIO(archive.read("report.csv").decode()))
        assert tuple(table.fieldnames)==FIELDS and len(set(table.fieldnames))==len(FIELDS)
        rows=list(table)
        assert len(rows)==len(manifest["report_rows"])==manifest["counts"]["planned"]
        assert [int(r["order"]) for r in rows]==list(range(1,len(rows)+1))
        for actual,expected in zip(rows,manifest["report_rows"]):
            assert actual=={k:"" if expected.get(k) is None else str(csv_value(expected[k])) for k in FIELDS}
        art={}
        def check(prefix,palette,size):
            workspace=new_workspace(size,size,palette)
            grid=json.loads(archive.read(prefix+"-grid.json"))
            for scale in (1,8):
                assert archive.read(prefix+f"-{scale}x.png")==png(workspace,grid,scale)
            return workspace,grid
        if manifest["kind"]=="batch":
            plan=manifest["plan"]
            assert digest(canonical(plan).encode())==manifest["plan_digest"]
            for c in plan["conditions"]:
                prefix=f"baselines/{c['id']}"
                art[("baseline",c["id"])]=check(prefix,c["palette"],c["size"])
                assert digest(archive.read(prefix+"-grid.json"))==c["grid_sha256"]
                assert digest(archive.read(prefix+"-8x.png"))==c["preview_sha256"]
            for run,a,row in zip(plan["runs"],manifest["attempts"],rows):
                assert run["id"]==a["id"]==row["attempt_id"] and run["order"]==int(row["order"])
                c=plan["conditions"][run["condition"]]
                if run["seed"]:
                    assert run["seed"]["grid_sha256"]==c["grid_sha256"]
                    assert run["seed"]["preview_sha256"]==c["preview_sha256"]
                if a["status"]=="succeeded":
                    art[("candidate",a["id"])]=check("candidates/"+a["id"],c["palette"],c["size"])
                    assert art[("candidate",a["id"])][1]==a["grid"]
                    assert digest(archive.read(row["preview_png"]))==a["review"]["preview_sha256"]
                    assert digest(canonical(a["review"]).encode())==a["review_digest"]
                    assert digest(canonical(a["proposal"]).encode())==a["review"]["proposal_sha256"]
                    assert digest(archive.read(row["native_png"]))==a["native_sha256"]
                else:
                    assert not row["native_png"] and not row["grid_json"]
        else:
            ws=manifest["workspace"]
            for kind in ("baseline","accepted"):
                art[(kind,None)]=check(kind,ws["palette"],ws["width"])
            for job,row in zip(manifest["jobs"],rows):
                assert job["id"]==row["attempt_id"]
                if job["status"]=="completed":
                    art[("candidate",job["id"])]=check("candidates/"+job["id"],ws["palette"],ws["width"])
                    if job.get("review"):
                        assert digest(archive.read(row["preview_png"]))==job["review"]["preview_sha256"]
                    seed=(job.get("inputs") or {}).get("seed")
                    if seed and seed["kind"]=="baseline":
                        assert digest(archive.read("baseline-grid.json"))==seed["grid_sha256"]
                    elif seed and seed["kind"]=="accepted":
                        parent=next(j for j in manifest["jobs"] if j.get("accepted_revision")==seed["revision"])
                        prefix="candidates/"+parent["id"]
                        assert digest(archive.read(prefix+"-grid.json"))==seed["grid_sha256"]
                        assert digest(archive.read(prefix+"-8x.png"))==seed["preview_sha256"]
        pages=json.loads(archive.read("contact-sheets/index.json"))
        all_entries=pages[0]["entries"]
        assert sorted(e["order"] for e in all_entries if "order" in e)==list(range(1,len(rows)+1))
        def artwork(entry):
            if "attempt_id" in entry:
                return art.get(("candidate",entry["attempt_id"]))
            if "condition_id" in entry:
                return art[("baseline",entry["condition_id"])]
            return art[(entry["labels"][0].lower(),None)]
        svg=ET.fromstring(archive.read("contact-sheet.svg"))
        images=[base64.b64decode(e.attrib["{http://www.w3.org/1999/xlink}href"].split(",",1)[1])
                for e in svg if e.tag.endswith("}image")]
        expected=[png(*artwork(e),e["scale"]) for e in all_entries if artwork(e)]
        assert images==expected
        assert [e.text for e in svg if e.tag.endswith("}text")]==[label[:25] for e in all_entries for label in e["labels"]]
        for page in pages:
            data=archive.read(page["path"])
            width,height=struct.unpack(">II",data[16:24])
            rgba=subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-i","pipe:0","-f","rawvideo",
                                 "-pix_fmt","rgba","-threads","1","pipe:1"],input=data,capture_output=True,check=True).stdout
            assert len(rgba)==width*height*4
            for e in page["entries"]:
                assert e["x"]+e["width"]<=width and e["y"]+e["height"]<=height
                source=artwork(e)
                if not source:continue
                ws,grid=source
                for y,row in enumerate(grid):
                    for x,cell in enumerate(row):
                        color=bytes(ws["palette"][cell] if cell else [241,240,235,255])
                        for dy in range(e["scale"]):
                            start=((e["y"]+y*e["scale"]+dy)*width+e["x"]+x*e["scale"])*4
                            assert rgba[start:start+4*e["scale"]]==color*e["scale"], (e["labels"],x,y)
        return len(rows),len(art),len(pages)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundles",nargs="+")
    args=parser.parse_args()
    for path in args.bundles:
        attempts,art,pages=verify(path)
        print(f"{Path(path).name}: {attempts} attempts, {art} artworks, {pages} PNG sheets verified")
