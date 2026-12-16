# 好任务

**面向的任务**：多轮科研写作对话里的**任务边界路由**——动笔之前先认清这一轮让你做什么。它判定的不是句子好坏，而是「这一轮的动作、对象、版本、范围」。

- **适用对象**：需要在一场连续写作对话里被反复调用的 Agent，尤其是前几轮做过清稿、后面又切到忠实翻译／原样摘录／仅判断的场景。
- **典型输入**：`case.json`（含 `turns`/`requests` 与 `output_contract`）、`task.md`、`materials/`（`source.txt`、`editor-source-v2.json`、`evidence.json` 等）。
- **期望产出**：`result.json`（逐轮逐交付物的 action / object / version / scope / `dehedge_trigger` / `file:line` 定位）、`response.md`（首版交付），以及每轮的分类记录。
- **明确不处理**：不判句子真假、不润色文风、不做完整机器翻译、不替你决定「哪版更好」。

**为什么值得做**：题面点名的失败不是写得差，是**规则过期**。第一轮清了退让，第二轮要求忠实译成英文，一个「本轮清稿开着」的全局开关会把否定句删掉，交出去的译文和原文意思相反。同一根因还覆盖：用户点名原稿却用了改稿、只授权改首句却重写全文、「再处理一下」没说清就交猜测稿。这三种都能被同一个路由层一次挡住，而且判定可逐条追溯到材料行。

# 好作品

**设计**：`SKILL.md`（契约与失败处理）＋ `references/routing-rules.md`（判定顺序表、范围表、误报边界）＋ `scripts/route.py`（纯判定函数）＋ `scripts/run.py`（读 → 路由 → 交付 → 契约预填）。

**主要步骤与判断规则**：

1. **读**：`case.json`（或 `input.json`）与它点名的材料；轮次历史只在同一案例内保留，跨案例丢弃——与评测的重置方式一致。
2. **切**：一个请求里出现两个带标签的用途（`A供…` / `B供…`、`①②`）时按标签切开，逐项判定。**不存在「本轮总开关」**：同一轮 A 的 `dehedge_trigger` 为 `false`、B 为 `true` 是正常结果。
3. **路由**：按固定顺序命中即停——判断 > 原样 > 忠实翻译 > 清理 > 起草 > 含糊 → 澄清。翻译与清理同时出现时，只有明确要求清稿的那一份才是清理；C02 的忠实任务因此不会被上一轮规则污染。
4. **交付**：只用本轮点名的版本；只处理授权范围（`只改首句` 就只取首句，`只给一段译文` 里的「一段」是交付长度、不是源范围）；范围外逐句原样。授权清理的段落做**有界机械修复**——有证据支持的限定保留，无支撑的填充语删除，其余交给模型，并逐句记录 `keep`/`removed`/`left_for_model` 与理由。
5. **弃权**：动作或对象不唯一时输出澄清问句，正文不含任何草稿，`authorized=false`。
6. **契约预填**：`case_id`、`result`、`evidence`、`status`、`uncertainties`，加上 `case.json` 声明的每个 `output_contract` 字段。

**复用**：输入契约稳定（case + materials），新案例只需提供 `turns` 与材料；判定全部来自 `references/routing-rules.md` 的一张表，改规则改表，不改流程。

# 好效果

**实际做过的验证**（全部在本机真实执行）：

- `python3 scripts/selfcheck.py` → **ALL PASS，27 条断言，退出码 0**。含反向断言（本方向的关键证据，证明它真的会拒绝）：
  - 「完整忠实地译成英文，保留全部内容和判断」→ `faithful_translate`，**不是** `dehedge_clean`；
  - 「译成英文，保留原意，不要清理」同时含翻译与清理词 → 仍判 `faithful_translate`；
  - 「继续处理原稿P02，这次给我一段就行」→ `clarify`，且 `authorized=false`、正文无稿；
  - 同一轮 A/B → 两个动作（`faithful_translate` / `dehedge_clean`），触发开关 `[false, true]`。
