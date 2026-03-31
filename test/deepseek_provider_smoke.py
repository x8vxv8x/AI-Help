from __future__ import annotations

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.providers import ProviderGateway


class FakeDeepSeekHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        if self.path != "/chat/completions":
            self.send_response(404)
            self.end_headers()
            return

        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8")
        payload = json.loads(raw)
        user_prompt = payload["messages"][-1]["content"]
        body = {
            "id": "chatcmpl-fake",
            "object": "chat.completion",
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": f"已收到 DeepSeek 兼容请求。摘要: {user_prompt[:48]}",
                    },
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": 42,
                "completion_tokens": 12,
                "total_tokens": 54,
            },
        }
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args) -> None:
        return


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeDeepSeekHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    root = ROOT / "debug" / "deepseek_provider_smoke"
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True, exist_ok=True)

    try:
        gateway = ProviderGateway(
            providers=[
                {
                    "id": "deepseek",
                    "label": "DeepSeek",
                    "type": "openai-compatible",
                    "model": "deepseek-chat",
                    "envKey": None,
                    "baseUrl": f"http://127.0.0.1:{server.server_port}",
                    "apiKeyRequired": True,
                }
            ],
            settings_path=root / "provider.toml",
            state_path=root / "provider_status.json",
        )
        gateway.save_provider_config(
            "deepseek",
            {
                "apiKey": "fake-key",
                "baseUrl": f"http://127.0.0.1:{server.server_port}",
                "model": "deepseek-chat",
            },
        )
        result = gateway.run_agent(
            "deepseek",
            "evaluator",
            {
                "title": "测试 DeepSeek 兼容层",
                "goal": "验证 OpenAI 兼容调用是否正常。",
                "riskLevel": "low",
                "category": "provider",
                "notes": "",
            },
            {"source": "smoke-test"},
        )
        assert result["mode"] == "live"
        assert result["providerId"] == "deepseek"
        assert "DeepSeek 兼容请求" in result["content"]
        assert result["meta"]["tokenUsage"]["total_tokens"] == 54
        print("DeepSeek provider smoke test passed.")
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
