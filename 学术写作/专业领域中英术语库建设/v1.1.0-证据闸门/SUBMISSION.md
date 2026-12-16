# v1.1.0-证据闸门 — 专业领域中英术语库建设

- 赛道：学术写作
- 题目：专业领域中英术语库建设
- 挑战 ID：`challenge-4ca18f1d`
- 题目链接：https://play.bohrium.com/challenge/challenge-4ca18f1d
- 方向：上游证据真实性（A 方向）
- 父版本：v1.0.0-探针

| 项 | 值 |
| --- | --- |
| Attempt ID | 162980 |
| 挑战 ID | challenge-4ca18f1d |
| 方向 | 上游证据真实性：五道闸门决定收录，抽取只产候选 |
| 父版本 | v1.0.0-探针 |
| 本地检查（py_compile）退出码 | 0 |
| 本地检查（合成夹具端到端）退出码 | 0 |
| 本地自检（tools/selftest.py） | 30/30 通过，退出码 0 |
| 提交时间（北京时间） | 2026-12-15 00:34 |
| 提交时状态 | 已入队（`state: queued`，`scoreIsFinal: false`，外层 `score: 0` 是排队占位） |
| 包 | 17 个 outputs 文件、60086 字节；bundle 409313 字节，sha256 `9f28fd641c6ae8a98fc04079e28c57759fea40e5f8e249c94ad5578cd5041ce2` |
| 状态 | scored（已出分，`scoringState.state: final`，`scoreIsFinal: true`，`harbor_status: scored`） |
| 得分 | 70 / 100（已出分） |
| 出分时间（北京时间） | 2026-12-15 03:05 |
| 查询时间（北京时间） | 2026-12-16 14:46 |
| 评语 | Received and graded in full. Solid — refine for a more complete and rigorous solution. |
| 查询命令 | `playground status --attempt-id 162980 --json` |

## 与另一方向的分工

本题按题面要求交两个截然不同的方向。本版是 **A：上游证据真实性**——拦的是"不可回查的条目"。同题另有 **B：`v1.2.0-维护账本`**，重心在下游的版本演进、稳定 ID 与合并去向。两份 bundle 零共享文件，各自独立可运行。

## 好任务

面向"要从一批本地文献材料里积累可回查的中英术语表"的场景。典型输入是 `sources.json` 加若干来源卡（或 `brief.json` 加材料），期望产出七件契约文件加 `result.json`。

明确不处理：抓取网络新文献、判断术语在领域内是否"主流"、做学术层面的对错裁决。这三件事本版既没有材料也没有依据，写进 SKILL.md 的"不会做"一节。

值得做的理由：术语库的失效方式不是条数少，而是**条目查不到出处**。一次评审只要抽三条回查就能判定整张表的可信度，所以把闸门放在收录之前比事后补证更省事。

## 好作品

分工：

- `SKILL.md`：运行契约、五道闸门的语义、明确的不做清单。
- `scripts/run.py`：唯一执行体，纯标准库。分类 → 候选抽取 → 五道闸门 → 变体合并 → 契约落盘。
- `references/gating-rules.md`：闸门判定顺序、机械错配表、去重边界、为什么先闸门后抽取。
- `references/output-contract.md`：八件产物的字段契约与 `status=complete` 的成立条件。
- `fixtures/synthetic-c02/`：合成夹具，含四条故意该被拒的候选。
- `tools/selftest.py`：30 项断言。

主要判断规则：

1. 引文必须是来源文件的字面子串（折叠空白后比对），改写即拒。
2. 定位符不只看格式，还要求那一行确实含引文。
3. 来源声明 `access_failed` / `missing` / `unread` 时优先级高于"文件能读"，不授权任何条目。
4. 只合并完全同形，以及"孔容/孔容积"这类单字变体；英文同义但中文不同不合并。
5. 数量目标只记账不达标，差额写进 `quantity_gap` 与 `summary.md`。

复用到新案例：把新的 `sources.json` 与来源卡放成同样结构即可，无需改代码。案例若自带 `candidates`（C01/C03 那种旧表加变更请求），直接从案例文件读候选并接受同样的闸门。

## 好效果

实际做过的验证，全部离线：

- `python3 tools/selftest.py` → 30/30，退出码 0。覆盖：
  - 基线夹具产出八件产物，收录 8 条通过闸门的术语；
  - 改写引文（`回滞环出现在孔道堵塞导致的压力滞后中`，材料里不存在这句）被 `quote_verified` 拒；
  - 删除 `sources/S01.md` 后，正式表里不留任何 `EV-S01-*` 证据；
  - 定位符写成 `sources/S02.md:2`（真实在 9 行）被 `locator_present` 拒；
  - `孔容（specific surface area）`、`脱附（adsorption）` 被 `concept_match` 拒；
  - 声明 `access_failed` 的 S04 上的 `微孔` 被 `scope_recorded` 拒；
  - `孔容积` 合并进 `孔容` 并进 `aliases`，同时写入 `changes.json`；
  - 同一文献两个入口（S02 / S02b）在 `sources.json` 归组，不重复计为独立文献。
- `python -m py_compile scripts/run.py` → 0。

仍会失败或有限制：

- 概念对应只做机械可判的方向性/数量性错配。表外的语义错配会放行，只在 `usage_boundary` 标注"仅按所引局部原文用法"，靠人工复核兜底。
- 合成夹具不是真实文献，不能作为学术来源引用。
- 未做联网搜集，C02 的"外部搜集能力"这一条本版不声称。
- 未做增益对照实验，不声称相对基础 Agent 的量化增益。

<!-- platform-verbatim attempt=162980 -->
```json
{
  "status": "scored",
  "execStatus": "completed",
  "score": 70,
  "outcome": "partial",
  "resultsJson": {
    "harbor_errors": 0,
    "harbor_reward": 0.7,
    "harbor_score": 70,
    "harbor_status": "scored",
    "score_percent": 70
  },
  "scoringDetails": {
    "gradable": true,
    "playground_score": 70,
    "summary": "Received and graded in full. Solid — refine for a more complete and rigorous solution.",
    "total_score": 70
  },
  "scoringState": {
    "state": "final",
    "scoreIsFinal": true,
    "scoreMax": 100,
    "zeroReason": null
  },
  "execLog": null,
  "createdAt": "2026-12-14T16:34:38+00:00",
  "updatedAt": "2026-12-14T19:05:49+00:00",
  "查询命令": "playground status --attempt-id 162980 --json"
}
```
<!-- /platform-verbatim -->
