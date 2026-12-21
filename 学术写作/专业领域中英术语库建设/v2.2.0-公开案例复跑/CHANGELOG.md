# CHANGELOG

## v2.2.0 (2026-12-21) — 公开案例复跑（在 v2.1.0 增益对照账本基础上）

### 相对 v2.1.0 的新增

- 输入根目录没有 `input.json`/`case.json` 时，逐个运行嵌套的 `cases/*/input.json`，契约产物写到 `/app/output/<case_id>/`。
- 来源卡文件缺失但 `sources.json` 带 `excerpts` 时，用这些摘录作为可读原文，不把来源记成 missing。
- 定位符不是 `file:line` 时，仅当引文恰好出现在唯一一行才回填 `file:line`；多行命中仍走 `locator_present`。
- 案例只有 `scope`、没有 `concept_themes`/`themes` 时，未覆盖范围进入 `pending.json`，不编造条目。
- 维护请求「同一论文 / 不同入口」记为 `same_paper`：按 `work_id` 分组，不把同论文多入口计成独立文献，不新造引文。带「核对」的同论文请求仍走 `check`。
- 自检从 107 条扩到 121 条，覆盖上述五条路径。对照总数仍为闸门臂 22 条全部可追溯、基线臂 31 对中 9 对错配/未授权/不支持。

## v2.1.0 (2026-12-16) — 增益对照账本（在 v2.0.0 证据闸门账本基础上）

### 相对 v2.0.0 的新增（对应 R05/R06/R07 增益与对照）

- 同输入离线对照：`scripts/baseline.py`（同一加载器与抽取器、无任何证据闸门）与 `scripts/run.py` 在同一输入、同一 Python 运行时、同一离线预算下对跑；`scripts/compare.py` 汇总五个示例写入 `examples/comparison/results.json`；每次运行也在 `run-log.json` 与 `result.json` 写 `comparison` 块（基线对数、错配数、未授权来源数、拦截数、可追溯占比、耗时）。
- 实测汇总：五个示例基线臂共列 31 对，其中 9 对为错配/无授权/不支持；闸门臂收 22 条全部可追溯（`traceable_share=1.0`），其余入 `pending.json` 并标明闸门；零额外网络或模型调用。
- 原始输出与人工修订：八件产物原样复制到 `raw/`，`manual-revisions.json` 记 `actor: "none"`、`edits: []`；人工修订按 `actor: "human"` 另记。
- 真实摘录领域示例 `examples/domain-materials/`：中文维基百科（CC BY-SA 4.0）6 张有限摘录卡，8 条达标术语（`specific surface area/SSA`、`吸收/Absorption`、`吸附/adsorption`、`吸着/sorption`、`分子筛`、`沸石/zeolite`、`金属有机框架/MOFs/金属有机骨架`、`朗缪尔方程`），其中 5 条定义句自原文抽取。
- 捕获清洗：允许括号内 `英語：/英语：/英文：/English:` 语言标签；`简写/缩写/简称` 后允许冒号；`又譯/又称` 中文变体拆入 `aliases`；拒绝 `m2/g`/`MPa` 等单位型捕获；去除句首连词/系词（如 `与吸附` → `吸附`）。
- 使用边界抽取：从引文/所在行提取含限定线索（仅/只/通常/适用于/only/typically/…）的子句写入 `usage_boundary`；无此类子句时保留局部用法说明，不编造更广主张。
- 自检扩展到 107 条断言（新增 raw 快照、对照块、领域示例 8 条、别名拆分、单位拒绝）。

## v2.0.0 (2026-12-16) — 证据闸门 × 维护账本（C01/C02/C03 统一流水线）

承接 `v1.1.0-证据闸门`（attempt 162980，70/100）与 `v1.2.0-维护账本`（attempt 162981，62/100），
按题面三公开环节统一为单入口脚本与一套契约字段。

### 新增

- 三模式 `build / audit / maintain` 自动识别（`mode` / `task_type`）；`audit` 逐行重核旧表，
  `maintain` 在 audit 基础上执行 `change-requests.json`。
- 七道有序闸门：在 v1.1.0 五道（`pair_complete / quote_verified / locator_present / scope_recorded /
  concept_match`）之间补齐 `evidence_present` 与 `support_typed`；仅关键词出现不再能立表。
- `support_type`（`definition / bilingual_mapping / term_usage`）与原文定义句抽取（`是指/指的是/定义为/...`、
  `refers to/is defined as/...`）；缩写别名（`简称SSA`）抽取；无定义时留空并标
  `definition_status: not_stated_in_excerpt`，不编造。
- `sources.json` 增加 `work_id / language / link / sha256 / line_count / excerpts`，`excerpts` 保留
  `excerpt_id / quote / locator`；同论文多入口 `same_paper_entries` 不重复计数。
- `changes.json` 增加 `verify / refused / note / check` 动作与 `request_id`、`before/after`、唯一 `id`。
- `run-log.json` 增加 `mode / version_from/version_to / model / tools / network_used / inputs /
  gates_blocked / request_outcomes / dispositions / disposition_coverage / human_revision / limitations`。
- `result.json` 增加 `mode / request_outcomes / ledger_balanced / dispositions / incomplete`，
  `output_contract` 原样保留案例全部键并补 `library_version / files_written`。
- `pending.json` 与 `terms.json` 字段对齐，统一 `term_id/id` 双键，保留 `evidence_ids`。
- 维护请求逐条记账：`check`（复核出 `revise` 或继续保持 pending）、`merge`（保留首行 ID、
  被并方进 `aliases`、`merged_from` 记旧 ID、`before/after`）、`add`（仅本地通过闸门才新增，
  否则 `refused` 并链到已有待补证，不造第二条）、`note`（列出未读来源及影响）。
- 旧表每行恰有一个处置（`retain/merge/revise/hold`），`ledger_balanced` 可核。
- 旧表重复词形（如 `孔容积`）自动折叠入保留行并记 `merge`，不重复收录也不塞 pending。
- `concept_match` 表扩展到吸附/吸收、微孔/中孔/大孔、毛细凝聚/蒸发等机械可判项。
- 三个明确标注的合成示例：`examples/synthetic/build`（建表 6 条）、`audit`（7 行旧表核对）、
  `maintain`（6 条变更请求）与 `hypothesis`（本地引文将待补证转收录）；`scripts/selfcheck.py` 92 条断言（v2.1.0 已扩至 107 条）。

### 变更

- `id` / `term_id` 双键输出，兼容题面示例结构与 v1.1.0 字段名。
- `status = complete` 条件收紧：八件齐备、证据全 `verified`、无未读来源、无未完成事项；
  否则 `partial` 且 `outcome = partial`。
- `sources.json` 与 `evidence.json` 的 schema 升为 v2。

### 修复（相对 v1.1.0 / v1.2.0）

- v1.1.0：`pending.json` 仅有 `id` 无 `zh/en` 完整字段；只配对无定义也算通过；摘要 `summary` 无维护统计。
- v1.2.0：未检查引文是否逐字存在、未要求 locator 行包含引文、概念错配表过窄、`add` 未真正从本地来源找证据。
- 统一解析 `source_index / existing_library / evidence_file / change_requests` 的相对路径
  （相对 case 文件目录或 `/input`），支持嵌套 `materials/` 布局。

### 不做的

- 不联网检索、不声称检索；不做语义级概念裁决；不编造定义、引文、定位符或别名。
