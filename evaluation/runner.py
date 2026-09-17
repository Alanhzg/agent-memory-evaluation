"""实验执行器：跑通「数据集 → 写入 → 检索 → 指标 → 结果落盘」闭环。

记录规范见开发方针 §7：除平均分之外，必须保留单条样本结果与运行元信息，
并显式区分“已测量”“不适用”“未实现”，不得用 0 或编造值填充空缺字段。
"""

from __future__ import annotations

import json
import os
import platform
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

from adapters import get_adapter
from . import metrics

#: 仓库根目录（本文件位于 evaluation/ 下）。
ROOT = Path(__file__).resolve().parent.parent


# --------------------------------------------------------------------- 工具函数


def _load_jsonl(path: Path) -> list[dict]:
    records: list[dict] = []
    with path.open("r", encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, start=1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path} 第 {lineno} 行不是合法 JSON: {exc}") from exc
    return records


def _total_ram_bytes() -> int | None:
    """Windows 下取物理内存总量；其他平台或失败时返回 None。"""
    if platform.system() != "Windows":
        return None
    try:
        import ctypes

        class MemoryStatusEx(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        status = MemoryStatusEx()
        status.dwLength = ctypes.sizeof(MemoryStatusEx)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return int(status.ullTotalPhys)
    except Exception:
        return None
    return None


def _hardware_info() -> dict:
    return {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "cpu_count_logical": os.cpu_count(),
        "total_ram_bytes": _total_ram_bytes(),
        "gpu": None,          # 未采集，标记为未测量，不要填 0
        "python_version": sys.version.split()[0],
    }


def _ms(seconds: float) -> float:
    return seconds * 1000.0


# ------------------------------------------------------------------- 数据集加载


def load_dataset(dataset_dir: Path) -> tuple[list[dict], list[dict], dict]:
    """读取 memories.jsonl / queries.jsonl，并回填 meta.json（若存在）。"""
    memories = _load_jsonl(dataset_dir / "memories.jsonl")
    queries = _load_jsonl(dataset_dir / "queries.jsonl")
    meta_path = dataset_dir / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}

    for mem in memories:
        if not mem.get("memory_id") or not mem.get("user_id") or not mem.get("messages"):
            raise ValueError(f"memories.jsonl 记录缺字段: {mem}")
    for q in queries:
        if not q.get("query_id") or not q.get("user_id") or not q.get("query"):
            raise ValueError(f"queries.jsonl 记录缺字段: {q}")
        if not q.get("expected_memory_ids"):
            raise ValueError(f"查询 {q['query_id']} 缺少 expected_memory_ids")
    return memories, queries, meta


# --------------------------------------------------------------------- 实验主体


