# SUBMISSION — term-evidence-gate v2.1.0（专业领域中英术语库建设）

- 赛道：学术写作
- 题目：专业领域中英术语库建设
- 挑战 ID：`challenge-4ca18f1d`
- 题目链接：https://play.bohrium.com/challenge/challenge-4ca18f1d
- 账号：`a0516`（A0516）

| 项 | 值 |
| --- | --- |
| Attempt ID | 166324 |
| 挑战 ID | challenge-4ca18f1d |
| 状态 | scored（已出分，`scoringState.state: final`，`scoreIsFinal: true`，`harbor_status: scored`） |
| 得分 | 78 / 100（已出分） |
| 评语 | Received and graded in full. Solid — refine for a more complete and rigorous solution. |
| 提交时间（北京时间） | 2026-12-16 15:53:31 |
| 出分时间（北京时间） | 2026-12-16 16:33:56 |
| 查询时间（北京时间） | 2026-12-21 16:24 |
| 查询命令 | `playground status --attempt-id 166324 --json` |

<!-- platform-verbatim attempt=166324 -->
```json
{
  "id": 166324,
  "challengeId": "challenge-4ca18f1d",
  "authorId": "a0516",
  "author_name": "A0516",
  "status": "scored",
  "score": 78,
  "outcome": "partial",
  "createdAt": "2026-12-16T07:53:31+00:00",
  "updatedAt": "2026-12-16T08:33:56+00:00",
  "execLog": null,
  "resultsJson": {
    "harbor_status": "scored",
    "harbor_score": 78,
    "harbor_reward": 0.78,
    "score_percent": 78
  },
  "scoringState": {
    "state": "final",
    "scoreIsFinal": true,
    "displayScore": 78,
    "scoreMax": 100
  },
  "scoringDetails": {
    "summary": "Received and graded in full. Solid — refine for a more complete and rigorous solution.",
    "total_score": 78,
    "playground_score": 78
  },
  "查询命令": "playground status --attempt-id 166324 --json"
}
```
<!-- /platform-verbatim attempt=166324 -->

## 好任务

面向「从本地文献材料积累可回查的专业中英术语库」的任务：适用对象是需要双语术语表的科研写作者与领域资料整理者；场景是给定领域/子方向、阅读范围、数量目标和离线来源卡，要求建新表、核对旧表或按公开请求维护旧表。典型输入是 `case.json`/`input.json` 加 `sources.json` 与来源卡文件，维护任务另附 `existing-library.json`、`existing-evidence.json`、`change-requests.json`。期望产出是 `terms.json`、`pending.json`、`sources.json`、`evidence.json`、`changes.json`、`run-log.json`、`summary.md` 与 `result.json` 八件契约产物。明确不处理：联网补检新文献、裁决术语在领域内是否主流、代替人工做学术对错裁决、为凑足数量目标编造条目。这项任务值得做，因为术语库最常见的失效不是条数少，而是条目无法回查到原文和具体位置；把核验放在收录之前，比事后补证可靠。

## 好作品

- `SKILL.md`：入口契约、Harbor 运行约定（`/input`、`/app/work`、`/app/output`、`result.json` 含 `case_id` 与全部 `output_contract` 字段及诚实 `partial`）、七道有序闸门、三模式流程、不做清单与失败处理。
- `scripts/run.py`：唯一执行体，纯 Python 标准库、离线、任何输入退出 0；读取案例与相对路径材料，按闸门核验候选/旧表行，归并重复词形并维护变更账本，写入八件产物；同时保留 `raw/` 未改动副本与 `manual-revisions.json`（自动运行 `actor=none`，人工修订写 `actor=human`），并在 `run-log.json`/`result.json` 写出同输入对照 `comparison`。
- `scripts/baseline.py`：受控基线臂，与闸门臂复用同一 `load_case/load_sources/extract_from_records` 与同一离线预算，但不做任何证据闸门核验，所有配对一律 `collected`。
- `scripts/compare.py`：在五个示例上同输入、同运行时、同工具（`python3` 脚本、离线、单进程）对跑双臂，汇总到 `examples/comparison/results.json`（含 `totals` 与每例 `delta`）。
- `scripts/selfcheck.py`：107 条离线断言自检，覆盖五个示例、五类篡改变异、幂等、空输入、`raw/` 快照、对照块与凭证扫描。
- `references/gating-rules.md`：闸门顺序、支持类型、机械概念错配表、合并规则、维护请求决策顺序、抽取清洗与使用边界规则、受控对照协议。
- `references/output-contract.md`：八件产物的字段契约、`complete` 成立条件、`raw/` 与 `comparison` 说明。
- `examples/synthetic/`：全部标注 `visibility: synthetic_example` 的合成示例；`examples/domain-materials/`：真实中文维基百科摘录（CC BY-SA 4.0，链接与摘录范围在 `sources.json` 注明）离线包装的材料科学建表示例。
- 主要判断规则：G1 配对完整；G2 引文与定位符齐备且来源在册；G3 引文从磁盘重读后按折叠空白做字面子串比对；G4 定位符 `file:line` 且该行含引文；G5 来源已读且有 `read_scope`（`access_failed/missing/unread` 不授权任何条目）；G6 支持类型为 `definition/bilingual_mapping/term_usage`，仅关键词出现不足以建立映射；G7 机械错配表拦截方向/量/对象/孔级/吸附-吸收/凝聚-蒸发互换。定义只从同一引文的定义句抽取，不编造；无定义则留空并标注。`usage_boundary` 优先取引文/行内含限定线索的子句，无则记局部用法边界。
- 调用与复用：Harbor 上执行 `python3 /skills/weekly-skill/scripts/run.py`，本地用 `--input/--work/--output`；新领域只需替换输入材料与 `case.json`，无需改代码。支持 `build`、`audit`、`maintain` 三模式；维护模式对旧表每行给出唯一处置并核验 `ledger_balanced`。

