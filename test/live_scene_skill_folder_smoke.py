from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.core import build_capability_registry
from backend.sandbox import SandboxManager
from backend.skill_runtime import SkillRuntime


def prepare_sandbox(sandbox) -> None:
    sandbox.endpoint = "http://127.0.0.1:8114"
    sandbox.access_token = "test-token"
    sandbox._refresh_profiles = lambda: sandbox._available_profiles.update(  # type: ignore[attr-defined]
        {
            spec.id: {
                "capabilities": list(spec.neo_capabilities),
                "resources": None,
                "idle_timeout": None,
                "image": None,
                "containers": None,
            }
            for spec in sandbox.profiles.list_specs()
        }
    )
    sandbox.run_command = lambda profile_id, workspace_path, command, cwd=None, env=None, timeout=30, mounts=None: _run_local_command(  # type: ignore[method-assign]
        profile_id,
        workspace_path,
        command,
        cwd=cwd,
        env=env,
        timeout=timeout,
    )


def _run_local_command(profile_id, workspace_path, command, *, cwd=None, env=None, timeout=30):
    completed = subprocess.run(
        command,
        cwd=str(cwd or workspace_path),
        env=env,
        timeout=timeout,
        capture_output=True,
        text=True,
    )
    return {
        "ok": completed.returncode == 0,
        "returncode": completed.returncode,
        "stdout": completed.stdout.strip(),
        "stderr": completed.stderr.strip(),
        "driver": "local-test",
        "command": " ".join(command),
        "sandboxId": "local-test",
        "profileId": profile_id,
        "warnings": [],
    }


def main() -> None:
    root = ROOT / "debug" / "live_scene_skill_folder_smoke"
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True, exist_ok=True)

    sandbox = SandboxManager(root / "workspaces")
    prepare_sandbox(sandbox)
    skill_runtime = SkillRuntime(
        ROOT / "skills",
        sandbox=sandbox,
        data_dir=root / "data",
        scene_runs_dir=root / "scene_skill_runs",
    )

    sandbox.init()
    skill_runtime.init()

    published_labels = [item["label"] for item in skill_runtime.list_published_skills()]
    assert "local_text_file_read" in published_labels
    resolved = skill_runtime.resolve_skill("local_text_file_read")
    assert resolved
    assert resolved["sourceKind"] == "native"
    assert resolved["lifecycle"]["sceneVisible"] is True
    available_labels = [item["label"] for item in skill_runtime.available_capabilities()]
    assert "local_text_file_read" in available_labels
    capability_registry = build_capability_registry(skill_runtime)
    public_capabilities = capability_registry.list_public()
    local_text_entry = next(item for item in public_capabilities if item["label"] == "local_text_file_read")
    assert local_text_entry["sourceType"] == "native_skill"
    assert local_text_entry["sourceKind"] == "native"

    sample_file = root / "sample.txt"
    sample_file.write_text("text111", encoding="utf-8")
    execution = skill_runtime.execute_skill("local_text_file_read", {"path": str(sample_file)})
    assert execution["ok"] is False
    assert execution["state"] == "needs_approval"
    assert execution["error"]["code"] == "host_file_approval_required"
    print("Live scene skill folder smoke test passed.")


if __name__ == "__main__":
    main()
