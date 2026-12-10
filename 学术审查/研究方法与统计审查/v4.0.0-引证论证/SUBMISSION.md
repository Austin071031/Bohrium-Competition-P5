# v4.0.0-引证论证

- 赛道：学术审查
- 题目：研究方法与统计审查
- 挑战 ID：`challenge-9e7302fd`
- 父版：`v3.0.0-推断对账`（attempt 151524，82 分）
- Attempt ID：**152956**
- 状态：已出分（scored / final，outcome partial）
- 得分：**73.3333**
- 查询命令：`playground status --attempt-id 152956 --json`
- 查询时间：2026-12-10 09:39（北京时间）

## 本次改动

在 v3 的推断对账基础上补六个引擎点，全部由真实 agent 对照运行驱动，不做脚本模拟：

- `CIT-04` 正文数字引用在文献表无对应条目；`CIT-05` 文献表条目从未被正文引用（仅数字引用体系触发）。
- `ARG-01` 非因果设计下的因果断言；`ARG-03` 有限抽样人群结论推广到全人群。
- `STA-15` 每变量事件数低于 10；`VAR-09` 二分切点被称作临床阈值却无来源。
- `C6` 有亚组 OR 却无交互作用检验。
- `draft_batches.py` 把机器已判定的条目预落成候选 finding，模型从判读草稿开始。
- `category_for()` 按缺陷性质分配类别，六类审查都能落到 finding。

## 本地对照（真实 agent，双侧均由 codex exec 产出）

同一份未参与开发的稿件，金标准在跑任何工具之前写好：

| | 召回 | 误报 | 类别覆盖 | 缺项举证 |
| --- | --- | --- | --- | --- |
| 基础 Agent | 15/18 | 6 | 2/6 | 无 |
| 本技能 | 18/18 | 1 | 6/6 | 7 条 verified |

## 平台结果与落差说明

平台给 73.3333，低于父版 v3 的 82。本地对照的召回与误报都优于基线，但平台评分并未因此提高，说明本地那套 18 条金标准覆盖的缺陷类型，与平台实际计分维度不完全重合；把“找得多、报得准”直接当成提分依据，这一步在本版被证伪。

v4 的父版选择（在 v3 之上加引擎）没有带来分数增益，下一版应回到 v3 的骨架，先弄清平台扣分点再动结构，而不是继续叠加检查项。

## 提交方式

```bash
playground submit --challenge-id challenge-9e7302fd \
  --outputs _submit4/skill \
  --trace 学术审查/研究方法与统计审查/_submit4/trace.jsonl \
  --model grok
```

轨迹由 `_submit4/export_trace.py` 从本会话 agent-host 会话库按记录顺序导出，令牌字段替换为 `[REDACTED]`。

## 平台原文（attempt 152956）

<!-- platform-verbatim attempt=152956 -->
status: scored
execStatus: completed
outcome: partial
score: 73.3333
resultsJson.harbor_status: scored
resultsJson.harbor_reward: 0.73333333
scoringState: scoreIsFinal=true, state=final, scoreMax=100.0
scoringDetails.summary: Received and graded in full. Solid — refine for a more complete and rigorous solution.
<!-- /platform-verbatim -->
