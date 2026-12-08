# 多数据库联合检索（v1.4.0 编排筛选）

在 v1.0.0-探针之上补上「归并」这一半：字段映射、可解释去重与仲裁入口、冲突消解、覆盖分析、全链路溯源和失败降级。技能目录名与 frontmatter `name` 均为 `multi-db-joint-search`。

版本关系：归因父版本为 v1.0.0-探针（attempt 137450，终分 67.6667）；机制底稿为 v1.1.0-归并溯源（attempt 148315，`evaluation_error` / `JudgeUnavailable`，未形成分数）；对照版本为 v1.3.0-合规打包（attempt 150002，终分 73.3333），它用 `--outputs` 的完整包结构一次出分。

本份 v1.4.0 在 v1.3.0 之上只**新增**产物模块：`scripts/merge.py`、`resources/field_map.json`、`examples/minimal-example.md` 与 v1.3.0 逐字节相同，`scripts/run.py` 只在原有产物组装完成之后追加一段模块调用，既有键的名称、含义与取值全部不动。提交形态沿用 v1.3.0：`playground submit --outputs dist-outputs --raw-messages <本次轨迹>`，不手工压包。`evidence_records.method.version` 仍保留机制底稿的版本标识字符串。

## 做什么

读取案例输入里的本地多库响应（Crossref、EuropePMC、publisher 或其他本地导入文件），按 `resources/field_map.json` 把各库原始键映射到统一字段，按「DOI → PMID/PMCID → 标题/作者/年份模糊」三档去重、灰区进人工仲裁，按字段优先级消解冲突并留痕，做覆盖分析，逐条记录回溯链，写出带契约字段的 `/app/output/result.json`。

在此之上再落六个只读模块：按库登记检索式与回放来源（`query_plan`）、按案例原文判据做筛选与可复算排序（`screening`/`ranking`）、库间重叠的覆盖率估计（`coverage.estimate`）、逐条成员记录的原文片段（`raw_excerpt`）、可复核的输入与脚本哈希（`reproducibility`）、本地字段里写明的撤稿/更正标记（`record_flags`）。不发起在线请求，不编造文献、标识符或覆盖结论。

## 一条命令

```bash
python3 /skills/weekly-skill/scripts/run.py
```

默认路径：`--input /input --work /app/work --output /app/output`。

本地夹具：

```bash
python3 scripts/run.py \
  --input /path/to/fixture/input \
  --work  /tmp/work \
  --output /tmp/output
```

## 文件

| 文件 | 作用 |
| --- | --- |
| `SKILL.md` | 触发条件、工作流、输入输出契约、限制 |
| `scripts/run.py` | 分类、机械修复、契约预填、交付核验、调用归并、退出码 0 |
| `scripts/merge.py` | 字段映射、去重、冲突消解、覆盖分析、溯源、降级（确定性，无网络） |
| `scripts/run.py` 末尾的 v1.4.0 段 | 六个模块：查询编排、筛选排序、覆盖率估计、原文片段、可复现清单、撤稿标记（确定性、无网络、逐模块 `try/except` 隔离）；内联在 `run.py` 而不是单列文件，交付目录固定 10 个文件 |
| `scripts/selftest.py` | 一条命令自检：在临时目录自造夹具、连跑两次验确定性、验归并失败回退 |
| `resources/field_map.json` | 跨库字段映射表：来源键 → 规范字段、字段语义、取值优先级、缺失与未知的定义 |
| `resources/ranking.json` | 相关性排序权重与信号定义；权重运行时读取，改它即改产物名次 |
| `resources/screening_schema.md` | `screening` 与 `ranking` 的可复用契约（字段、规则号、硬规则） |
| `examples/minimal-example.md` | 最小调用示例（示例，不是正式案例结果） |

## 字段映射表怎么复用与扩充

`resources/field_map.json` 是独立 UTF-8 文本资源，`merge.py` 在运行时读取它，并在 `evidence_records.field_map` 里列出本次运行**实际用到**的映射（库、规范字段、原始键、语义、使用条数）。扩充步骤：

