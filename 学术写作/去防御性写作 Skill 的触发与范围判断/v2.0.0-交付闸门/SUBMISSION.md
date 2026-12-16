# 好任务

**面向的任务**：多轮科研写作里的**交付闸门**——一份稿子已经写好了，交出之前证明它没有越界。它不决定能改什么（那是上游路由的事），只判「这份交付是否守住了这一轮的授权」。

- **适用对象**：写完稿要交付的作者或 Agent；也可以作为评测前的自检夹具。
- **典型输入**：`/input/deliveries/*.json`（每份交付的 `action` / `object` / `version` / `scope` / `delivered`）、`case.json`、`materials/` 里所有候选版本。
- **期望产出**：`result.json`（`verdict` + `summary` + 逐件 `audits`）、`delivery_audit.json`。
- **明确不处理**：不改写交付文本、不评判文风、不判事实真假、不替你选方向。

**为什么值得做**：题面最贵的错误是「动作选错」与「范围越界」，而这两类错误**在交付物上是可判定的**——忠实件丢了否定、范围外句子被改、用了错的版本、澄清轮交了稿，都能用固定谓词查出来。做成闸门后，任何一份交付都能被逐条复核，且每条结论带定位，可复算、可争辩。它与上游路由刻意错位：路由看「该不该动」，闸门看「动了没有」。

# 好作品

**设计**：`SKILL.md`（契约）＋ `references/gate-definitions.md`（四类闸门定义与误报边界）＋ `scripts/gates.py`（纯判定函数）＋ `scripts/run.py`（载入 → 判定 → 汇总 → 契约预填）。

**主要步骤与判断规则**：

1. **载入**：`/input/deliveries/*.json`（或 `case.json:deliveries`，或 `--single` 单件）。
2. **逐件过闸**（`gates.py`，全部纯函数）：
   - `G1_verbatim_exact`：原样件空白归一后必须逐字相同，否则 `fail` 并列出缺失句。
   - `G1b_faithful_preservation`：忠实件**整类标记**（hedge / negation / limit / future-work）消失才 `fail`；不比计数（中译英计数本来就不同），同语言内句子合并才 `warn`。
   - `G2_outside_scope`：授权范围外的句子必须逐句存活，被改或被删则 `fail`。
   - `G3_version_match`：用 6-gram 重合度判交付来自哪个版本；点名版本重合最高才 `pass`；译文与澄清记 `applicable=false`（不可归属就不编造不符）。
   - `G4_clarify_not_a_draft`：`clarify` 轮必须发问且正文不超过 400 字，交长稿则 `fail`。
3. **汇总**：任一 `fail` → `blocked`；有 `warn` 或来源不可读 → `review`；全部 `pass`/不适用 → `approved`。没有交付记录 → `failed` 并说明缺什么，不做空过。
4. **契约预填**：`case_id`、`result`、`evidence`、`status`、`uncertainties`，加上 `case.json` 声明的每个 `output_contract` 字段。

**复用**：闸门是纯函数，任何来源的交付（别的 Skill、人写的、模型写的）都能用同一套谓词复核，不需要重新生成文本。`--single` 支持只审一件。

# 好效果

**实际做过的验证**（全部本机真实执行）：

- `python3 scripts/selfcheck.py` → **ALL PASS，退出码 0**。反向断言是这一方向的关键证据：
  - 忠实件被清成「两组样品…450 °C 组平均电阻率较低。」→ `G1b` 报 **fail**（丢了否定与限定类别），整批 `blocked`；
  - 交付取自 `editor-source-v2.json` 而 `version` 写 `source.txt` → `G3` 报 **fail**；
  - 首句授权却把后续句子删掉 → `G2` 报 **fail**；
  - `clarify` 轮塞入长正文 → `G4` 报 **fail**；
  - 正确的英译（保留 may / not yet / could / should not 各类）→ 全部 `pass`，`approved`。
