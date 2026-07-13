from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config import write_toml
from backend.skill_runtime import SkillRuntime
from backend.shared import settings
from backend.utils import ensure_dir, write_json


class DummyExecution:
    def run_command(self, *args, **kwargs):  # pragma: no cover - smoke only
        raise RuntimeError("DummyExecution.run_command should not be called in skill_boundary_smoke.py")


def make_base_spec() -> dict:
    return {
        "id": "smoke_skill",
        "title": "Smoke Skill",
        "purpose": "Skill boundary smoke test.",
        "route": {
            "description": "Smoke skill route.",
            "labels": ["smoke_skill"],
            "examples": ["smoke"],
        },
        "inputs": {"type": "object", "properties": {"lang": {"type": "string"}}, "required": []},
        "outputs": {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]},
        "permissions": {
            "hostAccess": [],
            "networkAccess": [],
            "pythonDependencyAccess": [],
        },
        "implementation": {
            "kind": "local_module",
            "runtime": "python",
            "entry": "runner/main.py",
            "validation": "tests/validate.py",
            "files": [
                {
                    "path": "runner/main.py",
                    "content": "import json, sys\nfrom pathlib import Path\npayload = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))\nprint(json.dumps({'ok': True, 'payload': payload}))\n",
                },
                {
                    "path": "tests/validate.py",
                    "content": "import json\nfrom pathlib import Path\nreport={'ok':True,'caseCount':1,'cases':[{'id':'smoke','passed':True}]}\n(Path(__file__).resolve().parents[1] / 'validation-report.json').write_text(json.dumps(report), encoding='utf-8')\nprint('validation passed')\n",
                },
            ],
        },
        "configSchema": {"type": "object", "properties": {"lang": {"type": "string"}}, "required": []},
        "sourceKind": "native",
        "status": "published",
    }


def _write_native_skill(root: Path, *, label: str, status: str = "published", network: bool = False) -> None:
    skill_root = root / label
    ensure_dir(skill_root / "implementation" / "runner")
    ensure_dir(skill_root / "implementation" / "tests")
    metadata = {
        "skill": {
            "id": label,
            "title": label,
            "purpose": "native skill smoke",
            "runtime": "python",
            "execution_profile": settings.scene_default_profile,
            "implementation_kind": "local_module",
            "entry": "runner/main.py",
            "validation": "tests/validate.py",
            "source_kind": "native",
            "status": status,
        },
        "route": {
            "description": f"{label} route",
            "labels": [label],
            "examples": [label],
        },
        "inputs": {"type": "object", "properties": {"city": {"type": "string"}}, "required": []},
        "outputs": {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]},
    }
    permissions = {
        "host_access": [],
        "network_access": (
            [
                {
                    "profile": "weather",
                    "hosts": ["api.open-meteo.com", "geocoding-api.open-meteo.com"],
                    "methods": ["GET"],
                    "timeout_seconds": 15,
                    "max_response_bytes": 262144,
                }
            ]
            if network
            else []
        ),
        "python_dependency_access": [],
    }
    write_toml(skill_root / "metadata.toml", metadata)
    write_toml(skill_root / "permissions.toml", permissions)
    write_json(skill_root / "config.schema.json", {"type": "object", "properties": {}, "required": []})
    (skill_root / "implementation" / "runner" / "main.py").write_text(
        "import json, sys\nfrom pathlib import Path\npayload=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))\nprint(json.dumps({'ok': True, 'payload': payload}))\n",
        encoding="utf-8",
    )
    (skill_root / "implementation" / "tests" / "validate.py").write_text(
        "import json\nfrom pathlib import Path\nreport={'ok':True,'caseCount':1,'cases':[{'id':'smoke','passed':True}]}\n(Path(__file__).resolve().parents[1] / 'validation-report.json').write_text(json.dumps(report), encoding='utf-8')\nprint('validation passed')\n",
        encoding="utf-8",
    )


def main() -> None:
    root = ROOT / "debug" / "skill_boundary_smoke"
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True, exist_ok=True)

    runtime = SkillRuntime(
        published_dir=root / "published",
        execution=DummyExecution(),
        data_dir=root / "data",
        scene_runs_dir=root / "scene_runs",
    )
    runtime.init()

    valid_spec = make_base_spec()
    artifact = runtime.build_skill_package(valid_spec, root / "workspace_valid")
    metadata = Path(artifact["metadataPath"]).read_text(encoding="utf-8")
    assert 'id = "smoke_skill"' in metadata
    assert Path(artifact["permissionsPath"]).exists()
    config_schema = json.loads(Path(artifact["configSchemaPath"]).read_text(encoding="utf-8"))
    assert "lang" in config_schema["properties"]
    projected = artifact["projected"]
    assert projected["sourceKind"] == "native"
    assert projected["protocolVersion"] == "native_skill/v1"

    invalid_runtime = make_base_spec()
    invalid_runtime["implementation"]["runtime"] = "node"
    try:
        runtime.build_skill_package(invalid_runtime, root / "workspace_invalid_runtime")
        raise AssertionError("Expected unsupported runtime to fail")
    except ValueError as error:
        assert "Unsupported skill runtime" in str(error)

    invalid_entry = make_base_spec()
    invalid_entry["implementation"]["entry"] = "../runner/main.py"
    try:
        runtime.build_skill_package(invalid_entry, root / "workspace_invalid_entry")
        raise AssertionError("Expected path escape to fail")
    except ValueError as error:
        assert "must stay within implementation/" in str(error)

    valid_published_root = root / "published"
    _write_native_skill(valid_published_root, label="weather_query", network=True)
    _write_native_skill(valid_published_root, label="disabled_weather", status="disabled")
    broken_skill_root = valid_published_root / "broken_skill"
    ensure_dir(broken_skill_root)
    write_toml(
        broken_skill_root / "metadata.toml",
        {"skill": {"id": "broken_skill", "title": "broken", "entry": "runner/main.py", "runtime": "node"}},
    )

    published = runtime.list_published_skills()
    labels = [item["label"] for item in published]
    assert "weather_query" in labels
    assert "disabled_weather" in labels
    assert "broken_skill" not in labels
    weather_skill = next(item for item in published if item["label"] == "weather_query")
    disabled_skill = next(item for item in published if item["label"] == "disabled_weather")
    assert weather_skill["sourceKind"] == "native"
    assert weather_skill["lifecycle"]["published"] is True
    assert weather_skill["permissionProjection"]["networkPolicy"]["allowedHosts"] == ["api.open-meteo.com", "geocoding-api.open-meteo.com"]
    assert disabled_skill["lifecycle"]["sceneVisible"] is False
    assert runtime.resolve_skill("weather_query")
    assert runtime.resolve_skill("disabled_weather") is None
    scene_labels = [item["label"] for item in runtime.available_capabilities()]
    assert "weather_query" in scene_labels
    assert "disabled_weather" not in scene_labels

    print("Skill boundary smoke test passed.")


if __name__ == "__main__":
    main()
