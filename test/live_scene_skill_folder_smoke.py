from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.core import build_capability_registry
from backend.local_execution import LocalExecutionService
from backend.skill_runtime import SkillRuntime


def main() -> None:
    root = ROOT / "debug" / "live_scene_skill_folder_smoke"
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True, exist_ok=True)

    execution = LocalExecutionService(root / "workspaces")
    skill_runtime = SkillRuntime(
        ROOT / "skills",
        execution=execution,
        data_dir=root / "data",
        scene_runs_dir=root / "scene_skill_runs",
    )

    execution.init()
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
