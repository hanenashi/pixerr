"""Loopback-only PIXERR Lab. Run with python -m pixerr.lab."""
import argparse
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import signal
import socket
from urllib.parse import parse_qs, urlsplit

from .engine import ValidationError, invalid_constant, require, unique_object
from .lab_artist import DEFAULT_DIRECTION, DEFAULT_EFFORT, DEFAULT_MODEL
from .lab_store import LabStore
from .lab_setup import decode_upload
from .lab_image import MAX_UPLOAD

ROOT = Path(__file__).resolve().parents[1]
STATIC = Path(__file__).resolve().parent / "lab_web"
DEFAULT_PORT = 8796
MAX_BODY = MAX_UPLOAD * 4 // 3 + 16384


def token_file(root, create=False):
    path = root / "access-token"
    if create and not path.exists():
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(descriptor, "w") as stream:
            stream.write(secrets.token_urlsafe(32) + "\n")
    require(path.is_file() and not path.is_symlink(), "Lab access secret has not been created")
    path.chmod(0o600)
    return path.read_text().strip()


class LabServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port, store, token):
        super().__init__(("127.0.0.1", port), LabHandler)
        self.store = store
        self.token = token
        self.session = secrets.token_urlsafe(32)
        self.hosts = {f"127.0.0.1:{self.server_port}", f"localhost:{self.server_port}"}


