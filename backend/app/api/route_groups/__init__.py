from .approval import build_approval_router
from .control import build_control_router
from .intel import build_intel_router
from .run import build_run_router
from .scene import build_scene_router
from .system import build_system_router
from .task import build_task_router

__all__ = [
    "build_approval_router",
    "build_control_router",
    "build_intel_router",
    "build_run_router",
    "build_scene_router",
    "build_system_router",
    "build_task_router",
]
