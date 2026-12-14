# blocks/__init__.py
from .base import BaseBlock

_REGISTRY: dict[str, BaseBlock] = {}


def register(block: BaseBlock) -> None:
    _REGISTRY[block.meta.id] = block


def get_enabled_blocks(config: dict) -> list[BaseBlock]:
    blocks = [
        b
        for b in _REGISTRY.values()
        if config.get(f"block_{b.meta.id}_enabled", b.meta.default_enabled)
    ]
    return sorted(blocks, key=lambda b: b.meta.order)


def list_blocks() -> list[BaseBlock]:
    return list(_REGISTRY.values())


# 自动导入所有板块模块，触发 register()
from . import (
    bili_hot,  # noqa: F401
    festival,  # noqa: F401
    hitokoto,  # noqa: F401
    it_news,  # noqa: F401
    six_news,  # noqa: F401
)