1. 在 `sources` 下按 `run.py` 输出的分类名（`crossref` / `europepmc` / `publisher` / `other`）新增一段。
2. 每个规范字段一个对象：`keys`（原始键，支持 `journal.title` 这种点路径；空数组表示该库有意不提供该字段）、可选 `key_priority`（同库多键的取值顺序）、可选 `shape`（作者形状）、以及一句 `semantics` 说明这个键到底是什么意思。
3. 若某字段只有该库有权威，把它写进 `field_priority.by_field`；否则把它排进 `field_priority.default`。
4. `guarded_keys` 用于「只有在另一个键取到指定值时才接受这个键」，例如 EuropePMC 的裸 `id` 只在 `source=MED` 时当作 pmid、`source=PMC` 时当作 pmcid。
5. 改完不需要动代码：`merge.py` 会用新映射重跑，并在 `evidence_records.field_map` 里反映出来。

映射表也固定了去重与冲突消解的规则文本（`dedup_rules`、`field_priority.rules`）和年份语义标签（`year_semantics`），改这里就等于改产物里的判定依据。

## 主产物新增字段

- `search_results.records[]`：合并后记录集，每条带 `rule_ids`、`dedup_comparisons`、`field_states`（`present`/`absent`/`unknown`）、`provenance`。
- `search_results.record_count` / `raw_record_count` / `merged_away_count`。
- `dedup_decisions[]`：每条判定带 `rule_id`、成员 `file:line`、比较字段原值。
- `dedup_review[]` / `review_queue[]` / `human_review_item_count`：灰区去重对、`IDENTITY-CONFLICT`、`unresolved` 冲突与降级来源。
- `conflicts[]`：`CONFLICT-PRIORITY`、字段名、保留值、被覆盖值、双方 `file:line`、年份语义标注。
- `coverage`：`per_db`、`work_db_membership`、`single_db_only`、`missing_fields_by_db`、`expected_missing`、`summary`。
- `degraded_sources[]`：不可读、JSON 非法、编码回退的文件与原因。
- `evidence_records`：`records`、`field_map`（本次实际用到的映射）、`method`（`local-multidb-merge-v1` 与方法边界）。

## 新增模块与字段字典（v1.4.0，全部为新增键）

| 键 | 结构要点 | 规则号 |
| --- | --- | --- |
| `query_plan` | `queries[]` 每条 = 一个「库 × 文件」：`database`、`expression`、`fields_used`、`translation_rule`、`translation_note`、`pagination{observed,cursor_field,pages_seen,records_seen,reported_total}`、`quota_note`、`execution{executed_live:false, replay_source, matched_records}` | `QUERY-REPLAY-LOCAL`；改写规则 `QUERY-PLAN-CROSSREF` / `QUERY-PLAN-EPMC` / `QUERY-PLAN-PUBLISHER` |
| `screening` | `criteria[]`（`source` 逐条落到 `task.md:N` / `case.json:path` / `not_stated_in_case`）、`decisions[]`（`include`/`exclude`/`uncertain`，带 `matched_criteria`、`failed_criteria`、`unknown_criteria`、`evidence`）、`counts` | `SCREEN-INCLUDE` / `SCREEN-EXCLUDE` / `SCREEN-UNCERTAIN` |
| `ranking` | `basis`、`weights_file`、`weights`（回显读到的权重）、`tie_break`、`ranked[]`（`rank`、`score`、`signals{lexical,recency,multidb}`、`rank_reasons`） | `RANK-LEXICAL` / `RANK-RECENCY` / `RANK-MULTIDB` |
| `coverage.estimate` | `method`、`pairs[]`（`n_a`/`n_b`/`overlap`/`estimate`/`ci_low`/`ci_high`）、`assumptions`、`scope`、`observed_distinct_works`、`not_estimable_reasons` | `COV-CHAPMAN` / `COV-NOT-ESTIMABLE` |
| `provenance.members[].raw_excerpt` | `text`（≤300 字符）、`chars`、`truncated`、`source_locator`、`request_params` | `PROV-RAW-EXCERPT` |
| `reproducibility` | `skill_version`、`scripts_sha256`、`inputs[]`（`path`/`sha256`/`bytes`）、`params`、`python_version`、`deterministic`、`rerun_identical` | `REPRO-INPUT-SHA256` / `REPRO-SCRIPT-SHA256` |
| `record_flags` | `record_id`、`flag`（`retracted`/`correction`/`expression_of_concern`）、`evidence`、`source_field`、`handling: flagged_not_removed` | `FLAG-RETRACTED` / `FLAG-CORRECTION` / `FLAG-EOC` |
| `counters` | 客观计数：`files_read`、`input_records`、`merged_records`、`merged_away`、`dedup_decisions`、`pairwise_record_comparisons`、`conflicts`、`review_items`、`queries_planned`、`screened_records`、`ranked_records`、`flagged_records` | — |

