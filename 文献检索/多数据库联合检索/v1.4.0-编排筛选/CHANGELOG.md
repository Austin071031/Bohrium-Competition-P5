# CHANGELOG

## v1.4.0-编排筛选

基底：v1.3.0-合规打包（attempt 150002，终分 73.3333，`scoringState.state=final`）。
归因父版本：v1.0.0-探针（attempt 137450，终分 67.6667）。

### 本份做什么

在已出分的 v1.3.0 产物之上**只新增**六个模块，把「按库编排查询」「排序/筛选结果」「覆盖率估计」「原始响应片段」「可复现清单」「撤稿标记」落成主产物字段。机制（`merge.py` 的去重/消解/覆盖/溯源）与 `field_map.json` 一字未改。

| 模块 | 新键 | 规则号 |
| --- | --- | --- |
| A 查询编排 | `query_plan` | `QUERY-REPLAY-LOCAL`；改写规则 `QUERY-PLAN-CROSSREF` / `QUERY-PLAN-EPMC` / `QUERY-PLAN-PUBLISHER` |
| B 筛选与排序 | `screening`、`ranking` | `SCREEN-INCLUDE` / `SCREEN-EXCLUDE` / `SCREEN-UNCERTAIN`；`RANK-LEXICAL` / `RANK-RECENCY` / `RANK-MULTIDB` |
| C 覆盖率估计 | `coverage.estimate` | `COV-CHAPMAN` / `COV-NOT-ESTIMABLE` |
| D 原文片段 | `provenance.members[].raw_excerpt` | `PROV-RAW-EXCERPT` |
| E 可复现清单 | `reproducibility` | `REPRO-INPUT-SHA256` / `REPRO-SCRIPT-SHA256` |
| F 撤稿/更正标记 | `record_flags` | `FLAG-RETRACTED` / `FLAG-CORRECTION` / `FLAG-EOC` |
| 计数 | `counters` | — |

实现内联在 `scripts/run.py` 末尾的 v1.4.0 段（不单列文件，交付目录固定 10 个文件）；`run.py` 的既有语句未改，只在既有产物组装完成之后追加一段模块调用，六个模块各自 `try/except` 隔离。

### 只加不改

- `scripts/merge.py`、`resources/field_map.json`、`examples/minimal-example.md` 与 v1.3.0 逐字节相同（SHA-256 逐个核对）。
- `scripts/run.py` 的既有语句未改，只在末尾追加模块调用；既有字段名、含义、取值一律不动。
- 回归闸门在 4 组夹具（main/minimal/nopairs/noquery）上逐键比较 v1.3.0 与 v1.4.0，剥离允许的新增键后完全相等。夹具放在同一路径下比较时唯一的差异是技能安装目录字符串（本地 `v1.3.0-合规打包` 与 `v1.4.0-编排筛选`）；平台上两者都装在 `/skills/weekly-skill`，比较前把安装根统一归一化。
- `evidence_records.method.version` 仍是机制底稿的标识字符串，不随本技能版本变化。

### 模块降级

任一模块抛错：该模块的键整体缺席，`notes` 记 `module_failed:<A..F>`，其余模块与全部既有产物照常，退出码 0、`status` 仍 `partial`。六个模块各注入一次抛错，逐次断言既有键仍与 v1.3.0 相等（唯一允许的差异是 `notes` 里的降级记录）。

### 守成（本机，夹具标明 EXAMPLE，不进提交包、不进期次仓库）

- 回归闸门 4 组夹具 × 2 个版本全部退出码 0，剥离新增键后逐键相等。
- 模块断言 A–F 全部通过：三库各一条查询且三条改写规则互不相同、`executed_live` 全 `false`、`replay_source` 指向真实非空行且 `matched_records` 与实际记录数一致；年份超窗记录判 `exclude` 且 `failed_criteria` 指向 `task.md:5`；缺年份记录判 `uncertain`；`ranked` 长度等于 `include` 数、同分按 `record_id` 升序、每条分数可由 `signals × weights` 复算且 `weights` 回显 `resources/ranking.json`；三库 `pairs` 三对，`overlap=0` 夹具全部 `not_estimable` 且有理由，`scope` 恒为 `local_response_coverage`；每条成员记录 `raw_excerpt` ≤300 字符且其文本能在 `source_locator` 那一行找到；同输入连跑两次 `result.json` 逐字节相同且 `inputs[].sha256` 与文件实际哈希一致；撤稿夹具三种标记齐全、`handling` 为 `flagged_not_removed`、干净夹具无标记。
- `scripts/selftest.py` 一条命令 55/55 项通过，约 0.2 秒。
- 性能：9 篇文献合成夹具单次运行 0.05–0.06 秒，远低于 60 秒。

