from __future__ import annotations

import json
import sys
from pathlib import Path


ALLOWED_EXTENSIONS = {".txt", ".text", ".md", ".json", ".csv", ".log"}


def error(code: str, message: str, path: str | None = None) -> dict:
    payload = {"ok": False, "error": {"code": code, "message": message}}
    if path is not None:
        payload["path"] = path
    return payload


def load_payload() -> dict:
    if len(sys.argv) < 2:
        print(json.dumps(error("invalid_input", "Missing runtime input path."), ensure_ascii=False))
        raise SystemExit(1)
    return json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))


def resolve_bound_file(payload: dict) -> dict:
    bindings = payload.get("__bindings") or {}
    binding = next((item for item in bindings.values() if isinstance(item, dict) and item.get("field") == "path"), None)
    if not binding or binding.get("state") != "bound":
        return error("needs_binding", "path 尚未绑定到允许目录中的宿主机文件。")
    path = str(binding.get("stagedPath") or binding.get("path") or "").strip()
    if not path:
        return error("invalid_binding", "绑定记录缺少 stagedPath。")
    return {"ok": True, "binding": binding, "path": path}


def main() -> None:
    payload = load_payload()
    binding_result = resolve_bound_file(payload)
    if not binding_result.get("ok"):
        print(json.dumps(binding_result, ensure_ascii=False))
        return

    target = Path(binding_result["path"]).expanduser()
    binding = binding_result["binding"]
    metadata = binding.get("metadata") or {}
    original_name = str(metadata.get("originalName") or target.name).strip()
    original_extension = str(metadata.get("originalExtension") or Path(original_name).suffix).lower()

    if not str(target).startswith("/workspace/implementation/inputs/"):
        print(json.dumps(error("path_not_allowed", "Bound artifact must live under /workspace/implementation/inputs.", str(target)), ensure_ascii=False))
        return
    if not target.exists():
        print(json.dumps(error("not_found", "Bound artifact does not exist.", str(target)), ensure_ascii=False))
        return
    if not target.is_file():
        print(json.dumps(error("not_a_file", "Bound artifact is not a file.", str(target)), ensure_ascii=False))
        return
    if original_extension not in ALLOWED_EXTENSIONS:
        print(json.dumps(error("unsupported_media_type", "Only plain text-like files are supported.", original_name), ensure_ascii=False))
        return

    encoding = str(payload.get("encoding") or "utf-8").strip() or "utf-8"
    try:
        content = target.read_text(encoding=encoding)
    except UnicodeDecodeError:
        print(json.dumps(error("decode_error", "File could not be decoded with the requested encoding.", str(target)), ensure_ascii=False))
        return

    result = {
        "ok": True,
        "path": str(target),
        "sourcePath": binding.get("sourcePath"),
        "originalName": original_name,
        "encoding": encoding,
        "bytes": len(content.encode(encoding)),
        "content": content,
    }
    output_path = Path("/workspace/implementation/outputs/result.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