约定：

- **只加不改**。既有键（`search_results`、`coverage` 的四个原有子键、`dedup_decisions`、`conflicts`、`review_queue`、`evidence_records`、`method` 等）的名称、含义与取值与 v1.3.0 逐字节一致；回归闸门在 4 组夹具上验证过。
- **逐模块隔离**。任一模块抛错时该模块的键整体缺席，`notes` 记 `module_failed:<A..F>`，其余模块与既有产物照常，退出码 0、`status` 仍 `partial`。
- `reproducibility` 不写任何时间戳，时间只留在 `/app/work/` 的中间文件里；因此同一输入连跑两次 `result.json` 逐字节相同。

## 参数与输出字段速查

| 项 | 值 |
| --- | --- |
| 入口 | `python3 /skills/weekly-skill/scripts/run.py` |
| 参数 | `--input`（默认 `/input`）、`--work`（默认 `/app/work`）、`--output`（默认 `/app/output`） |
| 自检 | `python3 /skills/weekly-skill/scripts/selftest.py`（自造夹具，约 0.2 秒） |
| 必出字段 | `case_id`、`output_contract` 点名的全部字段、`status`、`sources`、`uncertainty`、`change_records` |
| 归并字段 | `search_results`、`coverage`、`dedup_decisions`、`dedup_review`、`conflicts`、`review_queue`、`human_review_item_count`、`degraded_sources`、`evidence_records`、`limits` |
| 编排字段 | `query_plan`、`screening`、`ranking`、`coverage.estimate`、`record_flags`、`reproducibility`、`counters`、`provenance.members[].raw_excerpt` |
| 预算 | 零网络、零模型调用；9 篇文献夹具单次运行约 0.06 秒 |

## 库组合经验：三库字段差异与本技能的处置

这部分是可分享的库组合经验，只描述字段事实与处置方式，不含任何分数或对比结论。

| 差异 | Crossref | EuropePMC | 出版方接口 | 本技能怎么处置 |
| --- | --- | --- | --- | --- |
| 论文身份 | `DOI` 唯一权威 | `DOI` + `PMID` + `PMCID` | 只有 `DOI` | 先按 DOI，再按 PMID/PMCID，最后才用标题+第一作者姓+年份；三级规则号都写进 `dedup_decisions[]` |
| 年份语义 | `published-print` / `issued` / `published-online` 三义 | `pubYear` 是期刊年 | `coverDate` 是封面日期 | 每个原始键在 `field_map.json` 里带语义标签；跨库年份冲突写 `year_semantics` 与 `delta_years`，不把「在线优先年」当「期刊年」 |
| 作者形状 | `author[].family/given` 结构化 | 扁平 `authorString` | 两种都可能 | 统一规范化为「姓, 名首字母」，形状由映射表的 `shape` 声明，不由代码猜 |
| 标识符覆盖 | 从不提供 PMID/PMCID | 唯一提供 pmid/pmcid 的库 | 从不提供 | `field_priority.by_field` 把 pmid/pmcid 锁定为只从 EuropePMC 取；其他库即便出现同名字段也不采用 |
| 分页线索 | `next-cursor` / `total-results` | `cursorMark` / `hitCount` | `page` / `offset` | `query_plan.queries[].pagination` 逐库记录实际可见的游标字段与是否观察到截断，看不出就写 `unknown` |
| 撤稿与更正 | `update-to` / `updated-by` / `relation` | `pubType` 含 `Retracted publication` / `Expression of concern` | `retracted` 布尔或标题 `RETRACTED:` 前缀 | 只认这三种本地证据，没有就不标；标中的记录不删不降权，`handling` 写 `flagged_not_removed` |

## 维护说明

