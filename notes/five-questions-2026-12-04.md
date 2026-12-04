# 五问：agent-evalkit（2026-12-04）

题面：`.agent-memory/prompts/five-questions.md`。本轮改动：真轨迹 fixture 测试（`c105c3b`）+ ruff 自动修复（`1b3f826`）；其余为审计。
底物：`git log -1 --oneline` → `1b3f826 style: ruff 安全自动修复…`；`git status --porcelain` → 空。

## verifier（全部本轮实跑）

- `python3 -m pytest -q` → `66 passed in 1.01s`；干净 clone（`/tmp/ek-clone2`）同样 `66 passed`。
- `python3 adapt_harness_trace.py --in x --task-id t --selftest` → `selftest OK: 6 harness 事件 → 7 evalkit 事件，ReplayLLM 两次调用均复现`。
- `wc -l` 全仓 Python → `21 个文件 / 3,359 行`；`ast` 统计 def/class → `193` 个。
- `ruff check .` 修复后 → `Found 32 errors`（余下均为需人工判断的 `BLE001/S110/TRY004` 等；修复前 50）。
- `python3 trace_summary.py traces/run-20261109T150950Z.jsonl` → `summary 0.29s / 22,660kB` 峰值；`python3 trace_timeline.py …` → `0.10s`，产出 `10,389` 字节 HTML（12 任务 / 60 事件）。

## 第 1 条：性能提升 100 倍

**裁决：不采纳。** 基线是**离线工具**：24 条真实轨迹的摘要 `0.29s`、时间线渲染 `0.10s`；真跑 agent 的耗时在模型侧（网络），不在这份代码里。100 倍意味着摘要降到 3ms，而 0.29s 里大头是读 24 个 JSONL 文件 + 反序列化，不是算法。

有量纲的优化空间只有「同一批 trace 反复读盘」——`trace_summary.py` 一次跑一个文件，批处理时会重复解析。收益量级：24 文件 × 重复一次 ≈ 0.3s，**不采纳**（没人等这 0.3 秒）。瓶颈依据：`/usr/bin/time` 峰值内存 22.6MB，无内存压力。

## 第 2 条：删掉一半代码、保留所有功能

**裁决：不采纳（删一半必丢功能）；但找到一处可合并的真重复。**

- 结构：`3,359` 行里 `tests/test_evalkit.py` 766 行是断言本体（删=删验证），`evalkit/*.py` 9 个模块是库，其余是 CLI/工具。删到一半只能删测试，题面第 2 条明令作废。
- 真重复（可删、不丢功能）：**JSONL 读取样板出现在 5 处** —— `evalkit/trace.py:46`、`evalkit/replay.py:36`、`trace_timeline.py:33`、`run_agent.py:25`、`mine_failures.py:41`（`grep -rn "for line in" --include=*.py . | grep -v tests/`）。统一到 `evalkit.trace` 的一个 `iter_events(path)` 可省 ~30 行，属「合并」不属「删功能」。**已于同日落地**（`af26cbd`）：收敛为 `evalkit/jsonl.py::load_jsonl`，并顺带修掉 `trace_timeline` 用默认编码读文件的隐性分叉；`grep -rn "for line in" --include=*.py . | grep -v tests/` 已从 5 处降为 1 处（就是实现本身）；顺带把第 6 处（`adapt_harness_trace.py::load`）也收编，适配器实测仍 11 事件/4 llm_call。
- `probe`/`ast` 无死函数可删的证据不支持「删一半」这个量级。

## 第 3 条：边界条件与逻辑漏洞

按类扫（每条都给本轮复现）：

