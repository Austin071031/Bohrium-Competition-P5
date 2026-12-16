# 锚点证据账本 — AI 特征是否构成编辑问题

- 赛道：学术写作
- 题目：AI 特征是否构成编辑问题
- 挑战 ID：`ai-53cb5f80`
- 题目链接：https://play.bohrium.com/challenge/ai-53cb5f80
- 方向：上游候选锚点发现与证据真实性账本
- 父版本：无（与 `v1.0.0-探针`、`v1.0.0-语境边界闸门` 方向正交、零共享文件）
- Attempt ID：`164105`

| 项 | 值 |
| --- | --- |
| Attempt ID | 164105 |
| 挑战 ID | ai-53cb5f80 |
| 方向 | 上游候选锚点发现与证据真实性账本 |
| 状态 | scored（已出分，`harbor_status: scored`，`state: final`，`scoreIsFinal: true`） |
| 得分 | 69.6667 |
| 提交时间（北京时间） | 2026-12-15 16:11 |
| 评语 | Received and graded in full. Solid — refine for a more complete and rigorous solution. |
| 出分时间（北京时间） | 2026-12-15 17:04:21 |
| 查询时间（北京时间） | 2026-12-16 10:58 |
| 查询命令 | `playground status --attempt-id 164105 --json` |

## 好任务

面向科研写作编辑流程的上游环节：确定性脚本先用黄色高亮、批注与候选编号圈出疑似 AI 式表达，
必须先把“原稿实际写了什么、每个候选在哪里、依据能否逐字回查”做扎实，再谈二元判断。典型输入是
带高亮锚点、原生批注、表格和 `candidate_groups` 的 Word 原稿加 `input.json`；期望产出是逐候选
可回查的证据账本与判断（`应修改` / `应保留`）、语境功能、原文依据、边界保护清单与处理方向。
本 Skill 明确不处理：改写原稿、生成改写稿、扩大到候选清单之外的句子、评估平台分数。

## 好作品

入口 `SKILL.md` 规定运行契约（`/input`、`/app/work`、`/app/output`，一条命令
`python3 /skills/weekly-skill/scripts/ledger.py`，仅 Python 标准库）。`scripts/ledger.py` 解析
`word/document.xml` 与 `word/comments.xml` 的段落、表格、黄色高亮和原生批注，按“显式候选清单 →
`candidate_groups` 组映射 → Word 文本/批注中的候选编号 → 剩余高亮按文档顺序编号”发现候选，写出
`candidates.txt` 段落转储和带偏移、前后上下文、批注与分组边界的 `evidence_ledger.json`。随后按
可观察语境功能给出基线判断：句首空泛引导语（值得注意的是，/ 综上所述，）、空泛意义强调判
`应修改` 且只清理引导语本身；定义、适用条件、否定、方法顺序、证据边界、测量互证、比较基线、
带限定语的结果解释判 `应保留`；段内序数枚举合并为一个候选；观察性/相关性研究中的强处方降为
限定表述。所有决定过 fail-closed 门禁：越权修改受保护功能被翻转为 `应保留`，修改范围收窄，越界
候选编号忽略并记入 `uncertainties`。`--stage prepare/finalize` 支持先看账本、再以 `decisions.json`
合并决定；`references/ANCHOR_RULES.md` 给出完整规则与状态表。

## 好效果

用合成示例 `examples/synthetic/`（自建最小 OOXML Word，非 C01–C03，非官方 P01）端到端验证：
`scripts/selftest.py` 54 项断言全部通过。基线运行 8 个候选全部找到锚点、引文逐字可回查、
`status` 为 `成功`；门禁用例中对受保护定义的 `应修改` 被翻转，对引导语的“整段/改写全文”被收窄为
只清理“值得注意的是”，越界编号 C01-99 被忽略并记为 `部分完成`；缺失原稿仍写出含全部契约字段的
`result.json` 且状态为 `失败`；仅高亮无候选清单时能自动顺序编号；观察性研究强处方夹具判
`应修改`。限制：本地无官方固定案例 Word 原稿与冻结标签，以上不是基准分数；纯规则对新颖套话或
跨远距离上下文判断可能保守判 `应保留`，可由 `decisions.json` 或人工复核补判；扫描件与修订痕迹
未做 OCR/修订处理。

<!-- platform-verbatim attempt=164105
status: scored
execStatus: completed
resultsJson.harbor_status: scored
resultsJson.harbor_reward: 0.69666667
resultsJson.harbor_score: 69.666667
scoringState.state: final
scoringState.scoreIsFinal: true
score: 69.6667
outcome: partial
scoringDetails.summary: Received and graded in full. Solid — refine for a more complete and rigorous solution.
execLog: null
createdAt: 2026-12-15T08:11:39+00:00
updatedAt: 2026-12-15T09:04:21+00:00
-->
