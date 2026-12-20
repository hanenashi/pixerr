"""Bounded, separate Codex artist invocation for the M2 bird experiment.

Each explicit invocation is one requested draft or revision. Output and raw
CLI events stay in the ignored run directory until reviewed by the laboratory.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import time

MODEL = "gpt-6.1-terra"
EFFORT = "medium"
SYMBOLS = "0123456789ABC"
NAMES = ("transparent", "charcoal", "deep blue", "dark teal", "teal", "seafoam",
         "pale mint", "rust shadow", "burnt orange", "amber", "cream", "ivory", "warm brown")
SCHEMA = {
    "type": "object",
    "properties": {
        "version": {"type": "integer"},
        "base_revision": {"type": "integer"},
        "rows": {"type": "array", "minItems": 32, "maxItems": 32,
                 "items": {"type": "string", "pattern": "^[0-9ABC]{32}$"}},
        "artistic_notes": {"type": "string"},
    },
    "required": ["version", "base_revision", "rows", "artistic_notes"],
    "additionalProperties": False,
}


def run(reference, settings, run_dir, previous=None, preview=None, revision=0, repair=None):
    if revision not in (0, 1, 2):
        raise ValueError("M2 authorizes a draft and up to two revisions")
    if (previous is None) != (preview is None) or (revision == 0) != (previous is None):
        raise ValueError("revisions require both the prior rows and preview")
    if repair is not None and (revision != 0 or previous is not None):
        raise ValueError("repair requires an unaccepted draft")
    run_dir.mkdir(parents=True, exist_ok=False)
    palette = json.loads(settings.read_text())["palette"]
    if len(palette) != len(SYMBOLS):
        raise ValueError("unexpected palette")
    colors = "\n".join(f"{symbol}: {name} #{''.join(f'{channel:02x}' for channel in rgba[:3])}"
                       for symbol, name, rgba in zip(SYMBOLS, NAMES, palette))
    prompt = f"""You are a pixel artist creating an original 32 by 32 sprite inspired by the attached independent bird illustration.
Make deliberate artistic decisions: simplify feather detail into well-organized color clusters, exaggerate the bright eye and pointed beak if useful, adjust proportions for readability, keep the head and belly distinct, use a coherent stepped silhouette, and make feet and tail read at native size. Think of this as a small hand-drawn game sprite. A mechanically sampled or faithfully resized picture is not the objective. Preserve the bird's teal back, warm amber breast, cream cheek, dark beak, feet, and tail where artistically useful. Leave transparent breathing room. No backdrop, gradients, smoothing, or antialiasing.

The ONLY colors you may use are these fixed palette symbols:
{colors}

Return exactly 32 row strings, each exactly 32 characters long, top row first, left to right. The only allowed symbols are {SYMBOLS}. 0 is transparent. Each letter/digit is exactly one discrete pixel. Each row must be length 32 including leading/trailing zeros. Use your own artistic composition. No spaces, separators, or row numbers. Output version 1 and base_revision {revision}. Include a short artistic_notes describing concrete decisions. The laboratory will convert rows into validated, revisioned cell operations. Use the provided images only, reason directly and return the structured response. Do not call tools.
"""
    if previous is not None:
        prior = json.loads(previous.read_text())
        prompt += ("\nThe second image is your previous exact 8x pixel preview. Inspect it alongside "
                   "the first source. Identify concrete visual weaknesses and improve the drawing; "
                   "you may change silhouette, proportions, eye, tail and color clusters. "
                   "Keep successful features. A review noticed a tight right-edge margin, tiny feet, "
                   "and a narrow amber breast. Consider a clearer beak margin, fuller breast, "
                   "and separated feet if they improve your composition. Make your own visual decisions. "
                   "Return the complete revised 32x32 rows. "
                   "Here is your previous grid for coordinate accuracy:\n" + "\n".join(prior["rows"]))
    if repair is not None:
        rejected = json.loads(repair.read_text())
        malformed = [f"row {index + 1}: {len(row)} symbols" for index, row in
                     enumerate(rejected["rows"]) if len(row) != 32]
        prompt += ("\nYour initial draft was rejected without any mutation. Invalid lengths: "
                   + ", ".join(malformed) + ". Correct the structural error while preserving "
                   "the intentional artwork. Check every row's length and return all 32 rows. "
                   "The rejected draft was:\n" + "\n".join(rejected["rows"]))
    with tempfile.TemporaryDirectory(prefix="pixerr-artist-") as temporary:
        job = Path(temporary)
        shutil.copyfile(reference, job / "reference.png")
        (job / "schema.json").write_text(json.dumps(SCHEMA))
        command = ["codex", "exec", "--strict-config", "--ephemeral", "--ignore-user-config",
                   "--ignore-rules", "--skip-git-repo-check", "--sandbox", "read-only",
                   "--disable", "code_mode_host", "--disable", "shell_tool",
                   "--disable", "view_image", "--disable", "image_generation",
                   "--disable", "hooks", "--disable", "plugins", "--disable", "skill_search",
                   "--disable", "skill_mcp_dependency_install", "-c", 'agents.enabled=false',
                   "-c", 'web_search="disabled"', "-c", 'approval_policy="never"',
                   "-m", MODEL, "-c", f'model_reasoning_effort="{EFFORT}"',
                   "--json", "-C", str(job), "--output-schema", str(job / "schema.json"),
                   "-o", str(job / "response.json"), "-i", str(job / "reference.png")]
        if preview is not None:
            shutil.copyfile(preview, job / "previous.png")
            command += ["-i", str(job / "previous.png")]
        command.append("-")
        start = time.monotonic()
        with (run_dir / "events.jsonl").open("w") as events, (run_dir / "stderr.log").open("w") as stderr:
            process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=events, stderr=stderr,
                                       text=True, cwd=job, start_new_session=True)
            timed_out = False
            try:
                process.communicate(prompt, timeout=180)
            except subprocess.TimeoutExpired:
                timed_out = True
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
        usage = None
        completed = False
        for line in (run_dir / "events.jsonl").read_text().splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if event.get("type") == "turn.completed":
                completed = True
                usage = event.get("usage")
        metadata = {"model": MODEL, "reasoning_effort": EFFORT, "base_revision": revision,
                    "elapsed_seconds": round(time.monotonic() - start, 2),
                    "job": "repair" if repair else "revision" if previous else "draft",
                    "exit_code": process.returncode, "completed": completed, "timed_out": timed_out,
                    "usage": usage}
        (run_dir / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
        if process.returncode == 0 and completed and (job / "response.json").is_file():
            shutil.copyfile(job / "response.json", run_dir / "response.json")
        print(json.dumps(metadata))
        if not (run_dir / "response.json").is_file():
            raise SystemExit("Artist did not produce a completed response; inspect local logs.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("settings", type=Path)
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--preview", type=Path)
    parser.add_argument("--revision", type=int, default=0)
    parser.add_argument("--repair", type=Path)
    args = parser.parse_args()
    run(args.reference, args.settings, args.run_dir, args.previous, args.preview, args.revision, args.repair)
