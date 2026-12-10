# v1.2.0-归并复交

| 项 | 值 |
| --- | --- |
| 挑战 ID | challenge-5c918ff0 |
| Attempt ID | 149102 |
| 方向 | 归并复交（字段映射 / 可解释去重与仲裁 / 冲突消解 / 覆盖分析 / 全链路溯源 / 失败降级 / 方法边界）——与机制底稿 v1.1.0 完全一致，机制零改动 |
| 归因父版本 | v1.0.0-探针（attempt 137450，终分 67.6667） |
| 机制底稿 | v1.1.0-归并溯源（attempt 148315，`evaluation_error` / `JudgeUnavailable`，未形成分数） |
| 本地检查前退出码 | 0 |
| 本地检查后退出码 | 0 |
| 状态 | evaluation_error |
| 得分 | evaluation_error |
| 查询命令 | `playground status --attempt-id 149102 --json`（2026-12-10 16:27 北京时间复核，状态与得分未变） |

<!-- platform-verbatim attempt=149102 -->
status：pending_review
score：0（外层；不计为 0 分）
resultsJson.harbor_status：evaluation_error
resultsJson.harbor_errors：0
resultsJson.harbor_score：null
scoringState.state：failed
scoringState.scoreIsFinal：false
non_scored_subtype：（空）
scoringState.zeroReason：（空）
scoringDetails.summary：（空）
createdAt：2026-12-07T02:34:24+00:00（2026-12-07 10:34 北京时间）
updatedAt：2026-12-07T03:04:24+00:00（2026-12-07 11:04 北京时间）
execLog：
[Harbor Verifier Failure]
[verifier test-stdout]
STANDALONE_INGRESS {"kind": "standalone_submission_ingress", "candidate_roots": ["[internal-path]", "[internal-path]", "/app/outputs", "/workspace/outputs"], "valid_roots": ["[internal-path]", "/app/outputs", "/workspace/outputs"], "canonical_path": "/app/submission", "copied": true, "credential_values_omitted": [redacted]], "source_path": "[internal-path]", "submission_sha256": "ace9911cb5e75e9e29c13c40e329a1a78a7aa5e565ff8e2b01f8843665e2ba88", "files": 7}
Standalone evaluation failed: JudgeUnavailable

[verifier test-stderr]
[harbor] verifier return_code=1
[harbor] verifier timed_out=False
<!-- /platform-verbatim attempt=149102 -->

包再次通过入站（`copied: true`、`files: 7`、`submission_sha256` 为 `ace9911c…`，与 148315 的 `076a9377…` 不同，说明是另一次打包），失败仍在 verifier 侧 `JudgeUnavailable`，`return_code=1`、`timed_out=False`。按字段规则（`harbor_status` 为 `evaluation_error`）记为 evaluation_error，不算已出分，也不算 0 分。两次 `JudgeUnavailable` 跨 34 小时出现在同一道题上，机制仍未获得评测。

## 148315 复查结果（先停条件 2）

提交前查 `playground status --attempt-id 148315 --json`：平台**没有**把它重跑成分，提示词未作废，可复交。

<!-- platform-verbatim attempt=148315 rechecked 2026-12-07 -->
harbor_status：evaluation_error
non_scored_subtype：evaluation_error
score_is_final：false；scoringState.state：failed；score：0
execLog：
[Harbor Verifier Failure]
[verifier test-stdout]
STANDALONE_INGRESS {"kind": "standalone_submission_ingress", "candidate_roots": ["[internal-path]", "[internal-path]", "/app/outputs", "/workspace/outputs"], "valid_roots": ["[internal-path]", "/app/outputs", "/workspace/outputs"], "canonical_path": "/app/submission", "copied": true, "credential_values_omitted": [redacted]], "source_path": "[internal-path]", "submission_sha256": "076a93775e1e851ec766a61030ff9c179d4f5e71939043ebc706e63de5a574d7", "files": 7}
Standalone evaluation failed: JudgeUnavailable

[verifier test-stderr]
[harbor] verifier return_code=1
[harbor] verifier timed_out=False
<!-- /platform-verbatim attempt=148315 -->

attempt 列表：本题只有 2 条 attempt（148315 未终分、137450 出分 67.6667），没有第 3 条被接收的 attempt，没有在途提交，故本次提交数为 1 合法。

## 平台健康检查结论（提交时机）

依据 `playground attempt list --limit 10 --json` 取本账号最近 3 条，逐条查 `playground status --attempt-id ID --json`：

