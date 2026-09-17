"""Mock 适配器：仅用于验证评测框架闭环，**不是真实记忆系统**。

必须保留以下声明：

- 本适配器用“内存字典 + 词元重叠（Jaccard）打分”实现，属于玩具实现，
  没有任何向量库、图结构、LLM 抽取或事实更新机制；
- 它不代表 Mem0 / Letta / Zep( Graphiti ) / A-MEM / Cognee / MemOS 等
  任何真实项目的能力与行为；
- 它产生的延迟、存储、召回数字**只能**当作评测管线自身的基线，
  不得与任何真实记忆系统的结果并列比较，也不得写进对外报告的项目对比表。
"""

from __future__ import annotations

import json
import re
import time

from .base import MemoryAdapter

#: 匹配 ASCII 单词 / 数字，或单个中日韩统一表意文字。
_TOKEN_RE = re.compile(r"[a-z0-9]+|[\u4e00-\u9fff]")

_CJK_RANGE = ("\u4e00", "\u9fff")


def _ngrams(chars: list[str]) -> list[str]:
    """中文按 bigram 切分；单字场景退化为 unigram。"""
    if len(chars) == 1:
        return list(chars)
    return ["".join(chars[i : i + 2]) for i in range(len(chars) - 1)]


def tokenize(text: str) -> list[str]:
    """朴素分词：英文/数字按单词，中文按连续汉字段切 bigram。

    说明：这是为闭环验证服务的玩具分词，不是生产级 tokenizer。
    """
    tokens: list[str] = []
    cjk_buffer: list[str] = []

    def flush() -> None:
        if cjk_buffer:
            tokens.extend(_ngrams(cjk_buffer))
            cjk_buffer.clear()

    for raw in _TOKEN_RE.findall((text or "").lower()):
        if len(raw) == 1 and _CJK_RANGE[0] <= raw <= _CJK_RANGE[1]:
            cjk_buffer.append(raw)
        else:
            flush()
            tokens.append(raw)
    flush()
    return tokens


def _jaccard(query_tokens: list[str], doc_tokens: list[str]) -> float:
    a, b = set(query_tokens), set(doc_tokens)
    if not a or not b:
        return 0.0
    inter = len(a & b)
    if inter == 0:
        return 0.0
    return inter / len(a | b)


class MockAdapter(MemoryAdapter):
    """玩具级内存记忆实现，只用于跑通“写入 → 检索 → 打分 → 落盘”闭环。"""

    name = "mock"
    version = "1.0.0"
    deployment_mode = "in_process"

    # 这是本项目自己实现的玩具适配器，能力状态可以明确登记，
    # 但登记的是 mock 自身，不代表任何真实项目。
    capabilities = {
        "add": "supported",
        "search": "supported",
        "update": "supported",
        "delete": "supported",
        "clear": "supported",
        "storage_metrics": "supported",
        "time_awareness": "not_supported",
        "conflict_handling": "not_supported",
        "multi_hop": "not_supported",
        "offline_run": "supported",
        "cloud_edge_sync": "not_supported",
    }

    def __init__(self, min_score: float = 0.0) -> None:
        #: 低于该分数视为未命中并被过滤（0 表示只要无重叠就不返回）。
        self.min_score = min_score
        self._store: dict[str, list[dict]] = {}
        self._counter: dict[str, int] = {}

    # ------------------------------------------------------------------ 核心接口
    def add(self, user_id: str, messages: list[dict]) -> dict:
        if not isinstance(messages, list) or not messages:
            raise ValueError("messages 不能为空")

        contents = [str(m.get("content", "")) for m in messages]
        content = "\n".join(c for c in contents if c)
        if not content:
            raise ValueError("messages 中没有可用 content")

        index = self._counter.get(user_id, 0)
        self._counter[user_id] = index + 1
        memory_id = f"mock-{user_id}-{index:04d}"

        record = {
            "memory_id": memory_id,
            "user_id": user_id,
            "content": content,
            "tokens": tokenize(content),
            "created_at": time.time(),
        }
        self._store.setdefault(user_id, []).append(record)
        return {"memory_id": memory_id, "user_id": user_id, "content": content}

    def search(self, user_id: str, query: str, top_k: int = 5) -> list[dict]:
        if top_k <= 0:
            raise ValueError("top_k 必须为正整数")
        q_tokens = tokenize(query)
        scored: list[dict] = []
        for record in self._store.get(user_id, []):
            score = _jaccard(q_tokens, record["tokens"])
            if score <= self.min_score:
                continue  # 无重叠即视为未命中，直接不返回
            scored.append(
                {
                    "memory_id": record["memory_id"],
                    "content": record["content"],
                    "score": score,
                }
            )
        # 排序键附加 memory_id，保证同分时顺序确定（可复现）。
        scored.sort(key=lambda item: (-item["score"], item["memory_id"]))
        return scored[:top_k]

    def update(self, memory_id: str, content: str) -> dict:
        for records in self._store.values():
            for record in records:
                if record["memory_id"] == memory_id:
                    record["content"] = content
                    record["tokens"] = tokenize(content)
                    return {"memory_id": memory_id, "ok": True, "detail": "updated"}
        return {"memory_id": memory_id, "ok": False, "detail": "not_found"}

    def delete(self, memory_id: str) -> dict:
        for user_id, records in self._store.items():
            for i, record in enumerate(records):
                if record["memory_id"] == memory_id:
                    records.pop(i)
                    return {"memory_id": memory_id, "ok": True, "detail": "deleted"}
        return {"memory_id": memory_id, "ok": False, "detail": "not_found"}

    def clear(self, user_id: str) -> None:
        self._store.pop(user_id, None)
        self._counter.pop(user_id, None)

    def storage_size_bytes(self) -> int | None:
        """把当前存储内容序列化为 UTF-8 JSON 后的字节数（可复现的口径）。"""
        payload = [
            {"memory_id": r["memory_id"], "user_id": r["user_id"], "content": r["content"]}
            for records in self._store.values()
            for r in records
        ]
        return len(json.dumps(payload, ensure_ascii=False).encode("utf-8"))

    def memory_count(self) -> int:
        return sum(len(records) for records in self._store.values())
