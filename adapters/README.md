# adapters/ - 记忆系统适配器

当前状态：**已实现统一接口抽象与一个 mock 适配器；尚未接入任何真实记忆项目。**

| 文件 | 说明 |
| --- | --- |
| `base.py` | `MemoryAdapter` 抽象基类：`add` / `search` / `update` / `delete` / `clear`，以及 `capabilities` 能力登记表（supported / not_supported / unverified）与 `describe()` / `storage_size_bytes()` |
| `mock_adapter.py` | 玩具适配器：内存字典 + Jaccard 词元重叠打分，**仅用于验证评测管线闭环**，不代表任何真实项目，结果不得与真实项目比较 |
| `__init__.py` | `get_adapter(name)` 注册表；接入真实项目时在此注册，一个项目一个模块 |

返回结构约定见 `base.py` 文档字符串。注意：`base.py` 中的可选方法未实现时应抛出
`NotImplementedError` 并在 `capabilities` 中标记 `not_supported`，不得静默返回假数据。

用途：把各记忆系统（Mem0、Letta、Zep/Graphiti、A-MEM、Cognee、MemOS、MemMachine、
MemPalace 等）各自特有的调用方式，转换为框架内部的统一接口（见开发方针 §4.2）。

统一接口抽象（示例，不代表所有项目都必须实现全部方法）：

```python
class MemoryAdapter:
    def add(self, user_id: str, messages: list[dict]) -> dict: ...
    def search(self, user_id: str, query: str, top_k: int = 5) -> list[dict]: ...
    def update(self, memory_id: str, content: str) -> dict: ...
    def delete(self, memory_id: str) -> dict: ...
    def clear(self, user_id: str) -> None: ...
```

硬性约束：

- 某个项目不支持某项能力时，必须显式标记为“不支持”或“未验证”，不得为了套用统一接口而虚构能力；
- 对 Letta 这类由 Agent 自主决定记忆读写的系统，需区分三类测试：
  端到端 Agent 测试 / 记忆存储与检索层测试 / Agent 自主决策行为测试；
- 适配器不得改变原项目的默认行为；若为避免冲突而改动了配置，必须在结果中说明。