| attempt | 题目 | harbor_status | scoringState | 结论 |
| --- | --- | --- | --- | --- |
| 148320 | 文献研究质量评价（challenge-bace1c46） | scored | final / scoreIsFinal=true / 52.3333 | 正常出分 |
| 148318 | 最新文献发现与追踪（challenge-1e85736f） | evaluation_error | failed | `execLog` 含 `JudgeUnavailable`，updatedAt `2026-12-06T18:24:45Z` |
| 148316 | 文献筛选与智能排序（challenge-2dd1f64c） | 无（未进入沙箱） | failed | 预检格式不匹配（outputs 54 > 50），不扣次数，**不是** `JudgeUnavailable` |

结论：唯一一条含 `JudgeUnavailable` 的记录是 148318，其 `updatedAt` 距本次提交已远超 2 小时；同时段后提交的 148320（不同挑战、不同包）正常出分，说明该错误是时间窗故障且已越过。按提交时机规则 3 的 2 小时新鲜度条件不成立，判为健康窗口，直接提交。

## 与父版本、机制底稿的关系

v1.0.0-探针（137450，67.6667）已打进主产物并原样保留：一条命令 `python3 /skills/weekly-skill/scripts/run.py`、退出码 0、先写 `/app/output/result.json`（带 `case_id` 与该案例 `output_contract` 全部字段，未知字段标 draft，不留 `FILL`）、只读本地文件不发 HTTP、`classify_kind` 与 `walk_records` 的兼容形状、`normalize_doi`、精确 DOI 归组、`source_dbs`/`sources`/`field_sources`、诚实 `partial` 与交付自检。

v1.1.0-归并溯源在这些之上新增（全部落在主产物字段上，本份原样复交）：

- **字段映射表** `resources/field_map.json`：三库 + `other` 的来源键到规范字段映射，含字段语义与取值优先级（Crossref `published-print` > `issued` > `published-online`；EuropePMC `pubYear` 是期刊年；出版方 `coverDate` 是封面日期），作者两种形状统一规范化为 `姓, 名首字母`，并区分缺失 `absent` 与未知 `unknown`。README 写明复用与扩充方法，`evidence_records.field_map` 列出本次运行实际用到的映射。
- **可解释去重与仲裁**：`DEDUP-DOI` → `DEDUP-EXACT-ID` → `DEDUP-TITLE-AUTHOR-YEAR` 依次应用，每条判定进 `dedup_decisions[]`（`rule_id`、成员 `file:line`、比较字段原值）；灰区（标题相同而作者/年份对不上、标题相同而 DOI 不同、同 DOI 而标题明显不同）不合并，进 `dedup_review[]` 与 `review_queue[]`（`DEDUP-ARBITRATE`）。
- **冲突消解**：`conflicts[]` 按字段优先级取值，`rule_id` = `CONFLICT-PRIORITY`，带保留值、被覆盖值、双方 `file:line`；年份冲突相差不超过 1 且语义不同时标注 `year_semantics`；无规则覆盖的冲突标 `unresolved` 并进复核；不再有 first-non-empty-wins 不留痕。
- **覆盖分析** `coverage`：`per_db`、`work_db_membership`、`single_db_only`、`missing_fields_by_db`、`expected_missing`（父版本 `missing_database` 逻辑搬入并保留原 uncertainty 条目）。
- **全链路溯源**：每条记录带 `provenance`（`trace_chain` 沿「库—文件—原始记录—字段映射—去重判定—合并规则」逐环）与逐字段 `field_sources`。
- **失败降级**：`degraded_sources[]` + `review_queue[]` + `human_review_item_count`；`merge.py` 抛错时 `run.py` 仍写出父版本形状的 `result.json`，`status` 仍 `partial`，退出码 0，`notes` 记 `merge_failed`。
- **方法边界** `evidence_records.method`：`name` 固定 `local-multidb-merge-v1`；`boundary.not` 四条、`boundary.comparison_objects` 固定三类（`manual multi-database search`、`single-database agent`、`reference manager dedup`）、`boundary.limits` 三条；不写分数。

**本份机制零改动**：`SKILL.md`、`scripts/run.py`、`scripts/merge.py`、`resources/field_map.json`、`examples/minimal-example.md` 与 v1.1.0-归并溯源逐字节相同（`diff` 无差异），`evidence_records.method.version` 的字符串也原样保留。

## 包体检复查

- 包体 = 版本目录减去 `SUBMISSION.md`：`outputs/SKILL.md` 一条且 frontmatter `name` 仍为 `multi-db-joint-search`，另加 `scripts/run.py`、`scripts/merge.py`、`resources/field_map.json`、`examples/minimal-example.md`、`README.md`、`CHANGELOG.md`，共 7 个文件。
- 8 个 UTF-8 文本文件（含不入包的 `SUBMISSION.md`）、合计约 140KB、无符号链接、无二进制、无非 UTF-8 字节；单文件均远小于 500KB，合计远小于 2MB。
- 代码与资源里除 Harbor 固定路径 `/app/work`、`/app/output`、`/skills/weekly-skill` 外没有写死的本机路径；未发现需要修的打包级风险，故未改任何脚本行。
- 一条运行命令仍是 `python3 /skills/weekly-skill/scripts/run.py`；不增加模型请求，不发起任何 HTTP，预算仍是 64 次请求、900 秒、单次响应 16384 token。

