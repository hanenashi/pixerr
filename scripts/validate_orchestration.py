"""Credential-free loopback validation of the installed Codex CLI's V1 tools.

Run from the PIXERR root with Python 3.10+ and Codex on PATH.
No real inference, project writes, or persistent trust changes.
"""
import http.server
import itertools
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading


CAP_CODE = """
const spawn = tools.multi_agent_v1__spawn_agent;
const wait = tools.multi_agent_v1__wait_agent;
const close = tools.multi_agent_v1__close_agent;
const metadata = ALL_TOOLS.find(t => t.name === "multi_agent_v1__spawn_agent");
text({roles: ["pixerr_explorer", "pixerr_worker", "pixerr_reviewer"].every(
  role => metadata.description.includes(role))});
const a = await spawn({agent_type:"pixerr_explorer",message:"MOCK_CHILD_EXPLORER"});
const b = await spawn({agent_type:"pixerr_worker",message:"MOCK_CHILD_WORKER"});
for (const agent of [a,b]) {
  const result = await wait({targets:[agent.agent_id],timeout_ms:10000});
  text({completed: Object.values(result.status).some(s => "completed" in s)});
}
try {
  await spawn({agent_type:"pixerr_reviewer",message:"MOCK_CHILD_UNEXPECTED"});
  text({thirdError:"unexpected success"});
} catch(e) {text({thirdError:String(e)});}
await close({target:a.agent_id});
const c = await spawn({agent_type:"pixerr_reviewer",message:"MOCK_CHILD_REVIEWER"});
const result = await wait({targets:[c.agent_id],timeout_ms:10000});
text({reused:Object.values(result.status).some(s => "completed" in s)});
await close({target:b.agent_id});
await close({target:c.agent_id});
"""
DEPTH_CODE = """
const a = await tools.multi_agent_v1__spawn_agent(
  {agent_type:"pixerr_explorer",message:"MOCK_CHILD_DEPTH"});
await tools.multi_agent_v1__wait_agent({targets:[a.agent_id],timeout_ms:10000});
await tools.multi_agent_v1__close_agent({target:a.agent_id});
"""
NEST_CODE = """
try {
  await tools.multi_agent_v1__spawn_agent(
    {agent_type:"pixerr_worker",message:"MOCK_CHILD_UNEXPECTED"});
  text({nestedError:"unexpected success"});
} catch(e) {text({nestedError:String(e)});}
"""
SOLO_CODE = """
text({discovered:ALL_TOOLS.filter(t=>/spawn_agent/.test(t.name)).map(t=>t.name)});
try {
  await tools.multi_agent_v1__spawn_agent(
    {agent_type:"pixerr_explorer",message:"MOCK_CHILD_UNEXPECTED"});
  text({soloError:"unexpected success"});
} catch(e) {text({soloError:String(e)});}
"""
SCENARIOS = {"cap": CAP_CODE, "depth": DEPTH_CODE, "solo": SOLO_CODE}
CHILDREN = ("EXPLORER", "WORKER", "REVIEWER", "DEPTH", "UNEXPECTED")


class MockServer(http.server.ThreadingHTTPServer):
    def __init__(self, scenario):
        super().__init__(("127.0.0.1", 0), MockHandler)
        self.scenario = scenario
        self.counter = itertools.count(1)
        self.requests = []
        self.results = []


class MockHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        sequence = next(self.server.counter)
        inputs = body.get("input", [])
        user_text = " ".join(str(item.get("content")) for item in inputs
                             if item.get("role") == "user")
        role = next((role for role in CHILDREN if "MOCK_CHILD_" + role in user_text),
                    "PRIMARY")
        self.server.requests.append((role, body.get("model"), body.get("reasoning", {}).get("effort")))
        outputs = [item for item in inputs if item.get("type") in
                   ("custom_tool_call_output", "function_call_output")]
        program = None
        if outputs:
            output = outputs[-1].get("output")
            if isinstance(output, str):
                output = [{"text": line} for line in output.splitlines()]
            for item in output:
                try:
                    value = json.loads(item.get("text", ""))
                except (TypeError, ValueError):
                    continue
                if isinstance(value, dict):
                    self.server.results.append((role, value))
        elif role == "PRIMARY":
            program = SCENARIOS[self.server.scenario]
        elif role == "DEPTH":
            program = NEST_CODE

        item = {"id": f"item_{sequence}", "status": "completed"}
        if program:
            item.update(type="custom_tool_call", name="exec", namespace="functions",
                        call_id=f"call_{sequence}", input=program)
        else:
            item.update(type="message", role="assistant", content=[
                {"type": "output_text", "text": f"mock {role} complete", "annotations": []}])
        response = {"id": f"resp_{sequence}", "object": "response", "created_at": 0,
                    "status": "completed", "model": body.get("model"), "output": [item],
                    "usage": {"input_tokens": 10, "output_tokens": 3, "total_tokens": 13}}
        events = [
            ("response.created", {"response": dict(response, status="in_progress", output=[])}),
            ("response.output_item.added", {"response_id": response["id"], "output_index": 0,
                                            "item": dict(item, status="in_progress")}),
            ("response.output_item.done", {"response_id": response["id"], "output_index": 0,
                                           "item": item}),
            ("response.completed", {"response": response}),
        ]
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for event, data in events:
            self.wfile.write(f"event: {event}\ndata: {json.dumps(dict(data, type=event))}\n\n".encode())
            self.wfile.flush()
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()


def run(root, scenario):
    with tempfile.TemporaryDirectory(prefix="pixerr-codex-mock-") as home:
        with MockServer(scenario) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                Path(home, "config.toml").write_text(
                    'model_provider = "mock"\n[model_providers.mock]\nname = "mock"\n'
                    f'base_url = "http://127.0.0.1:{server.server_port}/v1"\n'
                    'wire_api = "responses"\n'
                    f'[projects.{json.dumps(str(root))}]\ntrust_level = "trusted"\n')
                command = ["codex", "exec", "--strict-config", "--ephemeral", "--json",
                           "--sandbox", "read-only", "-C", str(root)]
                if scenario == "solo":
                    command += ["-m", "gpt-6.2-astra", "-c", 'model_reasoning_effort="high"',
                                "-c", "agents.enabled=false"]
                # Exclude real credentials, proxies and user-level configuration.
                environment = {"PATH": os.environ["PATH"], "HOME": home, "CODEX_HOME": home}
                result = subprocess.run(command + ["MOCK_PRIMARY: controlled orchestration validation."],
                                        env=environment, stdin=subprocess.DEVNULL,
                                        capture_output=True, text=True, timeout=55)
                assert result.returncode == 0 and "turn.completed" in result.stdout, "CLI did not complete"
                return server.requests, server.results
            finally:
                server.shutdown()
                thread.join()


def verify(scenario, requests, results):
    expected_roles = {"cap": {"PRIMARY", "EXPLORER", "WORKER", "REVIEWER"},
                      "depth": {"PRIMARY", "DEPTH"}, "solo": {"PRIMARY"}}[scenario]
    expected_model = ("gpt-6.2-astra", "high") if scenario == "solo" else ("gpt-5.6-luna", "low")
    assert {role for role, _, _ in requests} == expected_roles, "unexpected/missing child request"
    assert all((model, effort) == expected_model for _, model, effort in requests), "wrong routing"
    primary = [value for role, value in results if role == "PRIMARY"]
    if scenario == "cap":
        assert {"roles": True} in primary, "role discovery failed"
        assert primary.count({"completed": True}) == 2, "two roles did not complete"
        assert any("agent thread limit reached" in value.get("thirdError", "") for value in primary)
        assert {"reused": True} in primary, "slot reuse failed"
    elif scenario == "depth":
        assert any(role == "DEPTH" and "is not a function" in value.get("nestedError", "")
                   for role, value in results), "nested spawn was not rejected"
    else:
        assert {"discovered": []} in primary, "delegation tool exposed with agents disabled"
        assert any("is not a function" in value.get("soloError", "") for value in primary)
    print(f"{scenario}: PASS — {', '.join(sorted(expected_roles))}; {expected_model[0]}/{expected_model[1]}")


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    for scenario in SCENARIOS:
        verify(scenario, *run(root, scenario))
