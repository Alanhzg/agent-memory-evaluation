"""统一记忆接口抽象（见开发方针 §4.2）。

设计约束：
- 不同记忆系统的架构与调用方式差异很大，本接口只做“最小公共抽象”，
  不强制所有项目实现全部方法；
- 任何不支持的能力都必须显式标记为 not_supported / unverified，
  不得为了套用统一接口而虚构项目能力；
- 返回结构统一，便于上层评测代码复用，但不得据此暗示各项目内部机制相同。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Literal

#: 能力状态取值。未实际验证过的能力一律记 unverified，不得写 supported。
CapabilityState = Literal["supported", "not_supported", "unverified"]

#: 需要登记状态的能力项。
CAPABILITY_NAMES = (
    "add",
    "search",
    "update",
    "delete",
    "clear",
    "storage_metrics",
    "time_awareness",       # 是否支持时间信息 / 时效
    "conflict_handling",    # 是否处理冲突事实
    "multi_hop",            # 是否支持多跳关系推理
    "offline_run",          # 是否支持离线运行
    "cloud_edge_sync",      # 是否支持云边同步
)


class MemoryAdapter(ABC):
    """所有记忆系统适配器的基类。

    返回结构约定：
    - add()    -> {"memory_id": str, ...}
                  未真正写入时必须显式失败，不得返回伪造的 memory_id；
    - search() -> [{"memory_id": str, "content": str, "score": float | None}, ...]
                  按相关性降序，未命中时返回空列表；
    - update() -> {"memory_id": str, "ok": bool, "detail": str}
    - delete() -> {"memory_id": str, "ok": bool, "detail": str}
    """

    #: 项目名称，写入实验结果，禁止填写与实际不符的名称。
    name: str = "unnamed"

    #: 项目版本或 commit，未确认时保持 unknown。
    version: str = "unknown"

    #: 部署方式：cloud_api / local / self_hosted，未确认时保持 unknown。
    deployment_mode: str = "unknown"

    #: 能力登记表，子类应显式覆盖，逐项给出真实状态。
    capabilities: dict[str, CapabilityState] = {
        item: "unverified" for item in CAPABILITY_NAMES
    }

    def describe(self) -> dict[str, Any]:
        """返回适配器的自述信息，用于写入实验结果。"""
        return {
            "name": self.name,
            "version": self.version,
            "deployment_mode": self.deployment_mode,
            "capabilities": dict(self.capabilities),
        }

    # ------------------------------------------------------------------ 核心接口
    @abstractmethod
    def add(self, user_id: str, messages: list[dict]) -> dict:
        """写入一段对话/事实到指定用户的记忆空间。"""

    @abstractmethod
    def search(self, user_id: str, query: str, top_k: int = 5) -> list[dict]:
        """在指定用户的记忆空间中检索，返回按相关性降序的结果列表。"""

    # ------------------------------------------------------- 可选接口（按能力实现）
    def update(self, memory_id: str, content: str) -> dict:
        """更新一条记忆。未实现时由子类覆盖，并登记 capabilities['update']。"""
        raise NotImplementedError(f"{self.name} 的适配器未实现 update()")

    def delete(self, memory_id: str) -> dict:
        """删除一条记忆。未实现时由子类覆盖，并登记 capabilities['delete']。"""
        raise NotImplementedError(f"{self.name} 的适配器未实现 delete()")

    def clear(self, user_id: str) -> None:
        """清空某个用户的全部记忆（评测前重置用）。"""
        raise NotImplementedError(f"{self.name} 的适配器未实现 clear()")

    def storage_size_bytes(self) -> int | None:
        """返回适配器可测量的存储占用；无法测量时返回 None（不要用 0 冒充）。"""
        return None
