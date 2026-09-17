# results/ - 实验结果

当前状态：**已有 1 份 mock 闭环结果（`mock_smoke_20260917-113435.json`），仅为管线验证，
不是任何记忆系统的评测结论。**

命名规则：`<experiment_name>_<YYYYmmdd-HHMMSS>.json`，与 `configs/` 中的配置文件一一对应。

按开发方针 §7，每次实验保存结构化结果（JSON 或 CSV），至少包含：

``` text
project_name / project_version / deployment_mode
dataset_name / dataset_version
llm_model / embedding_model / top_k / temperature / prompt_version
write_count / query_count
answer_accuracy / f1 / recall_at_k / precision_at_k / mrr
write_latency_p50 / write_latency_p95
search_latency_p50 / search_latency_p95
storage_size / token_usage / estimated_cost
hardware / notes
```

每个结果必须附带：实验时间、运行命令或配置文件、错误日志、失败样本、版本信息、额外说明。

除最终平均分之外，必须保留单条样本结果，便于后续分析错误原因。

约束：不得在此目录写入任何未实际运行得出的、推测或编造的数值。