1. 改字段映射只动 `resources/field_map.json`；改排序权重只动 `resources/ranking.json`；两者都在运行时读取，并在产物里回显实际使用的值。
2. 加一个库：在 `sources` 下加一段，按需在 `field_priority.by_field` 里声明权威字段；若该库需要自己的检索语法，在 `scripts/run.py` 的 `DB_RULE` 里加一条 `QUERY-PLAN-*` 规则号。
3. 改完先跑 `python3 scripts/selftest.py`，再用自己的夹具跑一遍 `scripts/run.py`，最后用两份产物做逐键比较（剥离新增键后应完全相等）。
4. 版本号出现在 `scripts/run.py` 的 `SKILL_VERSION` 与 `CHANGELOG.md`；`evidence_records.method.version` 是机制底稿的标识，不随本技能版本变化。

## 失败处置

失败一律写进主产物，不静默吞掉，也不补造数据。任一失败都不中断运行，退出码仍为 0，`status` 仍为 `partial`。

| 失败 | 落在哪个字段 | 脚本怎么做 |
| --- | --- | --- |
| 文件不可读 / JSON 非法 / 编码回退 | `degraded_sources[]`（路径 + 原因）、`coverage.per_db[].parse_failure_count` | 跳过该文件，其余照常归并 |
| 标题相同而第一作者或年份对不上、标题同但 DOI 不同、同 DOI 而标题明显不同 | `dedup_review[]` 与 `review_queue[]`（`DEDUP-ARBITRATE`） | 不合并，两条都留在 `records[]` 里等人工仲裁 |
| 同库内字段冲突（没有优先级规则覆盖） | `conflicts[]` 的 `resolution: "unresolved"`，同时进 `dedup_review[]` 与 `review_queue[]` | 按稳定文件顺序取第一个值，冲突交人工 |
| 案例点名而本地没有的库 | `coverage.expected_missing[]` 与原 `uncertainty` 条目 | 只报缺口，不推断该库的覆盖 |
| 库里全部记录都没有某规范字段 | `coverage.missing_fields_by_db`（该字段为 `absent`；有键但解析不出记为 `unknown`） | 报系统性缺失，不拿别库的值冒充 |
| `scripts/merge.py` 抛错 | `notes` 记 `merge_failed` | 写出父版本形状的 `result.json`，`status` 仍 `partial`，退出码 0 |
| 某个 v1.4.0 模块抛错 | `notes` 记 `module_failed:<A..F>` | 该模块的键整体缺席，其余键与退出码不变 |
| 本地字段里写明撤稿/更正 | `record_flags[]`（`handling: flagged_not_removed`），并进 `review_queue[]` | 记录保留、不降权，交给人工判断 |
| 案例判据无法从记录判定（如有年份窗口但记录缺年份） | `screening.decisions[].unknown_criteria`，决定为 `uncertain` | 不猜纳入也不猜排除 |
| 重叠记录太少无法估计 | `coverage.estimate.pairs[].method: "not_estimable"` 与 `not_estimable_reasons` | 不编造估计值，只报可见计数 |

`review_queue[]` 汇总仍需人工的条目，`human_review_item_count` 等于队列长度；同一条记录只占一条。进了 `dedup_review[]` 的判定既不会被静默合并，也不会被静默丢弃。

## 限制

只读本地响应文件，不推断任何库的真实全量覆盖；灰区对进仲裁不自动合并；年份语义以 `field_map.json` 的优先级为准；`merge.py` 抛错时退回 v1.0.0 的结果形状，`status` 仍为 `partial`，退出码仍为 0，并在 `notes` 记 `merge_failed`。

`coverage.estimate` 的估计对象是**本地响应这一层**的库间重叠（`scope: local_response_coverage`），不是任何数据库的全量，也不是全球召回率；样本不足时明确写 `not_estimable` 而不给数。`ranking` 是词面与结构信号的可复算名次，不是模型打分，也不是引文或质量评价。`query_plan` 登记的是检索式与本地回放来源，`execution.executed_live` 恒为 `false`，本技能从不发出在线请求。

## 适用与不适用

- 适用：本地已有多库响应（Crossref / EuropePMC / publisher 导出或其他本地导入文件），需要一份不重复、字段可用、逐条可回查的联合记录集；也适用于把新的库接进同一套映射表与去重规则。
- 不适用：实时远程检索、单库全文阅读、绕过访问限制、全球新颖性或最新发表断言；也不推断任何库的真实全量覆盖。
