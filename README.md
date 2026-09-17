# Agent Memory Evaluation

用于评测多个开源 Agent Memory 系统的统一框架：覆盖记忆质量、工程性能、
记忆治理与安全三类指标，目标输出可复现的实验流程、结构化结果和项目对比报告。

开发方针与约束见 [`agent_memory_evaluation_guidelines.md`](agent_memory_evaluation_guidelines.md)，
本 README 中的一切结论均以其为准。

远端仓库：https://github.com/Alanhzg/agent-memory-evaluation （私有）

当前阶段：**框架初始化完成、mock 适配器闭环已跑通；尚未接入任何真实记忆项目。**

---

## 一、目录结构

``` text
agent-memory-evaluation/
├── README.md                              # 本文件
├── agent_memory_evaluation_guidelines.md  # 开发方针（原始输入文件）
├── requirements.txt                       # 依赖清单（当前无第三方依赖）
├── .env / .env.example                    # 本地密钥（.env 已被忽略，均为占位符）
├── .gitignore
├── .gitattributes                         # 统一换行符（仓库内一律 LF）
├── .vscode/settings.json                  # 指定 .venv 为默认解释器
├── main.py                                # 入口：无参数打印启动信息；--config 跑实验
├── datasets/
│   └── sample_toy/    # 自建玩具样例集（非 benchmark，仅验证管线）
├── adapters/
│   ├── base.py        # 统一记忆接口抽象（MemoryAdapter）
│   └── mock_adapter.py# 玩具适配器（仅验证闭环，不代表任何真实项目）
├── evaluation/
│   ├── metrics.py     # 检索指标 + 延迟分位数
│   └── runner.py      # 实验执行器：写入/检索/计时/落盘
├── results/           # 实验结果（已有 1 份 mock 闭环结果）
├── scripts/           # 执行脚本（暂空，见 scripts/README.md）
└── configs/
    └── mock_smoke.json# 闭环验证实验配置
```

---

## 二、环境信息（实测）

| 项目 | 实测值 |
| --- | --- |
| 操作系统 | Windows 10（10.0.19045.6466），终端为 Git Bash (MSYS) |
| 基解释器 | CPython 3.12.14（uv 管理的独立发行版） |
| 基解释器路径 | `C:\Users\ghz\.local\bin\python3.12.exe` |
| 虚拟环境 | 项目内 `.venv`（Python 3.12.14） |
| venv 内 pip | 25.0.1 |
| uv | 0.12.15 |
| Git | 2.54.0.windows.1 |
| VSCode | 1.131.0 |
| GitHub CLI | 2.101.0（`C:\Program Files\GitHub CLI\gh.exe`，已加入用户 PATH） |
| GitHub 账号 | Alanhzg（凭据存于 gh keyring，token 范围 repo / read:org / gist） |
| git 身份 | Alanhzg / 254925686+Alanhzg@users.noreply.github.com（全局已设置） |

安装依赖的约定：**不预先安装所有记忆项目的依赖**，按接入顺序逐个添加；
接入单个项目时优先使用独立的 `requirements-<project>.txt`，避免依赖冲突。

---

## 三、快速开始

``` bash
# 1) 激活虚拟环境（Git Bash / MSYS）
source .venv/Scripts/activate

# 2) 运行最小启动程序
python main.py
```

预期输出：

``` text
Agent Memory Evaluation
评测框架启动成功
```

跑一次实验闭环：

``` bash
python main.py --config configs/mock_smoke.json
# -> 实验结果已保存: .../results/mock_smoke_<时间戳>.json
```

> 注意：本机全局 `python` / `pip` 命令默认指向 Hermes 自带环境，**不应**直接使用
> （详见第六节“已知问题”）。请始终使用项目内 `.venv`，或直接调用
> `.venv/Scripts/python.exe`。

---

## 四、初始化执行记录

执行时间：2026-09-17 11:30（UTC+08:00）
依据：`agent_memory_evaluation_guidelines.md` 第十三节“当前执行指令”

| # | 指令 | 状态 | 实测/说明 |
| --- | --- | --- | --- |
| 1 | 创建 `agent-memory-evaluation` 项目文件夹 | 已完成 | 项目根目录为 `D:\agent-memory-evaluation`（方针文件已在此目录，未另建嵌套同名目录） |
| 2 | 使用 VSCode 打开项目 | 已完成 | 已执行 `code .`；并创建 `.vscode/settings.json` 指向 `.venv` |
| 3 | 创建基础目录结构 | 已完成 | `datasets/ adapters/ evaluation/ results/ scripts/ configs/`，各目录附 README 说明用途与约束 |
| 4 | 创建 Python 虚拟环境 | 已完成 | `.venv`，Python 3.12.14，pip 25.0.1 |
| 5 | 创建并运行 `main.py` | 已完成 | 输出两行，`exit_code=0`（运行记录见下） |
| 6 | 检查 Python 版本和 pip | 已完成 | 见第二节“环境信息”与第六节 |
| 7 | 将初始化结果记录到 README | 已完成 | 即本文件 |
| 8 | 完成后再开始 Mem0 接入 | 已按决策调整 | 部署方式待定，先以 mock 适配器跑通闭环（第五节），真实项目接入随后 |

`main.py` 运行记录：