def run_experiment(
    adapter,
    memories: list[dict],
    queries: list[dict],
    *,
    top_k: int = 5,
    warmup_runs: int = 3,
    repeats: int = 10,
    dataset_meta: dict | None = None,
    extra_notes: list[str] | None = None,
) -> dict:
    """执行一次完整实验，返回结构化结果字典（不落盘）。"""
    errors: list[dict] = []
    notes: list[str] = list(extra_notes or [])

    adapter.clear("__warmup__")
    for i in range(max(0, warmup_runs)):
        adapter.add("__warmup__", [{"role": "user", "content": f"预热样本 {i} warmup"}])
        adapter.search("__warmup__", "预热样本 warmup", top_k=top_k)
    adapter.clear("__warmup__")

    # ------------------------------------------------------------------ 写入
    write_latencies: list[float] = []
    write_ops: list[dict] = []
    dataset_id_to_adapter_id: dict[str, str] = {}

    for mem in memories:
        started = time.perf_counter()
        try:
            result = adapter.add(mem["user_id"], mem["messages"])
            elapsed = time.perf_counter() - started
            write_latencies.append(_ms(elapsed))
            adapter_id = result.get("memory_id")
            if not adapter_id:
                raise RuntimeError("add() 未返回 memory_id")
            dataset_id_to_adapter_id[mem["memory_id"]] = adapter_id
            write_ops.append(
                {
                    "dataset_memory_id": mem["memory_id"],
                    "adapter_memory_id": adapter_id,
                    "user_id": mem["user_id"],
                    "latency_ms": _ms(elapsed),
                }
            )
        except Exception as exc:  # 保留原始错误信息（方针 §10-10）
            errors.append(
                {
                    "stage": "add",
                    "dataset_memory_id": mem["memory_id"],
                    "error": f"{type(exc).__name__}: {exc}",
                    "traceback": traceback.format_exc(),
                }
            )

    # ------------------------------------------------------------------ 检索
    search_latencies: list[float] = []
    samples: list[dict] = []
    failed_samples: list[dict] = []

    for q in queries:
        gold_adapter_ids = [
            dataset_id_to_adapter_id[mid]
            for mid in q["expected_memory_ids"]
            if mid in dataset_id_to_adapter_id
        ]
        missing_gold = [mid for mid in q["expected_memory_ids"] if mid not in dataset_id_to_adapter_id]

        run_latencies: list[float] = []
        retrieved: list[dict] = []
        query_error = None
        for run_index in range(max(1, repeats)):
            started = time.perf_counter()
            try:
                retrieved = adapter.search(q["user_id"], q["query"], top_k=top_k)
            except Exception as exc:
                query_error = f"{type(exc).__name__}: {exc}"
                errors.append(
                    {
                        "stage": "search",
                        "query_id": q["query_id"],
                        "run_index": run_index,
                        "error": query_error,
                        "traceback": traceback.format_exc(),
                    }
                )
                break
            run_latencies.append(_ms(time.perf_counter() - started))

        search_latencies.extend(run_latencies)
        retrieved_ids = [item["memory_id"] for item in retrieved]
        scores = metrics.retrieval_metrics(retrieved_ids, gold_adapter_ids, top_k)

        sample = {
            "query_id": q["query_id"],
            "user_id": q["user_id"],
            "query": q["query"],
            "top_k": top_k,
            # K 取值口径：@K 一律按配置的 top_k 记录；K 变化需另存一次实验结果。
            "expected_memory_ids": q["expected_memory_ids"],
            "expected_adapter_ids": gold_adapter_ids,
            "retrieved_count": len(retrieved),
            "retrieved": [
                {
                    "memory_id": item["memory_id"],
                    "score": item.get("score"),
                    "is_gold": item["memory_id"] in set(gold_adapter_ids),
                    "content_preview": (item.get("content") or "")[:120],
                }
                for item in retrieved
            ],
            "latency_ms_runs": run_latencies,
            "latency_ms_p50": metrics.percentile(run_latencies, 50),
            "error": query_error,
            **scores,
        }
        if missing_gold:
            sample["missing_gold_dataset_ids"] = missing_gold
        samples.append(sample)
        if scores["hit"] < 1.0:
            failed_samples.append(
                {
                    "query_id": q["query_id"],
                    "reason": "前 top_k 条未命中任何正确记忆",
                    "expected_memory_ids": q["expected_memory_ids"],
                    "retrieved_ids": retrieved_ids,
                }
            )

    write_summary = metrics.latency_summary(write_latencies)
    search_summary = metrics.latency_summary(search_latencies)

    storage_size = None
    if adapter.describe()["capabilities"].get("storage_metrics") == "supported":
        storage_size = adapter.storage_size_bytes()

    write_count = len(write_ops)
    result = {
        "experiment_name": None,  # 由调用方补齐
        "experiment_time": datetime.now().astimezone().isoformat(timespec="seconds"),
        "run_command": None,      # 由调用方补齐
        "config_file": None,      # 由调用方补齐

        # --- 项目与部署（方针 §5）---
        "project_name": adapter.name,
        "project_version": adapter.version,
        "deployment_mode": adapter.deployment_mode,

        # --- 数据集 ---
        "dataset_name": (dataset_meta or {}).get("dataset_name"),
        "dataset_version": (dataset_meta or {}).get("dataset_version"),

        # --- 尚未确定的实验变量：保持 null，不填写推断值 ---
        "llm_model": None,
        "embedding_model": None,
        "temperature": None,
        "prompt_version": None,
        "seed": None,
        "concurrency": 1,

        # --- 规模 ---
        "top_k": top_k,
        "warmup_runs": warmup_runs,
        "repeats": repeats,
        "write_count": write_count,
        "query_count": len(queries),

        # --- 记忆质量指标（方针 §6.1，端到端指标未实现）---
        "hit_rate_at_k": metrics.mean(s["hit"] for s in samples),
        "recall_at_k": metrics.mean(s["recall_at_k"] for s in samples),
        "precision_at_k": metrics.mean(s["precision_at_k"] for s in samples),
        "mrr": metrics.mean(s["mrr"] for s in samples),
        "answer_accuracy": None,   # 端到端指标未实现
        "f1": None,                # 端到端指标未实现
        "nDCG": None,              # 未实现
        "llm_judge_score": None,   # 未实现

        # --- 工程性能指标（方针 §6.2）---
        "write_latency_p50": write_summary["p50"],
        "write_latency_p95": write_summary["p95"],
        "write_latency_p99": write_summary["p99"],
        "write_latency_mean": write_summary["mean"],
        "write_latency_stdev": write_summary["stdev"],
        "search_latency_p50": search_summary["p50"],
        "search_latency_p95": search_summary["p95"],
        "search_latency_p99": search_summary["p99"],
        "search_latency_mean": search_summary["mean"],
        "search_latency_stdev": search_summary["stdev"],
        "storage_size": storage_size,
        "token_usage": None,       # mock 适配器无 LLM 调用，不适用
        "estimated_cost": None,    # 同上，不适用
        "hardware": _hardware_info(),

        # --- 附信息（方针 §7 要求）---
        "notes": notes,
        "capabilities": adapter.describe()["capabilities"],
        "measurement_conventions": {
            "latency_unit": "ms",
            "latency_source": "time.perf_counter() 壁钟时间，含调用开销",
            "warmup": f"正式测量前对独立用户 __warmup__ 执行 {warmup_runs} 轮写入+检索后清空",
            "percentile_method": "线性插值（与 numpy.percentile 默认口径一致）",
            "precision_at_k_denominator": "固定为配置的 top_k",
            "search_repeats": repeats,
        },
        "write_operations": write_ops,
        "samples": samples,
        "failed_samples": failed_samples,
        "errors": errors,
        "error_log": "无" if not errors else f"见 errors 字段（{len(errors)} 条）",
        "version_info": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "adapter": adapter.describe(),
        },
    }
    return result


