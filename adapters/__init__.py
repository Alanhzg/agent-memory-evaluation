"""适配器包：把各记忆系统特有的接口转换为统一接口（见开发方针 §4.2）。"""

from __future__ import annotations

from .base import MemoryAdapter

__all__ = ["MemoryAdapter", "get_adapter"]


def get_adapter(name: str, **kwargs) -> MemoryAdapter:
    """按名称构造适配器实例。

    目前只注册了 mock 适配器。接入真实项目（Mem0 / Letta / Zep ...）时，
    在此处注册并保持“一个项目一个模块”，不要复用其他项目的适配器逻辑。
    """
    key = name.strip().lower()
    if key == "mock":
        from .mock_adapter import MockAdapter

        return MockAdapter(**kwargs)
    raise ValueError(
        f"未知适配器: {name!r}。当前仅支持 'mock'（真实项目适配器尚未接入）。"
    )
