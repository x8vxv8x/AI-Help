from __future__ import annotations

from fastapi import Depends

from ...management import ManagementQueryService
from ...runtime import ServiceContainer, get_container


def container_dep() -> ServiceContainer:
    return get_container()


def management_dep(container: ServiceContainer = Depends(container_dep)) -> ManagementQueryService:
    return container.management


def scene_dep(container: ServiceContainer = Depends(container_dep)):
    return container.scene_conversations