| 类 | 复现 | 结论 |
|---|---|---|
| 未知事件类型 | `adapt_events([{"event":"brand_new_event","step":1}], …)` → `[{'event': 'unknown', 'source_event': 'brand_new_event', …}]` | **不静默丢弃**：转成 `event:"unknown"` 可见行。格式漂移能被看见，符合「适配器必须红/至少留痕」。 |
| 空轨迹 | `adapt_events([], …)` → `[]` | 返回空列表，下游 `aggregate` 会报 0 任务；无异常。可接受。 |
| 重放耗尽 | 单条 `llm_call` 连调两次 → `ReplayExhausted: 任务 't' 的 llm_call 已耗尽（第 2 次调用）`；任务不存在 → `ReplayExhausted: trace 中没有任务 'missing' 的 llm_call` | **显式异常，不静默重放**——这是 replay 类实现最容易踩的坑（重复最后一条会伪造出「agent 一直答对」）。 |
| 数字归一 | `answer_matches("2.0","2")=True`、`("2.0","20")=False`、`("1,000","1000")=True`、`(" 42 ","42")=True` | 未踩 AGENTS 第 10 条（先数值解析再剔标点）——`2.0` 没被读成 `20`。 |
| 输入项 | 本轮新增 fixture 测试覆盖「真轨迹 8 行 → 4 次 llm_call → 工具序列 → 最终答复」 | 已闭合；反证：把 `tool_calls_full` 改名，该测试红（`1 failed, 62 deselected`）。 |
| 并发/时序 | 无并发面：trace 文件只读，`ReplayLLM` 游标是实例态 | 已查，无命中。 |
| 资源上限 | 单文件 24 任务 / 60 事件，峰值 22MB | 大 trace（万级事件）未测——**未测量**，写在这里不冒充已验。 |

## 第 4 条：无限时间重审方案

**裁决：核心不动，改一处接缝。** 现状是「协议适配层 + 重放 + 评分」三层，适配器把 harness 事件转成 evalkit 事件，重放器按 `(task_id, 调用序)` 回放。这个形状是对的，理由：它让「线上轨迹」和「离线评测」共用同一套 replay 契约，换 harness 只改适配器。

最贵的决定：**自研事件 schema**（`llm_call/tool_call/tool_result/final`）。代价是要自己维护适配器与未知事件语义（见第 3 条）；收益是零依赖、可逐字段断言「不可知字段必须标 unknown」。

若重做：会把适配器 contract 写成 JSON Schema 并对 `unknown` 事件计数设阈值（超过 N 个 → 整条 trace 判不可用）。迁移成本：一个 schema 文件 + 一处断言；回滚点：删断言即回旧行为。→ 记入待办，不在本轮做（会动论文口径）。

## 第 5 条：顶级工程师打磨

1. **ruff 仍有 32 条**：全在 `BLE001/S110/TRY004` 一类「要不要吞异常/要不要 dedup」的判断上，不能自动修。→ 待办：逐条裁决（保留并加 `# noqa: 理由`，或改）。
2. **JSONL 读取 5 份复制**（第 2 条）：已合并到 `evalkit/jsonl.py::load_jsonl`（`af26cbd`），3 条新测试钉住口径（空行/中文、坏行抛错、replay 按 task 分组）。已闭合。
3. **适配器无 schema**（第 4 条）：加未知事件阈值。→ 待办。
4. **测试 66 条 1.0s 全绿、干净 clone 复现**：这条已闭合，不需要动。
5. **CI 已存在且比想象中硬**：`.github/workflows/eval-gate.yml` 六步（单测 / `run_eval.py --selftest` RED→GREEN / 阈值推导自检 / 回放回归门禁 / `make cited` 复算 README 数字 / trace 摘要），push 与 PR 都触发。**我原先在报告里说它「没有 CI」是错的**，以本文件为准。可改的一点：该 workflow 用浮动 tag（`actions/checkout@v7`、`actions/setup-python@v7`），同工作区其他仓都是 SHA 固定——供应链口径不一致，非阻塞。

## 待办 / 未做

- [x] CI 已有（`eval-gate.yml`），无需新增；可选把 action 固定成 SHA（与其他仓一致）。
- [x] 合并 5 处 JSONL 读取（`af26cbd`，实现落在 `evalkit/jsonl.py`）。
- [ ] 适配器加未知事件阈值（schema 或计数断言）。
- [ ] 逐条裁决 32 条 ruff 余项。
- 未测量：万级事件 trace 的内存/耗时（第 3 条已标注）。

## 本轮动过什么

- `c105c3b`：真轨迹 fixture + 重放测试（第 3 条「输入项」）；`1b3f826`：ruff 安全修复。
- 一句话：**最值得先做的是给适配器加未知事件阈值**——CI 与 66 条测试已经够硬，剩下的风险在「harness 换格式时 trace 仍能转出、但语义已经漂了」。
