"""Credential-free loopback test of the exact Lab artist command."""
import http.server
import itertools
import json
import os
from pathlib import Path
import tempfile
import threading

from .engine import new_workspace, require
from .lab_artist import ALLOWLIST, run_live
from .lab_core import SYMBOLS, model_grid
from .render import png


def verify(reference):
    verified = set()
    sizes = iter((16, 32, 64, 32))
    for model, efforts in ALLOWLIST.items():
        for effort in efforts:
            size = next(sizes)
            palette = [[0, 0, 0, 0]] + [[i*13, i*9, i*7, 255] for i in range(1, 17 if size == 64 else 5)]
            workspace = new_workspace(size, size, palette)
            symbol = SYMBOLS[len(palette)-1]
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
                        outcomes.append(str(outputs[-1].get("output")))
                    else:
                        outcomes.append("images:" + str(sum(
                            part.get("type") == "input_image" for item in inputs
                            for part in (item.get("content") or []) if isinstance(part, dict))))
                    item = {"id": f"item_{sequence}", "status": "completed"}
                    if sequence == 1:
                        # A malicious or mistaken artist tool attempt must fail closed.
                        item.update(type="custom_tool_call", name="exec", namespace="functions",
                                    call_id="call_probe", input="text(ALL_TOOLS.map(x=>x.name));")
                    else:
                        answer = {"version": 1, "base_revision": 0,
                                  "rows": [symbol + "0" * (size - 1)] + ["0" * size] * (size - 1),
                                  "artistic_notes": "Scripted preflight"}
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
                            model, effort, png(workspace, workspace["grid"], 8), threading.Event(),
                            timeout=25, mock_provider=f"http://127.0.0.1:{server.server_port}/v1",
                            environment={"HOME": home, "CODEX_HOME": home, "PATH": os.environ["PATH"]})
                        require(requests == [(model, effort)] * 2, "Unexpected mock routing")
                        require(outcomes[0] == "images:2", "Two image attachments were not transmitted")
                        require("code-mode host is disabled" in outcomes[1], "Tool host did not fail closed")
                        require(model_grid(result, workspace)[0][0] == len(palette)-1 and metadata["tool_events"] == 0,
                                "Structured response failed")
                        verified.add((model, effort))
                    finally:
                        server.shutdown()
                        thread.join()
    return verified


if __name__ == "__main__":
    reference = Path(__file__).resolve().parents[1] / "experiments/m2/reference.png"
    for model, effort in sorted(verify(reference)):
        print(f"{model}/{effort}: loopback image pair, structured output and fail-closed tool host PASS")
