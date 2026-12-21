"""Credential-free loopback test of the exact Lab artist command and inputs."""
import base64
import http.server
import itertools
import json
import os
from pathlib import Path
import tempfile
import threading

from .engine import candidate, new_workspace, require
from .lab_artist import ALLOWLIST, DRAFT_STRATEGIES, SEEDED_STRATEGIES, build_prompt, run_live
from .lab_core import SYMBOLS, digest, make_patch, model_grid
from .render import png


def probe(reference, model, effort, size, strategy):
    palette = [[0, 0, 0, 0]] + [[i*13, i*9, i*7, 255] for i in range(1, 17 if size == 64 else 5)]
    workspace = new_workspace(size, size, palette)
    # A non-zero canonical revision and a different baseline distinguish
    # the seed from the actual patch base.
    workspace["revision"] = 3
    workspace["grid"][0][0] = 1
    baseline = [[0] * size for _ in range(size)]
    baseline[size//2][size//2] = 2
    seed_grid = baseline if strategy in SEEDED_STRATEGIES else None
    seed_preview = png(workspace, seed_grid, 8) if seed_grid is not None else None
    previous = png(workspace, workspace["grid"], 8) if strategy == "refine" else None
    if strategy == "refine":
        workspace["selection"] = [[1, 1]]
        workspace["locked"] = [[0, 0]]
    expected = [row.copy() for row in workspace["grid"]]
    expected[1][1] = len(palette) - 1
    answer = {"version": 1, "base_revision": 3,
              "rows": ["".join(SYMBOLS[index] for index in row) for row in expected],
              "artistic_notes": "Scripted preflight"}
    expected_prompt = build_prompt(workspace, "test", "match", strategy, seed_grid=seed_grid)
    expected_images = [digest(reference.read_bytes())]
    if previous is not None or seed_preview is not None:
        expected_images.append(digest(previous if previous is not None else seed_preview))
    requests, outcomes, counter = [], [], itertools.count(1)

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["content-length"])))
            sequence = next(counter)
            requests.append((body.get("model"), body.get("reasoning", {}).get("effort")))
            inputs = body.get("input", [])
            outputs = [item for item in inputs if item.get("type") in
                       ("custom_tool_call_output", "function_call_output")]
            if outputs:
                outcomes.append(("tool", "code-mode host is disabled" in str(outputs[-1].get("output"))))
            else:
                parts = [part for item in inputs for part in (item.get("content") or [])
                         if isinstance(part, dict)]
                text = "\n".join(part.get("text", "") for part in parts if part.get("type") == "input_text")
                image_hashes = []
                for part in parts:
                    if part.get("type") == "input_image":
                        value = part.get("image_url")
                        if isinstance(value, str) and value.startswith("data:") and ";base64," in value:
                            image_hashes.append(digest(base64.b64decode(value.split(",", 1)[1])))
                        else:
                            image_hashes.append(None)
                outcomes.append(("input", expected_prompt in text, image_hashes == expected_images))
            item = {"id": f"item_{sequence}", "status": "completed"}
            if sequence == 1:
                # A malicious or mistaken tool request must fail closed in every strategy.
                item.update(type="custom_tool_call", name="exec", namespace="functions",
                            call_id="call_probe", input="text(ALL_TOOLS.map(x=>x.name));")
            else:
                item.update(type="message", role="assistant", content=[
                    {"type": "output_text", "text": json.dumps(answer), "annotations": []}])
            response = {"id": f"resp_{sequence}", "object": "response", "created_at": 0,
                        "status": "completed", "model": body.get("model"), "output": [item],
                        "usage": {"input_tokens": 10, "output_tokens": 3, "total_tokens": 13}}
            events = [
                ("response.created", {"response": dict(response, status="in_progress", output=[])}),
                ("response.output_item.added", {"response_id": response["id"], "output_index": 0,
                                                "item": dict(item, status="in_progress")}),
                ("response.output_item.done", {"response_id": response["id"], "output_index": 0,
                                               "item": item}),
                ("response.completed", {"response": response})]
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for event, payload in events:
                self.wfile.write(f"event: {event}\ndata: {json.dumps(dict(payload, type=event))}\n\n".encode())
            self.wfile.write(b"data: [DONE]\n\n")

    with tempfile.TemporaryDirectory(prefix="pixerr-preflight-") as home:
        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                result, metadata = run_live(reference, workspace, "test", "match",
                    model, effort, previous, threading.Event(), timeout=25,
                    mock_provider=f"http://127.0.0.1:{server.server_port}/v1",
                    environment={"HOME": home, "CODEX_HOME": home, "PATH": os.environ["PATH"]},
                    strategy=strategy, seed_grid=seed_grid, seed_preview=seed_preview)
                require(requests == [(model, effort)] * 2, "Unexpected mock routing")
                require(outcomes[0] == ("input", True, True),
                        f"{strategy} request prompt or image bytes differ: {outcomes[0]}")
                require(outcomes[1] == ("tool", True), "Tool host did not fail closed")
                grid = model_grid(result, workspace)
                require(grid == expected and candidate(workspace, make_patch(workspace, grid)) == expected
                        and metadata["tool_events"] == 0, "Structured response failed")
            finally:
                server.shutdown()
                thread.join()


def verify(reference):
    verified = set()
    sizes = itertools.cycle((16, 32, 64))
    for model, efforts in ALLOWLIST.items():
        for effort in efforts:
            for strategy in (*DRAFT_STRATEGIES, "refine"):
                probe(reference, model, effort, next(sizes), strategy)
            verified.add((model, effort))
    return verified


if __name__ == "__main__":
    reference = Path(__file__).resolve().parents[1] / "experiments/m2/reference.png"
    for model, effort in sorted(verify(reference)):
        print(f"{model}/{effort}: Freehand, Guided, Hybrid, accepted refinement, exact images/prompt and fail-closed host PASS")