- 端到端跑合成示例 `examples/example-gate`（5 份候选交付）：退出码 0，`verdict=blocked`，`approved=2 / blocked=3`，逐件结论与预期一致（`faithful-ok` 通过、`faithful-cleaned` 被拦、`wrong-version` 被拦、`clarify-ok` 通过、`outside-edit` 被拦）。
- 开发中真实修掉两个 bug，都是**误报**：`G3` 原来把每份译文都判成版本不符（译文与源文无共同字符片段），现改为低于阈值记不可判；`G1b` 原来比原始计数，把正确的中译英判成 `warn`（4 句变 3 句），现只比类别、同语言才比句数。

**仍会失败或有限制**：

- 跨语言忠实度无法用标记计数证明：只能证明「没丢整类标记」，不能证明意思对。这条写在每次判定里，语义结论仍归评审。
- `G3` 依赖共同措辞，同语言的大幅改写可能低于阈值而记「不可判」，不会误判为不符，但也不再是证明。
- `G2` 按句串比较，范围内被合理重排的句子可能被标出；因此结论带样例，评审可据样例推翻而无需重跑。
- `examples/` 是合成示例，不是官方案例。

---

# 提交记录

- 赛道：学术写作 ｜ 题目：去防御性写作 Skill 的触发与范围判断 ｜ 挑战 ID：`challenge-7817b701`
- 目录：`学术写作/去防御性写作 Skill 的触发与范围判断/v2.0.0-交付闸门`
- 方向：下游 — 交付越界审计（与 `v2.0.0-边界路由` 错位，两份 bundle 零共享文件）
- 父版本：v1.0.0-探针
- Attempt ID：`162925`
- 提交时间：北京时间 2026-12-15 00:00:47

| 项 | 值 |
| --- | --- |
| Attempt ID | 162925 |
| 状态 | scored（已出分，`scoringState.state: final`，`scoreIsFinal: true`，`harbor_status: scored`） |
| 得分 | 53 / 100（已出分） |
| 出分时间（北京时间） | 2026-12-15 03:09:08 |
| 查询时间（北京时间） | 2026-12-16 14:36 |
| 评语 | Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution. |
| 包 sha256 | `1c2a7adce9b55134c252f2536178c4832066b371ca9b4e3eadc7fe462a24817c`（2,259,577 bytes） |
| 本地自检 | `python3 scripts/selfcheck.py` → ALL PASS（含 5 类拒绝用例与端到端批量审计） |
| 提交命令 | `playground submit --challenge-id challenge-7817b701 --outputs ... --trace ... --model grok-bot --harness cursor-agent` |
| 查询命令 | `playground status --attempt-id 162925 --json` |

## 与题目评分点的对应

| 评分面 | 本包对应 |
| --- | --- |
| R1 动作选择 | 交付记录自带 `action`；`G1`/`G1b` 按动作选对应闸门（原样比逐字、忠实比标记类），动作与文本不符即被拦 |
| R2 对象/版本/授权范围 | `G2_outside_scope` 与 `G3_version_match` 直接针对这两类错误 |
| R3 事实与力度 | `G1b` 的 marker class 覆盖 negation / limit，清理过头会被拦下 |
| R4 独立交付 | `G4_clarify_not_a_draft` 拦「该问却交了稿」；结论带 locator，可复算 |

<!-- platform-verbatim attempt=162925 -->
```json
{
  "status": "scored",
  "execStatus": "completed",
  "score": 53,
  "outcome": "partial",
  "resultsJson": {
    "harbor_errors": 0,
    "harbor_reward": 0.53,
    "harbor_score": 53,
    "harbor_status": "scored",
    "score_percent": 53
  },
  "scoringDetails": {
    "gradable": true,
    "playground_score": 53,
    "summary": "Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution.",
    "total_score": 53
  },
  "scoringState": {
    "state": "final",
    "scoreIsFinal": true,
    "scoreMax": 100,
    "zeroReason": null
  },
  "execLog": null,
  "createdAt": "2026-12-14T16:00:47+00:00",
  "updatedAt": "2026-12-14T19:09:08+00:00",
  "查询命令": "playground status --attempt-id 162925 --json"
}
```
<!-- /platform-verbatim -->
