# SUBMISSION — v2.0.0-证据账本（去除稿件中的冗余防御性表达）

| 项 | 内容 |
| --- | --- |
| 挑战 ID | `challenge-44dab433` |
| 题目 | 去除稿件中的冗余防御性表达 |
| 方向 | 上游材料证据账本：改稿前先建成稿的逐句处置账本，每条删除锚到材料行 |
| 父版本 | `v1.0.0-探针`（attempt 138129，evaluation_error 未出分） |
| 落点 | `outputs/SKILL.md`（Harbor 挂载 `/skills/weekly-skill`，入口 `/app/submission/SKILL.md`） |
| Attempt ID | `162896` |
| 状态 | scored（`scoringState.state: final`，`scoreIsFinal: true`，`harbor_status: scored`） |
| 得分 | 66.08 / 100（已出分） |
| 提交时间（北京时间 / Asia/Hong_Kong） | 2026-12-14 23:44 |
| 出分时间（北京时间） | 2026-12-15 03:08 |
| 查询时间（北京时间） | 2026-12-16 08:58 |
| 评语 | Received and graded in full. Solid — refine for a more complete and rigorous solution. |
| 提交命令 | `playground submit --challenge-id challenge-44dab433 --bundle work\A-final.zip --raw-messages work\traces-44dab433\dirA-raw-messages.jsonl --model deepseek-v4.1-flash-1017 --harness playground-cli` |
| 提交标识 | `harness: playground-cli`，`modelTag: deepseek-v4.1-flash-1017`，`detail: Submitted by @paper2arm/playground-cli 0.1.61.` |
| 包 | `bundle_sha256: 62fddd063853e7a2fbe0cd7d516e4e53b091bf9b6d391ac4e56de3b603797411`，27 文件，33046 字节 |
| 查询命令 | `playground status --attempt-id 162896 --json` |

# 好任务

**面向的任务**：已经写完的论文讨论里，混进了几类「多余的谨慎」——把结论先扩大到「所有情况都适用」
再否认、把材料没报告的干扰因素说成可能推翻结果、以及反复削弱已有发现的空泛退让。本 Skill 面向的
是**修订阶段的冗余防御性表达去除**。

- **适用对象**：拿到成稿讨论、只需把少数拗口或过度设防处改顺、并保住科学边界的科研作者及其 Agent。
- **典型输入**：`case.json`（指名成稿、研究记录、编辑要求）+ `task.md`（文体与范围要求）+
  `materials/` 下的三类材料文件。
- **期望产出**：`discussion.md`（完整修订稿）+ `result.json`（`case_id`、`result.text`、`evidence`、
  `status`、`uncertainties` 与 `output_contract` 全字段）。
- **明确不处理**：不判断记录里的事实是否成立；不新增实验；不联网；不在正文后附来源表或自评表。

**为什么值得做**：题面点名的伤害很具体——一句「本研究未报告的饮食与空气污染仍可能推翻结果」
直接抹掉一个有 CI 的主发现；一句「所有人群都适用，但我们无法宣称」把清晰发现搅浑。这两类错误
都发生在**不清楚一句怀疑到底有没有材料背书**的时候。先建成稿的材料证据账本、定清每句的归属，
可以在结构上止住它们，而不是事后靠否定词计数去猜。

# 好作品

**设计**：单入口、一条命令。`SKILL.md` 说明用途、运行契约与失败处理；
`references/defensive-taxonomy.md` 是七类处置、触发词与 ground test 判据；`scripts/run.py` 是完整管线。

**入口与分工**：

| 文件 | 职责 |
| --- | --- |
| `SKILL.md` | 挂载点、`/input` `/app/work` `/app/output` 契约、规则与失败处理 |
| `references/defensive-taxonomy.md` | fact / necessary_limit / negative_result / recommendation / set_up_then_deny / unfounded_doubt / empty_caveat / unclassified 的定义与判据 |
| `scripts/run.py` | 读取 → 建账本 → 有界改稿 → 交付核验 → 契约预填 |

**主要步骤与判断规则**：

