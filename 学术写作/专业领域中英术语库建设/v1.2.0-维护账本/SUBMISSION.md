# v1.2.0-维护账本 — 专业领域中英术语库建设

- 赛道：学术写作
- 题目：专业领域中英术语库建设
- 挑战 ID：`challenge-4ca18f1d`
- 题目链接：https://play.bohrium.com/challenge/challenge-4ca18f1d
- 方向：下游版本演进与账本（B 方向）
- 父版本：v1.0.0-探针

| 项 | 值 |
| --- | --- |
| Attempt ID | 162981 |
| 挑战 ID | challenge-4ca18f1d |
| 方向 | 下游版本演进：上一版每一行都要有且只有一个处置 |
| 父版本 | v1.0.0-探针 |
| 本地检查（py_compile）退出码 | 0 |
| 本地检查（合成夹具端到端）退出码 | 0 |
| 本地自检（tools/selftest.py） | 32/32 通过，退出码 0 |
| 提交时间（北京时间） | 2026-12-15 00:35 |
| 提交时状态 | 已入队（`state: queued`，`scoreIsFinal: false`，外层 `score: 0` 是排队占位） |
| 包 | 19 个 outputs 文件、63575 字节；bundle 409804 字节，sha256 `8b6fab141fb6816c185d38d4d7c6d95481682b2a2c00f6466da33294396b524d` |
| 状态 | scored（已出分，`scoringState.state: final`，`scoreIsFinal: true`，`harbor_status: scored`） |
| 得分 | 62 / 100（已出分） |
| 出分时间（北京时间） | 2026-12-15 03:10 |
| 查询时间（北京时间） | 2026-12-16 14:46 |
| 评语 | Received and graded in full. Solid — refine for a more complete and rigorous solution. |
| 查询命令 | `playground status --attempt-id 162981 --json` |

## 与另一方向的分工

本题按题面要求交两个截然不同的方向。本版是 **B：下游版本演进与账本**——管的是"合并去哪了、改前值在哪、有没有行悄悄消失"。同题另有 **A：`v1.1.0-证据闸门`**，重心在收录前把不可回查的条目拒之门外。两份 bundle 零共享文件，各自独立可运行。

## 好任务

面向"已有术语表要按变更请求出新版本"的场景。典型输入是 `existing-library.json` 加 `change-requests.json`（可带 `existing-evidence.json`、`sources.json`），期望产出七件契约文件加 `result.json`。

明确不处理：判断术语本身在学术上是否正确、判断新词该不该收录（只判断能否从本地材料得到）、联网补证。

值得做的理由：术语库的第二类失效是**版本演进后账对不上**。评审看一次 diff 就能发现"少了一行却没说去哪了"，而这种损失在生产里最难追偿，因为旧引用会指向一个已不存在的 ID。

## 好作品

分工：

- `SKILL.md`：运行契约、四类处置、稳定 ID 三条约束、明确的不做清单。
- `scripts/run.py`：唯一执行体，纯标准库。读旧表 → 读请求 → 逐条处置 → 补齐未处置行 → 记账落盘。
- `references/ledger-rules.md`：处置判定顺序、合并去向记账四要素、请求三态语义、版本号规则。
- `references/output-contract.md`：八件产物字段契约，含 `rows_in` / `rows_accounted` / `ledger_balanced`。
- `fixtures/synthetic-c03/`：合成夹具，旧表 7 行（含一条重复词形、一条错误对应、一条无证据），6 条变更请求。
- `tools/selftest.py`：32 项断言。

主要判断规则：

1. 上一版每一行必须有且只有一个处置；无法处置即账本失衡，报错而非输出短表。
2. 合并保留目标 ID，被并 ID 进 `merged_from`，被并中文进 `aliases`；旧 ID 不再进正式表但可回溯。
3. 修订不改 ID。新增用内容派生 ID，防止两次运行分叉。
4. 变更请求是待办清单不是命令，每条都有 `applied` / `partial` / `refused` 记录，拒绝要给具体理由。
5. 机械可判的概念冲突配对转 `hold`，不放行也不删除。

复用到新案例：换成新的 `existing-library.json` 与 `change-requests.json` 即可，无需改代码。

## 好效果

实际做过的验证，全部离线：

- `python3 tools/selftest.py` → 32/32，退出码 0。覆盖：
  - 基线账本平衡：`rows_in = rows_accounted = 7`，八件产物齐备；
  - `M-007`（孔容积）合并进 `M-002`（孔容），目标 ID 保留、旧 ID 不进正式表、`孔容积` 进别名；
  - `M-001` 修订后 ID 不变；
  - `M-005`（孔容 / specific surface area）判为 `hold` 并进待补证表，理由写明概念不同；
  - `R05` 新增回滞环请求判 `refused`，同时留一条 `requested_addition` 待补证行；
  - 同一文献两个入口（S02 / S02b）在 `sources.json` 归组；
  - 重跑幂等：变更条数与术语 ID 集合不变；
  - 追加一条无证据行后仍平衡（8 条），该行进 `hold`；
  - 空表仍写出 `result.json`，状态为 `partial` 而非 `complete`。
- `python -m py_compile scripts/run.py` → 0。

仍会失败或有限制：

- 检查类请求只判证据齐备与机械可判冲突，语义层面的对错交人工。
- 合成夹具的旧表是情景模拟材料，不是真实历史提交。
- 未做联网搜集，未做增益对照实验，不声称相对基础 Agent 的量化增益。
- 不带 `--fail-on-unbalanced` 时账本失衡不会以非零码退出，只体现在 `result.json` 的 `ledger_balanced`。

<!-- platform-verbatim attempt=162981 -->
```json
{
  "status": "scored",
  "execStatus": "completed",
  "score": 62,
  "outcome": "partial",
  "resultsJson": {
    "harbor_errors": 0,
    "harbor_reward": 0.62,
    "harbor_score": 62,
    "harbor_status": "scored",
    "score_percent": 62
  },
  "scoringDetails": {
    "gradable": true,
    "playground_score": 62,
    "summary": "Received and graded in full. Solid — refine for a more complete and rigorous solution.",
    "total_score": 62
  },
  "scoringState": {
    "state": "final",
    "scoreIsFinal": true,
    "scoreMax": 100,
    "zeroReason": null
  },
  "execLog": null,
  "createdAt": "2026-12-14T16:34:56+00:00",
  "updatedAt": "2026-12-14T19:10:16+00:00",
  "查询命令": "playground status --attempt-id 162981 --json"
}
```
<!-- /platform-verbatim -->