# ------------------------------------------------------------------- 配置驱动入口


def run_from_config(config_path: str | Path) -> Path:
    """按配置文件执行一次实验并落盘，返回结果文件路径。"""
    config_path = Path(config_path)
    if not config_path.is_absolute():
        config_path = (ROOT / config_path).resolve()
    config = json.loads(config_path.read_text(encoding="utf-8"))

    dataset_dir = Path(config["dataset_dir"])
    if not dataset_dir.is_absolute():
        dataset_dir = (ROOT / dataset_dir).resolve()

    memories, queries, dataset_meta = load_dataset(dataset_dir)
    dataset_meta.setdefault("dataset_name", config.get("dataset_name", dataset_dir.name))
    dataset_meta.setdefault("dataset_version", config.get("dataset_version"))
    dataset_meta.setdefault("source", "self_authored")
    dataset_meta["dataset_dir"] = str(dataset_dir)

    adapter = get_adapter(config.get("adapter", "mock"))

    result = run_experiment(
        adapter,
        memories,
        queries,
        top_k=int(config.get("top_k", 5)),
        warmup_runs=int(config.get("warmup_runs", 3)),
        repeats=int(config.get("repeats", 10)),
        dataset_meta=dataset_meta,
        extra_notes=list(config.get("notes_list", [])),
    )

    result["experiment_name"] = config.get("experiment_name", "unnamed_experiment")
    result["config_file"] = str(config_path)
    result["config_snapshot"] = config
    result["seed"] = config.get("seed")
    result["run_command"] = config.get(
        "run_command", f"python main.py --config {config_path}"
    )
    result["notes"] = [config.get("notes")] + result["notes"] if config.get("notes") else result["notes"]

    results_dir = Path(config.get("results_dir", "results"))
    if not results_dir.is_absolute():
        results_dir = (ROOT / results_dir).resolve()
    results_dir.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out_path = results_dir / f"{result['experiment_name']}_{stamp}.json"
    out_path.write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return out_path