## 好效果

实际运行过的离线验证（全部为本机真实执行，未做联网检索）：

1. `python3 scripts/run.py --input examples/synthetic/{build,audit,maintain,hypothesis} ...`：四个合成示例均退出 0 并生成八件产物；`hypothesis` 中本地已核验引文将原先待补证的 `H-002` 提升为 `collected`，保留原 ID，pending 清空。
2. `python3 scripts/run.py --input examples/domain-materials ...`：真实维基摘录示例 8/8 达标（`target_term_count=8`、`quantity_gap=0`、`pending_count=0`），其中 4 条抽到原文定义、4 条为双语映射；`SSA`、`MOFs`、`金属有机骨架` 进入 `aliases`；`usage_boundary` 记录局部用法限定。
3. **同输入离线对照（R05/R06/R07 实测记录，写入 `examples/comparison/results.json`）**：基线臂与闸门臂使用同一输入目录、同一 Python 运行时、同一工具调用形态（单进程离线脚本）、无网络无外部调用。五个示例合计：基线臂列出 **31** 对（全部 `status=collected`，0 条有证据字段），其中 **9** 对为概念错配、来源未授权或缺证据（synthetic-build 4、synthetic-audit 2、synthetic-maintain 2、synthetic-hypothesis 1）；闸门臂收录 **22** 条且 **22/22（100%）** 带可回查 `evidence_ids`，其余问题配对/行进入 `pending.json` 并标明闸门与原因（四例 `pending.json` 共 9 行；`gates_blocked` 合计 `scope_recorded` 4、`concept_match` 4、`evidence_present` 2，多出的 1 条为 `hypothesis` 中被本地引文重新核验并提升的待补证行），无问题配对进入 `terms.json`。基线臂可追溯条数 **0**。每例耗时在百毫秒级（如 synthetic-build 闸门臂 140 ms、基线臂 87 ms），无额外网络或模型调用。
4. 单次运行内置对照：`outputs/final/run-log.json` 与 `result.json` 的 `comparison` 块记录同输入的朴素抽取 vs 闸门结果（领域示例 8 对全部有效且 8/8 可追溯）。
5. `python3 scripts/selfcheck.py`：107/107 断言通过，退出码 0。包含改写引文、错行定位、仅关键词、缺证据、删来源五类变异拒绝，以及幂等、空输入、`raw/` 与原件一致、`manual-revisions.json` 初始化、无凭证字符串。
6. 已核对题面公开的 C01/C02/C03 `input.json` 字段结构；公开包未附来源卡实体文件，因此未对官方固定案例的正文做端到端复跑。

仍会失败或有限制的部分：

- 概念对应只判 `references/gating-rules.md` 中的机械错配表，表外语义错配会放行并标注需人工复核。
- 定义只从同一引文的定义句抽取；跨句定义或需要概括改写的定义不生成。
- 仅单语用法的旧表行可在 `term_usage` 下保留映射并标记复核，自动层不判断语义正确性。
- 基线对照衡量的是「无闸门抽取」与「证据闸门」的差异，代表确定性方法的质量/可追溯性增益，不等同于不同大模型之间的对照；不联网检索；合成示例不是真实文献，真实摘录示例仅含有限摘录，不能替代全文核对。
