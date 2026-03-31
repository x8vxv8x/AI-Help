from __future__ import annotations

import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.providers import ProviderGateway
from backend.config import read_toml


class FakeProviderHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        if self.path != "/chat/completions":
            self.send_response(404)
            self.end_headers()
            return
        response = {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": "连接测试成功，接口已通。",
                    }
                }
            ],
            "usage": {"prompt_tokens": 10, "completion_tokens": 8, "total_tokens": 18},
        }
        data = json.dumps(response, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args) -> None:
        return


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeProviderHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    settings_root = ROOT / "debug" / "provider_config_smoke"
    if settings_root.exists():
        shutil.rmtree(settings_root)
    settings_root.mkdir(parents=True, exist_ok=True)

    try:
        settings_path = settings_root / "provider.toml"
        state_path = settings_root / "provider_status.json"
        gateway = ProviderGateway(
            providers=[
                {
                    "id": "deepseek",
                    "label": "DeepSeek",
                    "type": "openai-compatible",
                    "model": "deepseek-chat",
                    "envKey": "DEEPSEEK_API_KEY",
                    "baseUrl": "https://api.deepseek.com",
                }
            ],
            settings_path=settings_path,
            state_path=state_path,
        )

        provider = gateway.save_provider_config(
            "deepseek",
            {
                "apiKey": "fake-key",
                "baseUrl": f"http://127.0.0.1:{server.server_port}",
                "model": "deepseek-chat",
            },
        )
        assert provider["configured"] is True
        models = gateway.list_provider_models("deepseek")
        assert models["providerId"] == "deepseek"
        assert models["supportsLiveDiscovery"] is False
        assert models["configuredModel"] == "deepseek-chat"
        assert models["models"][0]["id"] == "deepseek-chat"
        stored = read_toml(settings_path)
        assert stored["providers"]["catalog"]["deepseek"]["api_key"] == "fake-key"
        result = gateway.test_provider("deepseek")
        assert result["ok"] is True
        assert result["mode"] == "live"
        assert "连接测试成功" in result["message"]
        print("Provider config smoke test passed.")
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
