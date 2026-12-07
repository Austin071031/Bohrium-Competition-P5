# 多数据库联合检索（v1.3.0 合规打包）

在 v1.0.0-探针之上补上「归并」这一半：字段映射、可解释去重与仲裁入口、冲突消解、覆盖分析、全链路溯源和失败降级。技能目录名与 frontmatter `name` 均为 `multi-db-joint-search`。

版本关系：归因父版本为 v1.0.0-探针（attempt 137450，终分 67.6667）；机制底稿为 v1.1.0-归并溯源（attempt 148315，`evaluation_error` / `JudgeUnavailable`，未形成分数），包形态底稿为 v1.2.0-归并复交（attempt 149102，同一失败）。本份 v1.3.0 的 `scripts/run.py`、`scripts/merge.py`、`resources/field_map.json`、`examples/minimal-example.md` 与 v1.2.0 逐字节相同，机制零改动；本份只做两件事：按平台 `required_paths` 交付完整包结构（不再手工重压 zip），并在 `SKILL.md`/`README.md` 补齐失败处置与映射表复用说明。因此 `evidence_records.method.version` 仍保留机制底稿的版本标识字符串。

## 做什么

读取案例输入里的本地多库响应（Crossref、EuropePMC、publisher 或其他本地导入文件），按 `resources/field_map.json` 把各库原始键映射到统一字段，按「DOI → PMID/PMCID → 标题/作者/年份模糊」三档去重、灰区进人工仲裁，按字段优先级消解冲突并留痕，做覆盖分析，逐条记录回溯链，写出带契约字段的 `/app/output/result.json`。不发起在线请求，不编造文献、标识符或覆盖结论。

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
| `resources/field_map.json` | 跨库字段映射表：来源键 → 规范字段、字段语义、取值优先级、缺失与未知的定义 |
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

`review_queue[]` 汇总仍需人工的条目，`human_review_item_count` 等于队列长度；同一条记录只占一条。进了 `dedup_review[]` 的判定既不会被静默合并，也不会被静默丢弃。

## 限制

只读本地响应文件，不推断任何库的真实全量覆盖；灰区对进仲裁不自动合并；年份语义以 `field_map.json` 的优先级为准；`merge.py` 抛错时退回 v1.0.0 的结果形状，`status` 仍为 `partial`，退出码仍为 0，并在 `notes` 记 `merge_failed`。

## 适用与不适用

- 适用：本地已有多库响应（Crossref / EuropePMC / publisher 导出或其他本地导入文件），需要一份不重复、字段可用、逐条可回查的联合记录集；也适用于把新的库接进同一套映射表与去重规则。
- 不适用：实时远程检索、单库全文阅读、绕过访问限制、全球新颖性或最新发表断言；也不推断任何库的真实全量覆盖。
