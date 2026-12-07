# CHANGELOG

## v1.2.0-归并复交

归因父版本：v1.0.0-探针（attempt 137450，终分 67.6667）。
机制底稿：v1.1.0-归并溯源（attempt 148315，`evaluation_error` / `JudgeUnavailable`，未形成分数）。

### 为什么复交

v1.1.0 的平台字段：`STANDALONE_INGRESS` 记录 `copied: true`、`files: 7`、`canonical_path: /app/submission`，即包已被评测系统接收并复制到位，入站没有被拒；失败在下一步 `Standalone evaluation failed: JudgeUnavailable`，`verifier return_code=1`、`timed_out=False`，判官没有启动，三个案例一个都没跑。同一时间窗内本账号另一道题的 attempt 148318（不同挑战、不同包）报出一模一样的 `JudgeUnavailable`，同批次 attempt 148320 正常出分（52.3333）。因此这是平台侧时间窗故障，不是包内容被判不合格，v1.1.0 的归并溯源机制在归因表里仍是「还没碰过」。本份原样复交同一机制，不改方向、不缩水、不加新东西。

### 机制改动：零

`SKILL.md`、`scripts/run.py`、`scripts/merge.py`、`resources/field_map.json`、`examples/minimal-example.md` 与 v1.1.0-归并溯源逐字节相同（本地 `diff` 无差异）。逻辑、规则号、字段名、输出结构、退出码语义一律未动；`merge.py` 里 `evidence_records.method.version` 的字符串值也原样保留为机制底稿的版本标识，不做版本号改写，以保证机制真的一字未改。

### 唯一改动：打包级复查与文档

1. 包体检复查（v1.2.0 目录）：8 个 UTF-8 文本文件（包体为其中 7 个，`SUBMISSION.md` 不入包）、合计约 140KB、无符号链接、无二进制、无非 UTF-8 字节；代码与资源里除 Harbor 固定路径 `/app/work`、`/app/output`、`/skills/weekly-skill` 外没有写死的本机路径。未发现需要修的打包级风险，故未改任何脚本行。
2. `CHANGELOG.md` 重写为本份条目（本文件）。
3. `README.md` 更新版本号与父版本关系，正文里的机制说明保持不变。
4. `SUBMISSION.md` 更新版本号、父版本关系、平台健康检查与守成夹具退出码。

### 守成（本机，夹具标明 EXAMPLE，不进提交包、不进期次仓库）

10 组夹具、16 次脚本运行（父版本 4 次、本份 12 次），退出码全部为 0，v1.1.0 SUBMISSION.md 记录的每条断言均复核通过，含：

- `examples/minimal`：`case_id` 不变、DOI 精确归并身份与成员和父版本一致、`status` 仍 `partial`、`record_count` 2、`raw_record_count` 4、`merged_away_count` 2；本份多出 `dedup_decisions`/`coverage`/`conflicts`/`provenance`/`review_queue`/`method.boundary`。
- 失败夹具 1（去重）：父版本 2 条 → 本份 1 条，`DEDUP-TITLE-AUTHOR-YEAR`，`merged_away_count` = 1。
- 失败夹具 2（冲突）：`conflicts[]` 一条 `CONFLICT-PRIORITY`，`year_semantics` 为 print/journal_year，`delta_years` 1，保留值 2020。
- 失败夹具 3（覆盖）：`single_db_only` 含仅 EuropePMC 那篇并写明库名；`missing_fields_by_db` 与三库实际字段一致；`expected_missing` 含 `pubmed`。
- 灰区夹具：不合并，`dedup_review[]` 一条 `DEDUP-ARBITRATE`，两篇都还在 `records` 里。
- 降级夹具：`degraded_sources[]` 一条，`coverage.per_db.publisher.parse_failure_count` = 1，其余照常归并。
- 缺 `case.json`：结果文件仍在，`status` 不是 `complete`。
- 确定性：`minimal` 连跑 3 次，`result.json` 逐字节相同。
- 归并失败注入：`merge.py` 换成抛错版本时退出码 0、`status` `partial`、`notes` 有 `merge_failed`、产物退回父版本形状（无 `coverage`/`dedup_decisions`/`provenance`）。

未做（仍然是本技能的边界）：各库检索语法编排与在线检索、全文阅读、全球新颖性或最新发表断言、对某库真实全量覆盖的推断。
