from __future__ import annotations
import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "inputs"
OUTPUTS = ROOT / "outputs"
INPUTS.mkdir(parents=True, exist_ok=True)
OUTPUTS.mkdir(parents=True, exist_ok=True)
(INPUTS / "sample.txt").write_text("hello from generated skill", encoding="utf-8")
(INPUTS / "sample.bin").write_bytes(b"\x00\x01")


def run_case(payload: dict) -> dict:
    input_path = ROOT / "tests" / "runtime_input.json"
    input_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    completed = subprocess.run(
        [sys.executable, "runner/main.py", str(input_path)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(completed.stdout)


def main() -> None:
    cases = [
        {
            "id": "read_existing_text",
            "payload": {
                "__bindings": {
                    "path_input": {
                        "state": "bound",
                        "field": "path",
                        "stagedPath": "/workspace/implementation/inputs/sample.txt",
                        "sourcePath": "C:/Users/Administrator/Desktop/111.txt",
                        "metadata": {"originalName": "111.txt", "originalExtension": ".txt"},
                    }
                }
            },
            "expect_ok": True,
        },
        {
            "id": "needs_binding",
            "payload": {"__bindings": {}},
            "expect_ok": False,
            "expect_code": "needs_binding",
        },
        {
            "id": "missing_file",
            "payload": {
                "__bindings": {
                    "path_input": {
                        "state": "bound",
                        "field": "path",
                        "stagedPath": "/workspace/implementation/inputs/missing.txt",
                        "metadata": {"originalName": "missing.txt", "originalExtension": ".txt"},
                    }
                }
            },
            "expect_ok": False,
            "expect_code": "not_found",
        },
        {
            "id": "unsupported_extension",
            "payload": {
                "__bindings": {
                    "path_input": {
                        "state": "bound",
                        "field": "path",
                        "stagedPath": "/workspace/implementation/inputs/sample.bin",
                        "metadata": {"originalName": "sample.bin", "originalExtension": ".bin"},
                    }
                }
            },
            "expect_ok": False,
            "expect_code": "unsupported_media_type",
        },
    ]
    results = []
    for case in cases:
        result = run_case(case["payload"])
        passed = bool(result.get("ok")) == case["expect_ok"]
        if case["expect_ok"]:
            passed = passed and "content" in result and "hello" in result["content"]
        else:
            passed = passed and result.get("error", {}).get("code") == case["expect_code"]
        results.append({"id": case["id"], "passed": passed, "result": result})

    report = {"ok": all(item["passed"] for item in results), "caseCount": len(results), "cases": results}
    (ROOT / "validation-report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    if not report["ok"]:
        raise SystemExit("validation failed")
    print("validation passed")


if __name__ == "__main__":
    main()
