# SUBMISSION — v2.0.0-防御审计（去除稿件中的冗余防御性表达）

| 项 | 内容 |
| --- | --- |
| 挑战 ID | `challenge-44dab433` |
| 题目 | 去除稿件中的冗余防御性表达 |
| 方向 | 下游质量闸门：改稿后按 D1–D4 四条不变式审计并就地修复，逐条留痕，支持 `--audit` 复核任意初稿 |
| 父版本 | `v1.0.0-探针`（attempt 138129，evaluation_error 未出分） |
| 落点 | `outputs/SKILL.md`（Harbor 挂载 `/skills/weekly-skill`，入口 `/app/submission/SKILL.md`） |
| Attempt ID | `162897` |
| 状态 | scored（`scoringState.state: final`，`scoreIsFinal: true`，`harbor_status: scored`） |
| 得分 | 62.63 / 100（已出分） |
| 提交时间（北京时间 / Asia/Hong_Kong） | 2026-12-14 23:44 |
| 出分时间（北京时间） | 2026-12-15 03:28 |
| 查询时间（北京时间） | 2026-12-16 14:20 |
| 评语 | Received and graded in full. Solid — refine for a more complete and rigorous solution. |
| 提交命令 | `playground submit --challenge-id challenge-44dab433 --bundle work\B-final.zip --raw-messages work\traces-44dab433\dirB-raw-messages.jsonl --model deepseek-v4.1-flash-1017 --harness playground-cli` |
| 提交标识 | `harness: playground-cli`，`modelTag: deepseek-v4.1-flash-1017`，`detail: Submitted by @paper2arm/playground-cli 0.1.61.` |
| 包 | `bundle_sha256: d62ce4bebc0c5efa012a9947b134ec6950fb1645745c3f71931811443bb03d0a`，27 文件，30541 字节 |
| 查询命令 | `playground status --attempt-id 162897 --json` |

# 好任务

**面向的任务**：已经写完的论文讨论里混进了几类「多余的谨慎」——先立普遍结论再否认、把材料从未
报告的干扰因素说成可能推翻结果、以及没有材料依据的泛泛退让。本 Skill 面向**改稿之后的质量审计与就地修复**。

- **适用对象**：只要把已成型讨论过一遍闸、逐条确认「每条改动都站得住」的科研作者及其 Agent。
- **典型输入**：`case.json`（指名成稿、研究记录、编辑要求）+ `task.md` + `materials/`；
  也可用 `--audit <draft>` 对任意既有初稿单独复核。
- **期望产出**：`discussion.md`（修复后正文）+ `result.json`（`case_id`、`result.text`、`evidence`、
  `status`、`uncertainties` 与 `output_contract` 全字段）+ `audit_report.json`（逐条审计表）。
- **明确不处理**：不判断记录里的事实是否成立；不新增实验；不联网；不在正文后附来源表或自评表。

**为什么值得做**：题面把主要改动可复核单列为一个维度——作者要知道「哪些地方改了、为什么改」。
靠感觉删句无法回答这个问题。把每个删除绑到一条不变式和一个材料依据，作者才能逐条复核，
也让「必要限定被误删」这种最严重的失败有可核的兜底（D4）。

# 好作品

**设计**：单入口、一条命令，外加一个 `--audit` 复核模式。`SKILL.md` 说明运行契约与失败处理；
`references/audit-invariants.md` 是四条不变式的判据；`scripts/run.py` 是完整管线。

**入口与分工**：

| 文件 | 职责 |
| --- | --- |
| `SKILL.md` | 挂载点、`/input` `/app/work` `/app/output` 契约、规则与失败处理 |
| `references/audit-invariants.md` | D1–D4 的症状、记录判据与修复动作 |
| `scripts/run.py` | 读取 → 审计 → 就地修复 → 交付核验 → 契约预填；`--audit` 单稿复核 |

**主要步骤与判断规则**：

1. **读取** `case.json`（或 `input.json`）、`task.md`，以及 case 指名或 `materials/` 下的全部文本材料。
2. **审计**成稿的每句，跑四条不变式：
   - **D1 无据疑虑**——疑虑指向材料从未报告的因子 → 删除该句；
   - **D2 先立后否**——同句内普遍化主张 + 否认 → 整句删除；
   - **D3 空泛退让**——无材料依据的泛泛谨慎 → 删除该句；
   - **D4 边界丢失**——原稿本有的限制/阴性结果在修复后不见了 → 只报告，标 `partial`。
3. **就地修复** D1–D3，每条动作连不变式编号、定位与依据写入 `audit_report.json`。
4. **交付核验**：`discussion.md`、`result.json`、`audit_report.json` 必须存在且可解析；正文是原稿子序列。
5. **契约预填**：复制 `output_contract` 全字段，缺字段标 `draft`，不留占位符。

**复用**：输入契约只有「case.json + task.md + materials」。`--audit` 让同一套不变式可直接复核任意初稿，
退出码 0 干净 / 1 有违规 / 2 缺输入，便于接进自动化。

# 好效果

**实际做过的验证**（只写做过的）：

- 合成示例 `examples/example-c02`（催化剂转化率评价）：`python scripts/run.py` 退出码 0，
  审计出 D2（先立后否）与 D1（无据疑虑）各一条并就地修复，`audit_report.json` 中
  `passed=true`（D1–D3 修完、无 D4）。
- 用仓库里 v1.0.0 探针的真实夹具复跑：主发现、阴性结果、限制、建议逐字保留；
  `set_up_then_deny`、`unfounded_doubt`、`empty_caveat` 分别命中。
- `python scripts/selfcheck.py` → **PASS 21/21，退出码 0**。断言覆盖：D1/D2/D3 各被检出；每条 finding
  带 `invariant`+`locator`+`basis`；数字/CI/阴性结果/限制/建议逐字存活；正文无杜撰句；
  `--audit` 对干净稿退出 0、对脏稿退出 1；缺稿时仍落 `outcome=failed` 的 `result.json`。

**仍会失败或有限制**：

- 审计判「措辞归属」，不判事实真伪：它证明改动仍在材料内，不证明研究正确。
- D1–D3 按**整句**修复（这些稿里疑虑/主张/退让各成一句），不做子句缝合以免产生残句；
  真的丢了边界由 D4 兜住并标 `partial`。
- 若研究记录缺失，只能退化为 `partial` 并说明，不会编造判据。
- `examples/` 是合成示例，不是官方案例；`output.sample/` 不是正式成绩。

<!-- platform-verbatim attempt=162897 -->
```json
{
  "status": "scored",
  "execStatus": "completed",
  "score": 62.63,
  "outcome": "partial",
  "resultsJson": {
    "harbor_errors": 0,
    "harbor_reward": 0.6263,
    "harbor_score": 62.629999999999995,
    "harbor_status": "scored",
    "score_percent": 62.63
  },
  "scoringDetails": {
    "gradable": true,
    "playground_score": 62.63,
    "summary": "Received and graded in full. Solid — refine for a more complete and rigorous solution.",
    "total_score": 62.63
  },
  "scoringState": {
    "state": "final",
    "scoreIsFinal": true,
    "scoreMax": 100,
    "zeroReason": null
  },
  "execLog": null,
  "createdAt": "2026-12-14T15:44:53+00:00",
  "updatedAt": "2026-12-14T19:28:24+00:00",
  "查询命令": "playground status --attempt-id 162897 --json"
}
```
<!-- /platform-verbatim -->
