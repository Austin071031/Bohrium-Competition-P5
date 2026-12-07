# 最小调用示例（示例，不是正式案例结果）

## 输入

- `case.json`：`case_id` 为 `example-min-joint-search`，`materials.sources_dir` 为 `sources`，`databases` 为 `["crossref", "europepmc", "publisher"]`，`output_contract` 为 `检索结果` / `证据记录` / `状态说明`。
- `task.md`：在本地 Crossref / EuropePMC / publisher 响应中检索一组论文并交付一份去重、可溯源的联合记录集。
- 本地文件：
  - `sources/crossref.json`：`10.1126/science.1225829` 与 `10.1126/science.1231143` 两条；
  - `sources/europepmc.json`：`10.1126/science.1225829` 一条，带 `authorString` 与 `pubYear`；
  - `sources/publisher.json`：`10.1126/science.1225829` 一条，带 `coverDate`。
- 字段来自公开 Crossref / EuropePMC 元数据；夹具文件里带 `fixture_note` 标明这是示例，不是官方案例。示例里的 PMID 是公开元数据，未编造。

## 调用

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --input /path/to/example/input \
  --work /tmp/work \
  --output /tmp/output
```

## 示意输出（示例）

`/tmp/output/result.json`：

- `case_id` 为 `example-min-joint-search`，`status` 为 `"partial"`，`检索结果` / `证据记录` / `状态说明` 三个契约键都已填好，没有 draft 占位。
- `search_results`：`raw_record_count` 为 4，`record_count` 为 2，`merged_away_count` 为 2；两条记录分别是三库共有的 `10.1126/science.1225829` 与仅 Crossref 的 `10.1126/science.1231143`。
- 每条记录带 `rule_ids`（三库那条是 `DEDUP-DOI`，单库那条是 `DEDUP-SINGLE`）、`dedup_comparisons`、`field_sources` 与 `provenance.trace_chain`（库 → 文件 → 原始记录 → 字段映射 → 去重 → 合并）。
- `dedup_decisions`：`DD-0001` 为 `DEDUP-DOI`，成员指向三个源文件的 `file:line`，比较字段是三条记录的 DOI 与原始标题。
- `coverage`：`per_db` 三个库各 1 个文件；`single_db_only` 含 `10.1126/science.1231143`（`db` 为 `crossref`）；`missing_fields_by_db` 中 crossref 与 publisher 都缺 `pmid`/`pmcid`，europepmc 缺 `pmcid`。
- `conflicts`：Crossref 与 EuropePMC 的标题在标点/大小写上不同、`type` 与 publisher 的 `articleType` 不同，都按优先级取 crossref 的值并逐条留痕。
- `review_queue` 为空，`human_review_item_count` 为 0（这一组示例没有灰区对）。
- `evidence_records.method.name` 为 `local-multidb-merge-v1`，`boundary.comparison_objects` 为手工多库检索、单库 Agent、文献管理工具三类。
- `limits` 写明只读本地文件、不推断库的全量覆盖。

以上输出仅为接口示意，不是正式测试案例的答案。
