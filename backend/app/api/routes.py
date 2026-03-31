from __future__ import annotations

from fastapi import APIRouter

from .route_groups import (
    build_approval_router,
    build_control_router,
    build_intel_router,
    build_run_router,
    build_scene_router,
    build_system_router,
    build_task_router,
)

router = APIRouter(prefix="/api")
router.include_router(build_system_router())
router.include_router(build_control_router())
router.include_router(build_task_router())
router.include_router(build_intel_router())
router.include_router(build_run_router())
router.include_router(build_approval_router())
router.include_router(build_scene_router())