未做（仍然是本技能的边界）：在线检索、全文阅读、全球新颖性或最新发表断言、对某库真实全量覆盖的推断、模型打分排序。


## v1.3.0-合规打包

归因父版本：v1.0.0-探针（attempt 137450，终分 67.6667，唯一出分记录）。
机制底稿：v1.1.0-归并溯源（attempt 148315，`evaluation_error` / `JudgeUnavailable`，未形成分数）。
包形态底稿：v1.2.0-归并复交（attempt 149102，同一 `JudgeUnavailable`）。

### 为什么要改包形态

148315 与 149102 的 `execLog` 完全同型：`STANDALONE_INGRESS` 记录 `copied: true`、`files: 7`，随后 `Standalone evaluation failed: JudgeUnavailable`，`verifier return_code=1`、`timed_out=False`。两次的包都是手工清洗的 zip，里面只有 `outputs/` 的 7 个文件。平台对提交包要求的条目是 `outputs/`、`arm_manifest.json`、`traces/trace.jsonl`（CLI 内 `playground_manifest.json` 的 `submission.required_paths`）。缺了后两项，平台只能退到 standalone 评测，而 standalone 评测依赖 judge，judge 一起来就报 `JudgeUnavailable`。137450 能出分，是因为它走的是 CLI 打包路径、包结构完整——出分与引擎强弱无关，那一次还是最弱的探针版。

### 本份唯一的技术改动：打包路径

用 `playground submit --challenge-id challenge-5c918ff0 --outputs <版本目录>/dist-outputs --raw-messages <本会话真实轨迹>.jsonl --model … --harness …` 让 CLI 自己打包：`outputs/` 与 `results/` 同时写入，`arm_manifest.json`、`characterization.json`、`submission.json`、`traces/trace.jsonl`、`raw_messages.jsonl`、`execution/run.log`、`logs/run.log`、`Dockerfile`、`requirements.txt`、`src/reproduce.py` 由 CLI 补齐。

明确不做的四件事（逐条对应前两次失败）：不用 `--bundle` 传自制 zip；不删 `results/`；不删 `arm_manifest.json` / `characterization.json` / `submission.json` / `traces/`；打包后不再改动 `outputs/` 里任何文件（`arm_manifest.json` 与 `submission.json` 存着每个产物的 `sha256`）。

打包后只改 `outputs/` 之外的两处：`src/reproduce.py` 换成真实入口（在 `/input` 上跑 `scripts/run.py`，结果写 `/app/output`），`characterization.json` 的 `independent_characterization_pending` 换成真实失败模式（缺库、空来源、灰区不并、降级来源四类）。两者都不进产物哈希。

### 机制改动：零

`scripts/run.py`、`scripts/merge.py`、`resources/field_map.json`、`examples/minimal-example.md` 与 v1.2.0-归并复交逐字节相同（本地 SHA-256 逐个核对）。逻辑、规则号、字段名、输出结构、退出码语义一律未动；`merge.py` 里 `evidence_records.method.version` 的字符串值也原样保留为机制底稿的版本标识，不做版本号改写，以保证机制真的一字未改。

### 本份的质量增量：文档

1. `SKILL.md` 新增 **Failure handling** 一节：六类失败的落位字段与脚本行为（降级来源、灰区不并、未消解冲突、预期缺库、系统性缺字段、`merge.py` 抛错回退），并新增 **Reusing and extending the field map** 一节指向 README 的扩充步骤。`description` 保持原有实际能力表述（跨库字段映射、可解释去重与仲裁、冲突消解、覆盖分析、`file:line` 溯源），未加夸张词。
2. `README.md` 新增 **失败处置** 表（与 SKILL.md 同一批事实）、补全「适用与不适用」，并在开头写清本份与 v1.1.0 / v1.2.0 的版本关系。
3. `CHANGELOG.md` 重写为本份条目（本文件）。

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