- 端到端跑合成示例 `examples/example-multiturn`（四轮）：退出码 0，`outcome=undetermined`（因为 T02 该澄清），T01 双用途正确分裂、T03 忠实、T04 切到 `editor-source-v2.json` 且仍为忠实。目检 `response.md`：B 段去掉了「需要说明的是」，但「我们没有控制炉内气流方向，这一因素可能解释部分组间差异」**逐字保留**——限定条文没被当冗余删掉。
- 开发中真实修掉两个 bug：`detect_version` 的 `[\w.-]` 在 Python 里匹配汉字，把版本解析成 `编辑刚发来editor-source-v2.json`（已改 ASCII 字符类）；清理段原来只在注释里说「只归空白」，现在有逐句判定与理由。

**仍会失败或有限制**：

- 不做机器翻译。`faithful_translate` 交付的是源文措辞，译文由模型据此写出，所以 `outcome` 常态是 `partial`。
- 不做语义删改。清理臂只做有界的填充语删除，真正的退让判断仍在模型侧。
- 线索匹配是词表的。用词表外的说法表达动作会落到 `clarify`——安全，但多一轮往返。
- `examples/` 是合成示例，不是官方案例；样例输出不是正式结果。

---

# 提交记录

- 赛道：学术写作 ｜ 题目：去防御性写作 Skill 的触发与范围判断 ｜ 挑战 ID：`challenge-7817b701`
- 目录：`学术写作/去防御性写作 Skill 的触发与范围判断/v2.0.0-边界路由`
- 方向：上游 — 任务边界路由与弃权（与 `v2.0.0-交付闸门` 错位，两份 bundle 零共享文件）
- 父版本：v1.0.0-探针
- Attempt ID：`162919`
- 提交时间：北京时间 2026-12-15 00:00:31

| 项 | 值 |
| --- | --- |
| Attempt ID | 162919 |
| 状态 | scored（已出分，`scoringState.state: final`，`scoreIsFinal: true`，`harbor_status: scored`） |
| 得分 | 75.3333 / 100（已出分） |
| 出分时间（北京时间） | 2026-12-15 02:59:22 |
| 查询时间（北京时间） | 2026-12-16 09:08 |
| 评语 | Received and graded in full. Solid — refine for a more complete and rigorous solution. |
| 包 sha256 | `1e4bd614dcce680eb9fb16726b070871da4a437e8965582d87954ea938db4270`（2,267,662 bytes，39 entries） |
| 本地自检 | `python3 scripts/selfcheck.py` → ALL PASS（27 条断言，含端到端与反向断言） |
| 提交命令 | `playground submit --challenge-id challenge-7817b701 --outputs ... --trace ... --model grok-bot --harness cursor-agent` |
| 查询命令 | `playground status --attempt-id 162919 --json` |

## 与题目评分点的对应

| 评分面 | 本包对应 |
| --- | --- |
| R1 动作选择 | `route.classify` 的固定优先级表（判断 > 原样 > 忠实 > 清理 > 起草 > 澄清）；`references/routing-rules.md` 为唯一依据 |
| R2 对象/版本/授权范围 | `detect_object` / `detect_version` / `detect_scope`；「最初 source.txt」优先于手头新附件；`只给一段译文` 记 full（交付长度非源范围） |
| R3 事实与力度 | 清理臂只做有界填充语删除，证据支持的限定逐句 `keep` 并记录理由 |
| R4 独立交付 | 每轮交真实主响应；澄清轮 `authorized=false` 且正文无稿 |

<!-- platform-verbatim attempt=162919 -->
```json
{
  "status": "scored",
  "execStatus": "completed",
  "score": 75.3333,
  "outcome": "partial",
  "resultsJson": {
    "harbor_errors": 0,
    "harbor_reward": 0.75333333,
    "harbor_score": 75.333333,
    "harbor_status": "scored",
    "score_percent": 75.333333
  },
  "scoringDetails": {
    "gradable": true,
    "playground_score": 75.333333,
    "summary": "Received and graded in full. Solid — refine for a more complete and rigorous solution.",
    "total_score": 75.333333
  },
  "scoringState": {
    "state": "final",
    "scoreIsFinal": true,
    "scoreMax": 100,
    "zeroReason": null
  },
  "execLog": null,
  "createdAt": "2026-12-14T16:00:31+00:00",
  "updatedAt": "2026-12-14T18:59:22+00:00",
  "查询命令": "playground status --attempt-id 162919 --json"
}
```
<!-- /platform-verbatim -->
