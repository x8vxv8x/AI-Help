from __future__ import annotations

from typing import Any

from .execution_external_handlers import ExternalCapabilityHandlers
from .execution_host_handlers import HostCapabilityHandlers
from .execution_platform_handlers import PlatformCapabilityHandlers
from .execution_scene_handlers import SceneCapabilityHandlers


def build_capability_handlers(owner: Any) -> dict[str, Any]:
    scene = SceneCapabilityHandlers(owner)
    external = ExternalCapabilityHandlers(owner)
    host = HostCapabilityHandlers(owner)
    platform = PlatformCapabilityHandlers(owner)
    return {
        "scene_skill_catalog": scene.scene_skill_catalog,
        "scene_context_snapshot": scene.scene_context_snapshot,
        "scene_task_snapshot": scene.scene_task_snapshot,
        "scene_approval_snapshot": scene.scene_approval_snapshot,
        "scene_intel_snapshot": scene.scene_intel_snapshot,
        "memory_recall": scene.memory_recall,
        "memory_write": scene.memory_write,
        "weather_query": external.weather_query,
        "http_fetch": external.http_fetch,
        "web_search": external.web_search,
        "file_read_text": host.file_read_text,
        "file_write_text": host.file_write_text,
        "directory_list": host.directory_list,
        "file_stat": host.file_stat,
        "browser_exec": external.browser_exec,
        "scene.skill.execute": scene.scene_skill_execute,
        "workspace.create": platform.workspace_create,
        "local_execution.inspect_python_runtime": platform.local_execution_inspect_python_runtime,
        "local_execution.write_experiment_note": platform.local_execution_write_experiment_note,
        "local_execution.write_skill_review": platform.local_execution_write_skill_review,
        "skill.build_package": platform.skill_build_package,
        "skill.test_package": platform.skill_test_package,
        "skill.publish_generated": platform.skill_publish_generated,
    }