class LabHandler(BaseHTTPRequestHandler):
    server_version = "PIXERR-Lab"
    sys_version = ""

    def setup(self):
        super().setup()
        self.connection.settimeout(30)

    def log_message(self, *args):
        pass

    def reply(self, status, payload, content_type="application/json", extra=None):
        if content_type == "application/json":
            payload = json.dumps(payload, ensure_ascii=True).encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; "
                         "style-src 'self'; img-src 'self' data: blob:; connect-src 'self'; "
                         "object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(payload)

    def error(self, status, message):
        self.reply(status, {"error": message})

    def host_ok(self):
        return len(self.headers.get_all("Host", [])) == 1 and self.headers.get("Host") in self.server.hosts

    def authenticated(self):
        try:
            jar = cookies.SimpleCookie(self.headers.get("Cookie", ""))
            value = jar["pixerr_session"].value
            return secrets.compare_digest(value, self.server.session)
        except (KeyError, TypeError, cookies.CookieError):
            return False

    def body(self):
        require(self.headers.get("Transfer-Encoding") is None, "Unsupported request encoding")
        require(self.headers.get_content_type() == "application/json", "Expected JSON")
        lengths = self.headers.get_all("Content-Length", [])
        require(len(lengths) == 1 and lengths[0].isdigit(), "Invalid body length")
        length = int(lengths[0])
        require(0 < length <= MAX_BODY, "Request too large")
        raw = self.rfile.read(length)
        require(len(raw) == length, "Incomplete request")
        try:
            data = json.loads(raw, object_pairs_hook=unique_object,
                              parse_constant=invalid_constant)
        except (ValueError, UnicodeError, RecursionError) as exc:
            raise ValidationError("Invalid JSON") from exc
        require(type(data) is dict, "Expected a JSON object")
        return data

    def do_GET(self):
        self.dispatch(False)

    def do_POST(self):
        self.dispatch(True)

    def dispatch(self, mutate):
        try:
            if not self.host_ok():
                self.error(403, "Unexpected Host")
                return
            if mutate and (self.headers.get("Origin") != "http://" + self.headers["Host"] or
                           self.headers.get("X-PIXERR-Request") != "1"):
                self.error(403, "Same-origin request required")
                return
            url = urlsplit(self.path)
            if url.scheme or url.netloc:
                self.error(400, "Invalid request target")
                return
            route = url.path
            assets = {"/": ("index.html", "text/html; charset=utf-8"),
                      "/manager.js": ("manager.js", "text/javascript; charset=utf-8"),
                      "/batch.js": ("batch.js", "text/javascript; charset=utf-8"),
                      "/batch.css": ("batch.css", "text/css; charset=utf-8"),
                      "/app.js": ("app.js", "text/javascript; charset=utf-8"),
                      "/style.css": ("style.css", "text/css; charset=utf-8")}
            if not mutate and route in assets:
                name, content_type = assets[route]
                self.reply(200, (STATIC / name).read_bytes(), content_type)
                return
            if mutate and route == "/api/login":
                secret = self.body().get("token")
                if type(secret) is not str or not secret.isascii() or not secrets.compare_digest(secret, self.server.token):
                    self.error(403, "Invalid access token")
                    return
                self.reply(200, {"ok": True}, extra={"Set-Cookie":
                           f"pixerr_session={self.server.session}; HttpOnly; SameSite=Strict; Path=/"})
                return
            if not self.authenticated():
                self.error(401, "Lab access token required")
                return
            if mutate and route == "/api/logout":
                self.server.session = secrets.token_urlsafe(32)
                self.reply(200, {"ok": True}, extra={"Set-Cookie":
                           "pixerr_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0"})
                return
            self.api(route, parse_qs(url.query), mutate)
        except (ValidationError, ValueError, KeyError, TypeError, RecursionError) as exc:
            # Only validation errors intentionally generated by this application are shown.
            self.error(400, str(exc) if isinstance(exc, ValidationError) else "Invalid request or image")
        except (BrokenPipeError, ConnectionResetError, socket.timeout):
            return
        except Exception:
            self.error(500, "Lab operation failed")

    def api(self, route, query, mutate):
        store = self.server.store
        if not mutate and route == "/api/status":
            self.reply(200, {"live_enabled": store.live_enabled, "authenticated": store.capabilities["authenticated"],
                             "cli": store.capabilities["cli"], "choices": store.choices,
                             "default_model": DEFAULT_MODEL, "default_effort": DEFAULT_EFFORT,
                             "default_direction": DEFAULT_DIRECTION, "batch_cap": store.batches.cap})
            return
        if not mutate and route == "/api/fixture":
            self.reply(200, (ROOT / "experiments/m2/reference.png").read_bytes(), "image/png")
            return
        if mutate and route == "/api/setup":
            data = self.body()
            self.reply(201, store.setup.add(data.get("count"), raw=decode_upload(data.get("image"))))
            return
        setup_parts = route.strip("/").split("/")
        if len(setup_parts) == 4 and setup_parts[:2] == ["api", "setup"]:
            source_id, action = setup_parts[2:]
            if not mutate and action == "source":
                self.reply(200, store.setup.image(source_id), "image/png")
            elif mutate:
                data = self.body()
                if action == "suggest":
                    self.reply(200, store.setup.suggest(source_id, data.get("count"), data.get("locks")))
                elif action == "sample":
                    self.reply(200, store.setup.sample(source_id, data.get("x"), data.get("y")))
                elif action == "preview":
                    self.reply(200, store.setup.preview(source_id, data.get("size"), data.get("palette")))
                elif action == "discard":
                    store.setup.remove(source_id)
                    self.reply(200, {"ok": True})
                else:
                    self.error(404, "Unknown setup action")
            else:
                self.error(404, "Unknown setup action")
            return
        if route == "/api/manage":
            self.reply(200,store.manager.delete_records(self.body()) if mutate else store.manager.records())
            return
        manage_parts=route.strip("/").split("/")
        if len(manage_parts)==4 and manage_parts[:2]==["api","manage"]:
            kind,identifier=manage_parts[2:]
            self.reply(200,store.manager.delete_jobs(kind,identifier,self.body()) if mutate
                       else store.manager.details(kind,identifier))
            return
        if route == "/api/batches":
            self.reply(201 if mutate else 200,
                       store.batches.create(self.body(), self.server.session) if mutate else store.batches.list())
            return
        if mutate and route == "/api/batches/suggest":
            self.reply(200, store.batches.source_suggestion(self.body().get("source_experiment")))
            return
        batch_parts = route.strip("/").split("/")
        if len(batch_parts) >= 3 and batch_parts[:2] == ["api", "batches"]:
            batch_id, tail = batch_parts[2], batch_parts[3:]
            batch = store.batches
            session = self.server.session
            if not mutate and not tail:
                self.reply(200, batch.get(batch_id, session))
            elif mutate and tail == ["launch"]:
                self.reply(202, batch.launch(batch_id, self.body(), session))
            elif mutate and tail == ["cancel"]:
                self.body()
                self.reply(200, batch.cancel(batch_id, session))
            elif mutate and tail == ["approval"]:
                self.body()
                self.reply(200, batch.refresh_approval(batch_id, session))
            elif mutate and tail == ["resume"]:
                self.body()
                self.reply(201, batch.resume(batch_id, session))
            elif not mutate and len(tail) == 4 and tail[0] == "image":
                self.reply(200, batch.image(batch_id, tail[1], int(tail[2]), tail[3]), "image/png")
            elif not mutate and tail == ["export"]:
                self.reply(200, batch.export(batch_id, query.get("include_source") == ["1"]), "application/zip",
                           {"Content-Disposition": 'attachment; filename="pixerr-batch.zip"'})
            elif mutate and len(tail) == 3 and tail[0] == "attempts":
                if tail[2] == "rate":
                    self.reply(200, batch.rate(batch_id, tail[1], self.body(), session))
                elif tail[2] == "fork":
                    self.reply(201, batch.fork(batch_id, tail[1], self.body()))
                else:
                    self.error(404, "Unknown attempt action")
            else:
                self.error(404, "Unknown batch endpoint")
            return
        if route == "/api/experiments":
            self.reply(201 if mutate else 200, store.create(self.body()) if mutate else store.list())
            return
        parts = route.strip("/").split("/")
        if len(parts) < 3 or parts[:2] != ["api", "experiments"]:
            self.error(404, "Unknown endpoint")
            return
        experiment = parts[2]
        tail = parts[3:]
        if not mutate and not tail:
            self.reply(200, store.get(experiment))
        elif mutate and tail == ["duplicate"]:
            self.body()
            self.reply(201, store.duplicate_setup(experiment))
        elif mutate and tail == ["jobs"]:
            self.reply(202, store.start(experiment, self.body()))
        elif mutate and tail == ["rating"]:
            self.reply(200, store.rate(experiment, self.body()))
        elif mutate and len(tail) == 3 and tail[0] == "jobs":
            job, action = tail[1:]
            data = self.body()
            if action == "cancel":
                self.reply(200, store.cancel(experiment, job))
            elif action == "fork":
                self.reply(201, store.fork_candidate(experiment,job,data))
            elif action in ("accept", "reject"):
                self.reply(200, store.decide(experiment, job, action == "accept", data))
            else:
                self.error(404, "Unknown action")
        elif not mutate and len(tail) in (3, 4) and tail[0] == "image":
            kind = tail[1]
            scale = int(tail[2])
            job = tail[3] if len(tail) == 4 else None
            content = store.image(experiment, kind, scale, job)
            headers = {"Content-Disposition": f'attachment; filename="{kind}.png"'} if query.get("download") == ["1"] else None
            self.reply(200, content, "image/png", headers)
        elif not mutate and tail == ["export"]:
            bundle = store.export(experiment, query.get("include_source") == ["1"])
            self.reply(200, bundle, "application/zip",
                       {"Content-Disposition": 'attachment; filename="pixerr-experiment.zip"'})
        else:
            self.error(404, "Unknown endpoint")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--storage", type=Path, default=ROOT / "runs/lab")
    parser.add_argument("--enable-live", action="store_true", help="Allow individually consented live jobs after mock preflight")
    parser.add_argument("--batch-cap", type=int, default=64, choices=range(1,65), help="Maximum batch attempts (1–64)")
    parser.add_argument("--show-token", action="store_true", help="Show access token in your private terminal")
    args = parser.parse_args()
    root = args.storage.resolve()
    if args.show_token:
        print(token_file(root))
        return
    verified = None
    if args.enable_live:
        from .lab_preflight import verify
        try:
            verified = verify(ROOT / "experiments/m2/reference.png")
        except Exception:
            print("Live artist mock preflight failed; mock mode remains available.")
    def stop(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGHUP, stop)
    store = LabStore(root, enable_live=args.enable_live, verified_choices=verified, batch_cap=args.batch_cap)
    server = None
    try:
        server = LabServer(args.port, store, token_file(root, create=True))
        print(f"PIXERR Lab ready on http://127.0.0.1:{server.server_port} (loopback only)", flush=True)
        print("Retrieve the access token in your private terminal with --show-token.", flush=True)
        print("Live jobs available with explicit consent." if store.live_enabled else "Mock mode only.", flush=True)
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if server is not None:
            server.server_close()
        store.close()


if __name__ == "__main__":
    main()
