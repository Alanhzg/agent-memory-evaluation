"""最小检索指标与延迟分位数（见开发方针 §6.1、§6.2）。

范围说明：当前只实现纯检索类指标 + 延迟分位数。
端到端指标（Answer Accuracy / F1 / LLM Judge）、冲突与时效类指标尚未实现，
对应字段在实验结果中应为 null，不得用 0 占位。
"""

from __future__ import annotations

import math
from typing import Iterable, Sequence

# --------------------------------------------------------------------- 指标


def hit_rate_at_k(retrieved_ids: Sequence[str], gold_ids: Iterable[str], k: int) -> float:
    """前 K 条里是否至少命中一个正确记忆（0/1）。"""
    gold = set(gold_ids)
    return 1.0 if gold & set(list(retrieved_ids)[:k]) else 0.0


def recall_at_k(retrieved_ids: Sequence[str], gold_ids: Iterable[str], k: int) -> float | None:
    """前 K 条覆盖了多少比例的正确记忆。"""
    gold = set(gold_ids)
    if not gold:
        return None
    return len(gold & set(list(retrieved_ids)[:k])) / len(gold)


def precision_at_k(retrieved_ids: Sequence[str], gold_ids: Iterable[str], k: int) -> float | None:
    """前 K 条中有多少比例是正确记忆。

    口径：分母固定为配置的 top_k（返回条数不足时，空缺位视为不相关），
    便于跨系统比较；实际返回条数另行记录在单条样本结果中。
    """
    if k <= 0:
        return None
    gold = set(gold_ids)
    return len(gold & set(list(retrieved_ids)[:k])) / k


def mrr(retrieved_ids: Sequence[str], gold_ids: Iterable[str]) -> float:
    """正确记忆在排序中位置的倒数（取第一个命中）。"""
    gold = set(gold_ids)
    for rank, memory_id in enumerate(retrieved_ids, start=1):
        if memory_id in gold:
            return 1.0 / rank
    return 0.0


def retrieval_metrics(retrieved_ids: Sequence[str], gold_ids: Iterable[str], k: int) -> dict:
    """单条查询的全部检索指标。"""
    return {
        "hit": hit_rate_at_k(retrieved_ids, gold_ids, k),
        "recall_at_k": recall_at_k(retrieved_ids, gold_ids, k),
        "precision_at_k": precision_at_k(retrieved_ids, gold_ids, k),
        "mrr": mrr(retrieved_ids, gold_ids),
    }


def mean(values: Iterable[float | None]) -> float | None:
    """对已定义的值求均值；全部为 None 时返回 None（不要用 0 冒充）。"""
    defined = [v for v in values if v is not None]
    if not defined:
        return None
    return sum(defined) / len(defined)


# ------------------------------------------------------------------- 延迟统计


def percentile(values: Sequence[float], p: float) -> float | None:
    """线性插值百分位（与 numpy.percentile 默认口径一致），p 取值 0-100。

    注意：百分位有多种口径，跨系统比较时必须确认使用同一种；
    本框架统一采用本函数口径，并在实验结果中记录该约定。
    """
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * (p / 100.0)
    lo, hi = math.floor(rank), math.ceil(rank)
    if lo == hi:
        return ordered[int(rank)]
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (rank - lo)


def latency_summary(values: Sequence[float]) -> dict:
    """写入/检索延迟的分位数与离散程度，单位毫秒。"""
    if not values:
        return {
            "count": 0,
            "p50": None,
            "p95": None,
            "p99": None,
            "mean": None,
            "stdev": None,
            "min": None,
            "max": None,
        }
    n = len(values)
    avg = sum(values) / n
    var = sum((v - avg) ** 2 for v in values) / n  # 总体方差，样本量小不校正
    return {
        "count": n,
        "p50": percentile(values, 50),
        "p95": percentile(values, 95),
        "p99": percentile(values, 99),
        "mean": avg,
        "stdev": math.sqrt(var),
        "min": min(values),
        "max": max(values),
    }
