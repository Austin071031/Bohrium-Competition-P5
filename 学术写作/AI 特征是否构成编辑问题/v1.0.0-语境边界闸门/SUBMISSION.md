# 语境边界闸门 — AI 特征是否构成编辑问题

- 赛道：学术写作
- 题目：AI 特征是否构成编辑问题
- 挑战 ID：`ai-53cb5f80`
- 题目链接：https://play.bohrium.com/challenge/ai-53cb5f80
- 方向：下游语境功能裁决与不变量边界保护
- 父版本：无（与 `v1.0.0-探针`、`v1.0.0-锚点证据账本` 方向正交、零共享文件）
- Attempt ID：`164112`

| 项 | 值 |
| --- | --- |
| Attempt ID | 164112 |
| 挑战 ID | ai-53cb5f80 |
| 方向 | 下游语境功能裁决与不变量边界保护 |
| 状态 | scored（已出分，`harbor_status: scored`，`state: final`，`scoreIsFinal: true`） |
| 得分 | 67.6667 |
| 提交时间（北京时间） | 2026-12-15 16:18 |
| 评语 | Received and graded in full. Solid — refine for a more complete and rigorous solution. |
| 出分时间（北京时间） | 2026-12-15 17:19:10 |
| 查询时间（北京时间） | 2026-12-21 15:55 |
| 查询命令 | `playground status --attempt-id 164112 --json` |

## 好任务

面向“确定性脚本已圈出候选之后”的下游判别环节：候选集合已固定，必须逐项判断该表达是真正需要
处理的无信息包装，还是承担正式定义、适用条件、否定范围、方法顺序、证据边界、测量互证、比较基线
或段内枚举导航的正常学术表达。典型输入是带黄色高亮、批注和候选分组的 Word 原稿加 `input.json`；
期望产出是逐候选二元判断（`应修改` / `应保留`）、语境功能、必须保护的边界、可回查依据与处理方向。
本 Skill 明确不处理：重新搜索或增删候选、改写原稿、生成改写稿、评估平台分数。值得做是因为官方
评测把“把承担正式定义、方法步骤、适用条件、否定范围或证据边界的候选判为应修改并主张删除或削弱”
定义为严重误伤，当次触发 `R = min(40, R2+R3+R4)`；下游语境裁决与不变量闸门正是防这类误伤并稳住
R1 二元判断的环节。

## 好作品

入口 `SKILL.md` 规定运行契约（`/input`、`/app/work`、`/app/output`，一条命令
`python3 /skills/weekly-skill/scripts/gate.py`，仅 Python 标准库）。`scripts/gate.py` 使用独立
精简 OOXML 读取器解析段落、表格、黄色高亮与原生批注；候选集合只来自显式清单、`candidate_groups`
或未被认领的高亮锚点，不凭空搜索文本。为每个候选读取当前段、前后段与批注，按固定边界矩阵指派
`functional_role`：句首空泛引导语、空泛评价、观察性/相关性研究中的强处方判 `应修改`（只清理引导语
或评价本身，或把强处方降为与设计相称的限定表述）；定义/适用条件/否定、方法顺序、证据边界、测量
互证/比较基线、逻辑衔接、段内序数枚举判 `应保留`。每条判断带 `boundary_contract`、
`protected_content`、`revise_scope` 与 `context` 前后段。接受任何 `应修改` 前运行 fail-closed 不变量
闸门：INV-1 把针对受保护功能的越权改判翻转回 `应保留`；INV-2 把为空、超宽或不等于引导语的修改
范围收窄回锚点内；INV-3 把引导语之后的命题加入保护清单；INV-4 把“改写全文/整段重写”替换为有界
模板并强制保留声明；INV-5 规范应保留方向；越界候选编号被忽略并记入 `uncertainties`。`--overrides`
允许 Agent 提交逐候选决定，但必须过同一闸门。`references/BOUNDARY_MATRIX.md` 给出完整矩阵、
优先级与不变量表。

## 好效果

用合成示例 `examples/synthetic/`（自建最小 OOXML Word，非 C01–C03，非官方 P01）端到端验证：
`scripts/selftest.py` 56 项断言全部通过。基线运行 8 个候选全部定位、`status` 为 `成功`：引导语
（C01-1）与空泛评价（C01-3）判 `应修改`，C01-1 的 `revise_scope` 只有 `值得注意的是，`，其后含
82% 的命题列入 `protected_content`；定义与适用条件、方法顺序、样本与统计显著性边界、比较基线
和段内序数分组判 `应保留` 并各带 `boundary_contract`。越权覆盖用例中，对定义 C01-2 的 `应修改`
被 INV-1 翻转，对引导语的“整段/改写全文”被 INV-2/INV-4 收窄为有界模板，越界编号 C01-99 被忽略
并记为 `部分完成`。缺失原稿仍写出含全部契约字段的 `result.json` 且状态为 `失败`、退出码 1；
观察性研究强处方夹具（C02）判 `应修改`，角色为 `overextended_prescription`。限制：本地无官方
固定案例 Word 原稿与冻结标签，以上不是基准分数；规则对未收录的新颖套话或需结合全篇论证链判断
的候选会保守判 `应保留`，可由 `--overrides` 提交人工决定但仍受闸门约束；扫描件与修订痕迹未做
OCR/修订处理。

<!-- platform-verbatim attempt=164112
status: scored
execStatus: completed
resultsJson.harbor_status: scored
resultsJson.harbor_reward: 0.67666667
resultsJson.harbor_score: 67.666667
scoringState.state: final
scoringState.scoreIsFinal: true
score: 67.6667
outcome: partial
scoringDetails.summary: Received and graded in full. Solid — refine for a more complete and rigorous solution.
execLog: null
createdAt: 2026-12-15T08:15:51+00:00
updatedAt: 2026-12-15T09:19:10+00:00
-->