## 本地检查（守成）

全部夹具为本机自造、标明 EXAMPLE，不进提交包、不进期次仓库。检查脚本同时跑父版本与本份。

| 夹具 | 检查点 | 父版本退出码 | 本份退出码 |
| --- | --- | --- | --- |
| `examples/minimal` | `case_id` 不变、DOI 精确的两组归并身份与成员与父版本一致、`status` 仍 `partial`；本份多出 `dedup_decisions`/`coverage`/`conflicts`/`provenance`/`review_queue`/`method.boundary`；`record_count` 2、`raw_record_count` 4、`merged_away_count` 2 | 0 | 0 |
| 失败夹具 1（去重） | 父版本 2 条 → 本份 1 条，`DEDUP-TITLE-AUTHOR-YEAR`，`merged_away_count` = 1 | 0 | 0 |
| 失败夹具 2（冲突） | 父版本只记 draft 冲突 → 本份 `conflicts[]` 一条 `CONFLICT-PRIORITY`，`year_semantics` 为 print/journal_year、`delta_years` 1，保留值 2020，`resolution` = priority | 0 | 0 |
| 失败夹具 3（覆盖） | `coverage.single_db_only` 含仅 EuropePMC 的那篇并写明库名；`missing_fields_by_db` 与三库实际字段一致（crossref/publisher 缺 `pmid`+`pmcid`，europepmc 缺 `pmcid`）；`expected_missing` 含案例点名而本地没有的 `pubmed`，原 `missing_database` uncertainty 保留 | — | 0 |
| 灰区夹具 | 标题相同、第一作者姓不同：不合并，`record_count` 2、`merged_away_count` 0，`dedup_review[]` 一条 `DEDUP-ARBITRATE`，`human_review_item_count` ≥ 1，两篇都还在 `records` 里 | — | 0 |
| 降级夹具 | 一个 JSON 故意写坏：`degraded_sources[]` 一条并写明路径与原因，`coverage.per_db.publisher.parse_failure_count` = 1，其余记录照常归并成 1 条 | — | 0 |
| 缺 `case.json` | 结果文件仍在，`status` 不是 `complete`，记录仍归并 | — | 0 |
| EXAMPLE 跨库对照 | 父版本无 `dedup_decisions`/`coverage`；本份每条归并带 `rule_id` 与 `file:line` | 0 | 0 |
| 确定性 | `minimal` 连跑 3 次，`result.json` 逐字节相同 | — | 0,0,0 |
| 归并失败注入 | 把 `merge.py` 换成抛错版本：退出码 0、`status` `partial`、`notes` 有 `merge_failed`、结果退回父版本形状（无 `coverage`/`dedup_decisions`/`provenance`） | — | 0 |

本机共 16 次脚本运行（父版本 4 次、本份 12 次），退出码全部为 0，v1.1.0 SUBMISSION.md 记录的每条断言均复核通过；本地检查前与检查后退出码均为 0。

## 提交

```bash
playground submit --challenge-id challenge-5c918ff0 --bundle submission-arm.zip --raw-messages trace.jsonl
```

`--model` = `deepseek-v4.1-flash-1017`、`--harness` = `dsh`（取自本会话真实轨迹的 `model/selection` 与 harness 标识，不照抄 attempt 148315）。提交包由 dry-run 包清洗而来：删掉 CLI 复制的 `results/` 与 `logs/`，换掉占位 `src/reproduce.py` 与 `independent_characterization_pending`，加入 `native_trace/native_trace.jsonl`（本会话真实轨迹，恰好一份）。不领取 GitHub 公开链接附加分，仓库保持私有。

### 提交结果

| 项 | 值 |
| --- | --- |
| Attempt ID | 149102 |
| 状态 | `evaluation_error`（`harbor_status` = evaluation_error，`JudgeUnavailable`；入站已接收，verifier 未启动） |
| 提交时间 | 2026-12-07T02:34:24Z |
| bundle sha256 | `305bbef84dd487818a0cac51d2ee188e652084530e3681c3e02c9f595c7dd407` |
| bundle bytes | 615294 |
| native trace sha256 | `6e8a79db9558b32256c2dec7ddc23c45774d8a408383d5db5472c7a33a53732b` |
| 入站文件 | `outputs/` 7 个，无 `results/`、无 `logs/` |

本会话只提交 1 次，`playground submit` 只跑一次、未打 `/score`。若本份仍是 `JudgeUnavailable` 而同期其它题正常出分，则停：不再交第 4 次，把 148315 与本份两条 `execLog` 并排交人工判断，指向本题评测配置而非包内容。
