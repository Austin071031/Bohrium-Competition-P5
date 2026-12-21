# term-evidence-gate (v2.2.0) — 专业领域中英术语库建设

方向承接：v1.1.0-证据闸门（A 方向·上游证据真实性，attempt 162980，70/100）与
v1.2.0-维护账本（B 方向·下游版本演进，attempt 162981，62/100），按题面 **C01/C02/C03 三个公开环节**
合并为一条证据优先流水线，同时保留两版的优点：

- 上游：七道闸门（`pair_complete → evidence_present → quote_verified → locator_present →
  scope_recorded → support_typed → concept_match`）决定收录；引文从磁盘重读后做字面子串比对；
  定位符要求该行含引文；未读/访问失败来源不授权任何条目；仅关键词出现不算映射。
- 定义与支持类型：从图中原文定义句（`是指/refers to/...`）抽取 `definition` 并标
  `support_type`（`definition / bilingual_mapping / term_usage`）；引文没有定义就留空并诚实标注，
  不编造。等价抽取 `简称SSA` 为别名；常见复数与 `孔容/孔容积` 变体归并。
- 下游：支持 `mode = build / audit / maintain` 三种输入；保留旧 `term_id`，合并记 `merged_from`
  与去向，`before/after` 入 `changes.json`；维护模式按 `request_id` 逐条记账
  （`check / merge / add / note / same_paper`，`applied / partial / refused`），旧表每行有且仅有一个处置
  （`retain / merge / revise / hold`），`ledger_balanced` 可核。
- 严格契约：`terms.json`（`term_id, zh, en, subfield, definition, usage_boundary, aliases,
  evidence_ids, status, status_reason` 等）、`pending.json`（同字段 + `gate/reason`）、
  `sources.json`（`source_id/work_id/language/link/read_scope/status/excerpts`）、
  `evidence.json`（`evidence_id/term_id/source_id/excerpt_id/quote/locator/support_type/concept_note`）、
  `changes.json`、`run-log.json`（模型/工具/网络/时间/人工修改/限制/处置覆盖）、`summary.md`、
  `result.json`（`case_id` + 原样 `output_contract` 全字段 + 诚实 `partial`）。离线、纯标准库、
  任何输入都退出 0 并落齐八件。

## 快速开始

Harbor 挂载 `/skills/weekly-skill`：

```bash
python3 /skills/weekly-skill/scripts/run.py   # 默认 /input -> /app/work -> /app/output
```

本地三种合成示例（均为 `visibility: synthetic_example`，非官方案例）：

```bash
python3 scripts/run.py --input examples/synthetic/build    --work /tmp/w --output /tmp/out-build
python3 scripts/run.py --input examples/synthetic/audit    --work /tmp/w --output /tmp/out-audit
python3 scripts/run.py --input examples/synthetic/maintain --work /tmp/w --output /tmp/out-maint
python3 scripts/run.py --input examples/synthetic/hypothesis --work /tmp/w --output /tmp/out-hyp
python3 scripts/run.py --input examples/domain-materials --work /tmp/w --output /tmp/out-domain
python3 scripts/compare.py       # controlled baseline vs gated comparison
python3 scripts/selfcheck.py   # 121/121 assertions
```

## 目录

| 文件 | 作用 |
| --- | --- |
| `SKILL.md` | 入口契约、七道闸门、三模式、不做清单、失败处理 |
| `scripts/run.py` | 唯一执行体：读输入 → 逐条验证 → 合并/账本 → 写八件契约产物 |
| `raw/` 与 `manual-revisions.json` | 每次运行保留未改动原始产物副本，并记录人工修订（自动运行为空） |
| `comparison`（`run-log.json`/`result.json`） | 同输入离线对照：无闸门朴素抽取 vs 证据闸门管线 |
| `scripts/selfcheck.py` | 121 条断言：覆盖五示例、改写引文/错行/关键词/空证据/删来源五类变异、幂等、空输入、raw 快照、对照块、摘录回退、scope 主题、同论文入口、多案例根目录、非 file:line 定位与凭证扫描 |
| `references/gating-rules.md` | 闸门顺序、支持类型、机械错配表、合并规则、维护请求决策顺序 |
| `references/output-contract.md` | 八件产物字段契约与 `complete` 成立条件 |
| `examples/synthetic/{build,audit,maintain,hypothesis}/` | 合成示例输入（含旧表 7 行与 6 条变更请求、待补证转收录） |
| `examples/domain-materials/` | 真实中文维基百科摘录（CC BY-SA 4.0）离线包装的材料科学建表示例（8 条达标） |
| `examples/comparison/results.json` | 同输入离线对照记录：无闸门基线臂 vs 证据闸门臂，覆盖五个示例 |
| `SUBMISSION.md` | 题面要求的「好任务 / 好作品 / 好效果」三块说明 |
| `CHANGELOG.md` | v2.2.0 相对 v2.1.0 的变更清单 |
| `GITHUB_URL.txt` | 公开作品链接 |

## 已知限制（如实）

- 概念对应只判 `references/gating-rules.md` 表中的机械错配（方向/量/对象/孔级/吸附-吸收/凝聚-蒸发），
  表外语义错配放行并标"仅按局部原文用法，交人工复核"。
- 定义只从同一引文的定义句抽取；跨句定义或需要改写/概括的定义不生成。
- 仅有单语用法的既有行在 `term_usage` 下保留映射并标 `reverified`/待人工复核，不在自动层判断语义正确性。
- 不联网检索、不声称检索能力；`examples/` 是合成示例，不是官方固定案例答案。