``` text
$ ./.venv/Scripts/python.exe main.py
Agent Memory Evaluation
评测框架启动成功
exit_code=0
```

---

## 五、第一阶段：mock 适配器闭环实测

部署方式（云端 API / 本地部署）尚未确定，为不提前消耗成本与依赖，先按“用 mock 适配器跑通闭环”
推进，验证「写入 → 检索 → 指标计算 → 延迟测量 → 结果落盘」这条管线本身可用。

``` bash
source .venv/Scripts/activate
python main.py --config configs/mock_smoke.json
```

实测结果（`results/mock_smoke_20260917-113435.json`，2026-09-17 11:34:35 UTC+08:00）：

| 项目 | 实测值 |
| --- | --- |
| 数据集 | sample_toy v1-2026-09-17（自建玩具集，非 benchmark） |
| 写入条数 / 查询条数 | 6 / 5 |
| top_k | 3 |
| hit_rate@3 | 1.0 |
| recall@3 | 0.9 |
| precision@3 | 0.3333 |
| MRR | 1.0 |
| 写入延迟 p50 / p95 / p99 | 0.0139 / 0.1945 / 0.2412 ms |
| 检索延迟 p50 / p95 / p99 | 0.0115 / 0.0180 / 0.0294 ms |
| 存储占用 | 775 B（存储内容序列化为 UTF-8 JSON 的字节数） |
| 错误数 / 失败样本数 | 0 / 0 |

q3 的 recall 只有 0.5：`s2-02`（树莓派 4B 那条）与查询“跑在什么设备上”没有任何共同词元，
mock 无从匹配。这恰好说明它做的是词面匹配而不是语义检索。

重复性验证：同一配置再跑一次（`mock_smoke_20260917-113516.json`），
hit_rate / recall / precision / MRR / storage_size 与逐条检索结果**完全一致**，
仅延迟数值变化（p50 0.0139 → 0.0132 ms），符合预期——检索是确定性的，计时不是。

**这些数字的含义**：只说明评测管线跑通了，不说明任何记忆系统的能力。mock 是本项目自写的
玩具实现（内存字典 + Jaccard 词元重叠），其结果**不得**与 Mem0 / Letta / Zep 等真实项目
并列比较（见 `adapters/mock_adapter.py` 顶部声明）。

尚未实现的部分（结果 JSON 中对应字段为 `null`，不用 0 占位）：
端到端指标（answer_accuracy / f1 / nDCG / llm_judge_score）、token 与成本统计、
多跳与时间推理、冲突与过时记忆识别、更新/删除/治理类测试。

---

## 六、已知问题与待确认事项

1. **全局 `pip` 不可用**：`python -m pip --version` 报 `No module named pip`；
   当前 shell 的 `python` 解析到 Hermes 自带环境
   `C:\Users\ghz\AppData\Local\hermes\hermes-agent\venv\Scripts\python.exe`，
   `pip` 命令本身不在 PATH 中。
   → 处理：项目统一使用 `.venv/Scripts/python.exe`，其内置 pip 25.0.1 正常。
2. **PATH 中的 `C:\Users\ghz\AppData\Local\Microsoft\WindowsApps\python.exe`**
   为 Microsoft Store 占位程序，`--version` 无输出，**不可作为项目解释器**。
3. **到 github.com 的网络不稳定**：实测每 5 次 HTTPS 连接只有约 2 次成功，
   且解析域名与固定 IP（亚洲 / 美国）表现一致——TCP 能连上、TLS 能握手，
   但传输会被随机掐断。
   → 处理：`gh` / `git push` / `git clone` 一律套重试循环；OAuth 登录改用自控
   设备流并对每个请求重试（gh 自带的 `--web` 流程在 token 交换那一步会直接失败）。
4. 本仓库已初始化 Git 并推送到远端（见文首链接）；`.env` / `.venv` / `__pycache__`
   均已被忽略，未进入版本库。
5. **`.env` 中变量均为占位符，未填写任何真实密钥**；接入真实项目时再补。
6. **mock 闭环的结果不构成任何项目评测结论**（见第五节），不得用于对外比较。
7. 结果 JSON 中的 `samples[].content_preview` 截断到 120 字符，只用于人工排查，
   不用于自动评分——自动评分必须用完整内容。

---

## 七、下一步

框架侧（不依赖部署方式选择）：

1. 补端到端链路：检索结果 → 交给 LLM 生成回答 → 评分（Answer Accuracy / LLM Judge），
   与纯检索指标分开报告（方针 §6.1 明确要求区分二者）；
2. 补治理类测试：记忆更新生效性、删除彻底性、跨用户泄漏检查、过时/冲突事实处理；
3. 补 `scripts/` 下的批量实验脚本。

接入真实项目（方针 §11 里程碑）：

4. 确定 Mem0 的部署方式（云端 API 还是本地部署）——**这一步仍需你决策**；
5. 按 `adapters/base.py` 增加 `adapters/mem0_adapter.py`，把不支持的能力如实登记为
   `not_supported`，不得为套用统一接口而虚构能力；
6. 用 `configs/mem0_smoke.json` 跑一次同口径实验，与 mock 基线对照（对照的是管线，
   不是能力）。

第一个里程碑中**不**同时实现全部高级指标。