1. **读取** `case.json`（或 `input.json`）、`task.md`，以及 case 指名或 `materials/` 下发现的全部文本
   材料（md/txt/json/docx/pdf）。联网被排除。
2. **建账本**：成稿按句切分，每句一个处置：
   - fact / necessary_limit / negative_result / recommendation → **保留**；
   - set_up_then_deny（普遍主张+否认，含结构模式）/ unfounded_doubt（把材料未报告的因子说成缺陷）/
     empty_caveat（无材料依据的泛泛退让）→ **删除**；
   - unclassified → **保守保留**。
3. **ground test**：句子的特征词（数字、实词）若都出现在研究记录或编辑要求里 → 有据，保留；
   unfounded_doubt 需先由触发词/结构模式命中。
4. **有界改稿**：按原序输出被保留的句子；不新增任何句子；原稿已妥则原样返回。
5. **交付核验**：`discussion.md` 与 `result.json` 必须存在且可解析，`evidence` 定位为 `source_discussion.txt:line`。
6. **契约预填**：复制 `output_contract` 全字段，缺字段标 `draft` 并写进 `contract_missing`，不留占位符。

**复用**：输入契约只有「case.json + task.md + materials」。换研究材料、换语言（中/英自动判定）都不改代码；
成稿、记录、编辑要求既可以由 case 指名，也可以直接放在 `materials/` 下。

# 好效果

**实际做过的验证**（只写做过的）：

- 合成示例 `examples/example-c01`（检出器精度评价，含三类多余措辞）：`python scripts/run.py`
  退出码 0，产出 `discussion.md` 与 `result.json`；账本把 7 句里的 2 句（先立后否 1、无据疑虑 1）
  判为删除，其余 5 句逐字保留。
- 用仓库里 v1.0.0 探针的真实夹具复跑：主发现「walk distance improved by 18 m (95% CI 4 to 32)」、
  阴性结果「hospitalization rate was not lower (RR 1.02, 0.81–1.28)」、限制「single-center enrollment
  and 12-week follow-up」、建议「longer follow-up」全部逐字保留；`set_up_then_deny` 与
  `unfounded_doubt` 两句被删。
- `python scripts/selfcheck.py` → **PASS 29/29，退出码 0**。断言覆盖：必填字段齐全；三类多余措辞
  各被路由；数字/CI/阴性结果/限制/建议逐字存活；正文恰等于被保留的源句（无杜撰）；原稿已干净时
  `outcome=success`、`removed_count=0`；缺成稿时仍落 `outcome=failed` 的 `result.json`。

**仍会失败或有限制**：

- 账本判「措辞归属」，不判事实真伪：它证明一句话在材料内且强度一致，不证明研究正确。
- 三类处置都靠触发词或结构模式起步，再靠 ground test 兜底；完全无材料可依时落 `unclassified` 保留
  （保守方向：宁可留一句，也不错删）。
- 若研究记录缺失，只能退化为 `partial` 并说明，不会编造判据。
- `examples/` 是合成示例，不是官方案例；本题 `output_contract` 字段名以 case 文件为准。

<!-- platform-verbatim attempt=162896 -->
```json
{
  "status": "scored",
  "execStatus": "completed",
  "score": 66.08,
  "outcome": "partial",
  "resultsJson": {
    "harbor_errors": 0,
    "harbor_reward": 0.6608,
    "harbor_score": 66.08000000000001,
    "harbor_status": "scored",
    "score_percent": 66.08
  },
  "scoringDetails": {
    "gradable": true,
    "playground_score": 66.08,
    "summary": "Received and graded in full. Solid — refine for a more complete and rigorous solution.",
    "total_score": 66.08
  },
  "scoringState": {
    "state": "final",
    "scoreIsFinal": true,
    "scoreMax": 100,
    "zeroReason": null
  },
  "execLog": null,
  "createdAt": "2026-12-14T15:44:42+00:00",
  "updatedAt": "2026-12-14T19:08:34+00:00",
  "查询命令": "playground status --attempt-id 162896 --json"
}
```
<!-- /platform-verbatim -->
