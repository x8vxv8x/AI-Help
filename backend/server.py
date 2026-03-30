from __future__ import annotations

import json
import mimetypes
import queue
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .config import HOST, PORT, PUBLIC_DIR, SANDBOX_PROFILES, SKILLS
from .events import EventBus
from .orchestrator import Orchestrator
from .providers import ProviderGateway
from .sandbox import SandboxManager
from .storage import FileStorage

storage = FileStorage()
providers = ProviderGateway()
sandbox = SandboxManager()
events = EventBus()
orchestrator = Orchestrator(storage, providers, sandbox, events)


def read_body(handler: BaseHTTPRequestHandler) -> dict:
    length = int(handler.headers.get("Content-Length", "0"))
    raw = handler.rfile.read(length) if length else b"{}"
    return json.loads(raw.decode("utf-8"))


def send_json(handler: BaseHTTPRequestHandler, status: int, payload: dict | list) -> None:
    raw = json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(raw)))
    handler.end_headers()
    handler.wfile.write(raw)


def build_dashboard() -> dict:
    return {
        "intel": storage.list_intel_events(),
        "tasks": storage.list_tasks(),
        "runs": storage.list_runs(),
        "providers": providers.list_providers(),
        "profiles": list(SANDBOX_PROFILES.values()),
        "skills": SKILLS,
    }


class AppHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/health":
            send_json(self, HTTPStatus.OK, {"ok": True})
            return

        if path == "/api/dashboard":
            send_json(self, HTTPStatus.OK, build_dashboard())
            return

        if path == "/api/tasks":
            send_json(self, HTTPStatus.OK, storage.list_tasks())
            return

        if path == "/api/intel":
            send_json(self, HTTPStatus.OK, storage.list_intel_events())
            return

        if path == "/api/runs":
            send_json(self, HTTPStatus.OK, storage.list_runs())
            return

        if path.startswith("/api/runs/") and path.endswith("/events"):
            run_id = path.split("/")[-2]
            self.stream_events(run_id)
            return

        if path.startswith("/api/runs/"):
            run_id = path.split("/")[-1]
            run = storage.get_run(run_id)
            if not run:
                send_json(self, HTTPStatus.NOT_FOUND, {"error": "Not found"})
                return
            send_json(self, HTTPStatus.OK, run)
            return

        if path == "/api/providers":
            send_json(self, HTTPStatus.OK, providers.list_providers())
            return

        if path == "/api/profiles":
            send_json(self, HTTPStatus.OK, sandbox.list_profiles())
            return

        if path == "/api/skills":
            send_json(self, HTTPStatus.OK, SKILLS)
            return

        self.serve_static(path)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/tasks":
            body = read_body(self)
            if not body.get("title") or not body.get("goal"):
                send_json(self, HTTPStatus.BAD_REQUEST, {"error": "title and goal are required"})
                return
            task = storage.create_task(body)
            send_json(self, HTTPStatus.CREATED, task)
            return

        if path == "/api/intel":
            body = read_body(self)
            if not body.get("title") or not body.get("summary"):
                send_json(self, HTTPStatus.BAD_REQUEST, {"error": "title and summary are required"})
                return
            intel = storage.create_intel_event(body)
            send_json(self, HTTPStatus.CREATED, intel)
            return

        if path.startswith("/api/intel/") and path.endswith("/promote"):
            intel_id = path.split("/")[-2]
            intel = storage.get_intel_event(intel_id)
            if not intel:
                send_json(self, HTTPStatus.NOT_FOUND, {"error": "Intel event not found"})
                return
            task = storage.create_task(
                {
                    "title": intel["title"],
                    "goal": intel["summary"],
                    "category": intel.get("category", "general"),
                    "riskLevel": "low" if intel.get("relevance") == "高" else "medium",
                    "preferredProvider": "deepseek",
                    "notes": f'由情报事件转入任务，来源: {intel.get("source", "未知来源")}',
                }
            )
            storage.update_intel_event(intel_id, {"status": "promoted", "linkedTaskId": task["id"]})
            send_json(self, HTTPStatus.CREATED, {"intel": storage.get_intel_event(intel_id), "task": task})
            return

        if path == "/api/runs":
            body = read_body(self)
            if not body.get("taskId"):
                send_json(self, HTTPStatus.BAD_REQUEST, {"error": "taskId is required"})
                return
            run = orchestrator.start_run(body["taskId"], body.get("providerId"), body.get("profileId"))
            send_json(self, HTTPStatus.CREATED, run)
            return

        if path == "/api/provider-config":
            body = read_body(self)
            if not body.get("providerId"):
                send_json(self, HTTPStatus.BAD_REQUEST, {"error": "providerId is required"})
                return
            provider = providers.save_provider_config(
                body["providerId"],
                {
                    "apiKey": body.get("apiKey"),
                    "baseUrl": body.get("baseUrl"),
                    "model": body.get("model"),
                },
            )
            send_json(self, HTTPStatus.OK, provider)
            return

        if path == "/api/provider-test":
            body = read_body(self)
            if not body.get("providerId"):
                send_json(self, HTTPStatus.BAD_REQUEST, {"error": "providerId is required"})
                return
            result = providers.test_provider(
                body["providerId"],
                {
                    "apiKey": body.get("apiKey"),
                    "baseUrl": body.get("baseUrl"),
                    "model": body.get("model"),
                },
            )
            send_json(self, HTTPStatus.OK, result)
            return

        send_json(self, HTTPStatus.NOT_FOUND, {"error": "Not found"})

    def stream_events(self, run_id: str) -> None:
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.end_headers()

        subscriber = events.subscribe(run_id)
        run = storage.get_run(run_id)
        if run:
            for log in run.get("logs", []):
                payload = f"data: {json.dumps(log, ensure_ascii=False)}\n\n".encode("utf-8")
                self.wfile.write(payload)
                self.wfile.flush()

        try:
            while True:
                try:
                    message = subscriber.get(timeout=15)
                except queue.Empty:
                    self.wfile.write(b": heartbeat\n\n")
                    self.wfile.flush()
                    continue
                self.wfile.write(message.encode("utf-8"))
                self.wfile.flush()
                latest = storage.get_run(run_id)
                if latest and latest.get("status") == "completed" and latest.get("decision"):
                    break
        except BrokenPipeError:
            pass
        finally:
            events.unsubscribe(run_id, subscriber)

    def serve_static(self, path: str) -> None:
        target = PUBLIC_DIR / ("index.html" if path == "/" else path.lstrip("/"))
        if not target.exists() or not target.is_file():
            send_json(self, HTTPStatus.NOT_FOUND, {"error": "Not found"})
            return
        content = target.read_bytes()
        content_type = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, format: str, *args) -> None:
        return


def main() -> None:
    storage.init()
    sandbox.init()
    httpd = ThreadingHTTPServer((HOST, PORT), AppHandler)
    print(f"AI-Help Python backend listening on http://{HOST}:{PORT}")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
