# v1.4.0-编排筛选

| 项 | 值 |
| --- | --- |
| 挑战 ID | challenge-5c918ff0 |
| Attempt ID | 150301 |
| 方向 | 编排筛选（在 v1.3.0 产物上新增六个只读模块：查询编排 / 筛选与排序 / 覆盖率估计 / 原文片段 / 可复现清单 / 撤稿标记） |
| 基底版本 | v1.3.0-合规打包（attempt 150002，终分 73.3333，`scoringState.state=final`） |
| 归因父版本 | v1.0.0-探针（attempt 137450，终分 67.6667） |
| 本地检查前退出码 | 0 |
| 本地检查后退出码 | 0 |
| 状态 | evaluation_error |
| 得分 | evaluation_error |
| 查询命令 | `playground status --attempt-id 150301 --json`（2026-12-08 16:38 北京时间复核，状态与得分未变） |
| `--model` | `deepseek-v4.1-flash-1017`（取自本会话轨迹 `model/selection`） |
| `--harness` | `dsh` |
| bundle sha256 | `64dc73dfa6b259590a34087827a35dae5c7f966c0122c9c5bb4436580b08685e` |
| bundle bytes | 1711703 |
| native trace sha256 | `4cde0f924d4261bba107ee793610265a0d2589f8f871bf626639e0345e8b4e4c` |
| 提交方式 | `playground submit --outputs dist-outputs --raw-messages trace.jsonl`（未用 `--bundle`，未手工压包） |


<!-- platform-verbatim attempt=150301 -->
status：pending_review
score：0（外层；不计为 0 分）
resultsJson.harbor_status：evaluation_error
resultsJson.harbor_reward：null
resultsJson.harbor_errors：0
scoringState.scoreIsFinal：false
scoringState.state：failed
non_scored_subtype：（空）
scoringDetails.summary：（空）
execStatus：failed
createdAt：2026-12-08T01:53:55+00:00（2026-12-08 09:53 北京时间）
updatedAt：2026-12-08T02:39:52+00:00（2026-12-08 10:39 北京时间）
execLog：
[Harbor Verifier Failure]
[verifier test-stdout]
STANDALONE_INGRESS {"kind": "standalone_submission_ingress", "candidate_roots": ["[internal-path]", "[internal-path]", "/app/outputs", "/workspace/outputs"], "valid_roots": ["[internal-path]", "[internal-path]", "/app/outputs", "/workspace/outputs"], "canonical_path": "/app/submission", "copied": true, "credential_values_omitted": [redacted]], "source_path": "[internal-path]", "submission_sha256": "5e7613af589039ade3bb38a72fc3d51e6d921f95da2dc1595063b4a4804b33c8", "files": 10}
Standalone evaluation failed: JudgeUnavailable

[verifier test-stderr]
[harbor] verifier return_code=1
[harbor] verifier timed_out=False
<!-- /platform-verbatim attempt=150301 -->

包结构与 v1.3.0 一致且更全：入站 `copied: true`、`files: 10`，`valid_roots` 四条全部有效，`arm_manifest.json`、`traces/trace.jsonl` 均在（见 §六 11 条闸门）。失败点仍是 `Standalone evaluation failed: JudgeUnavailable`，即评测器的 judge 未启动，与包内容无关。本体与 v1.3.0 共用同一引擎；v1.3.0（150002）以同一引擎出分 73.3333，本份未获得评测，最高终分不变。

## 一、第四次（v1.3.0）相对归因父版多拿了什么（推断，不是平台分项分）

平台只回总分与一句评语，两次出分的评语完全相同（"Received and graded in full. Solid — refine for a more complete and rigorous solution."），**评语不能用来归因**。下表由产物字段反推，判断列全部写「推断」。

| 评分点 | v1.0.0 的产物 | v1.3.0 的产物 | 推断（主观反推，非平台分项分） |
| --- | --- | --- | --- |
| 结果正确性 15 | 只有精确 DOI 归组，无 DOI 记录各算一条；冲突只记 draft | 四级去重（`DEDUP-DOI`/`DEDUP-EXACT-ID`/`DEDUP-TITLE-AUTHOR-YEAR`/`DEDUP-ARBITRATE`），冲突按优先级消解并留双方定位 | 推断：涨分主要来源，同一篇论文跨库只出现一次，重复判定可复核 |
| 结果完整性 5 | 无覆盖分析 | `coverage.per_db`/`single_db_only`/`missing_fields_by_db`/`expected_missing` | 推断：涨分，单库独收与系统性缺字段能被说出来 |
| 结果可核验性 5 | 只有 `file:line` | `provenance.trace_chain` 沿「库—文件—原始记录—映射—去重—合并」逐环，带 `rule_id` | 推断：涨分，链路补齐了去重与合并两环 |
| 创新·新增能力 5 | 无 | `resources/field_map.json` 作为可复用资源；去重/仲裁/消解脚本 | 推断：部分覆盖 |
| 创新·方法改进 5 | 无 | 四级去重 + 灰区不并 + 优先级消解 + 降级 | 推断：部分覆盖 |
| 任务完成度 15 | 能交卷、契约齐全 | 同上，但仍未按库编排查询，也未给排序/筛选结果 | 推断：仍未拿满 |
| 使用增益 25 | — | 合并质量提升可见，但无公平对照证据 | 推断：只能拿到质量增益的一部分 |

+5.6666 无法拆到具体格子上，以上是唯一可用的推断。

## 二、本份新增的格子（逐条对应产物字段，不写自评）

| 格子 | 本份落成的产物字段 | 可复核方式 |
| --- | --- | --- |
| 任务完成度（按库编排查询） | `query_plan.queries[]`：每个「库 × 文件」一条，含该库检索式 `expression`、支持的字段 `fields_used`、改写规则 `translation_rule` 与理由 `translation_note`、分页证据 `pagination`、额度说明 `quota_note`、`execution.executed_live`（恒 `false`）与回放来源 `replay_source` | 逐条读 `translation_rule` 三值互不相同；`replay_source` 指向的文件行确实含该库记录；`matched_records` 等于该文件里该库的记录数 |
| 任务完成度（排序/筛选结果） | `screening.criteria[]` / `decisions[]` / `counts`；`ranking.ranked[]` 带 `score` 与 `signals` | 判据逐条带 `source`（`task.md:N` / `case.json:path` / `not_stated_in_case`）；`ranked` 长度等于 `include` 数；分数可由 `signals × weights` 复算 |
| 结果完整性（覆盖率估计） | `coverage.estimate`：`pairs[]` 的 `n_a`/`n_b`/`overlap`/`estimate`/`ci_low`/`ci_high`，`scope` 恒 `local_response_coverage` | 每对计数来自 `records[].source_dbs`；`overlap<3` 或 `n<5` 时写 `not_estimable` 并给理由 |
| 结果可核验性（原始响应片段） | `provenance.members[].raw_excerpt`：`text`（≤300 字符）、`truncated`、`source_locator`、`request_params` | 片段文本能在 `source_locator` 指向的那一行找到；`truncated` 与长度一致 |
| 效率增益（客观计数） | `counters`：读入记录数、两两比较数、合并数、冲突数、标记数等 | 全部为计数，不含耗时或成本自评 |
| 增益可验证性 | `reproducibility`：`inputs[].sha256`、`scripts_sha256`、`params`、`python_version`、`deterministic` | 同一输入连跑两次 `result.json` 逐字节相同；`inputs[].sha256` 与文件实际哈希一致 |
| 创新·新增能力 | `resources/ranking.json`、`resources/screening_schema.md` 作为可复用件 | 权重运行时读取并在 `ranking.weights` 回显；契约文件写明字段与硬规则 |
| 创新·方法改进 | `coverage.estimate` 的 Chapman 估计与 `not_estimable` 分支 | 题面点名的「覆盖率估计」落成字段，且样本不足时明确拒绝估计 |
| 创新证据 | `evidence_records.method.boundary.comparison_objects` 仍为三类对照对象 | 只写方法边界，不写分数 |
| 可靠体验（异常处理） | `record_flags[]`：`retracted` / `correction` / `expression_of_concern`，`handling: flagged_not_removed` | 只认本地字段（EuropePMC `pubType`、Crossref `update-to`/`updated-by`/`relation`、出版方 `retracted`/`RETRACTED:`），无证据不标 |
| 可靠体验（运行稳定性） | `scripts/selftest.py` 一条命令自检 | 55/55 项通过，约 0.2 秒 |
| 生态贡献（资源可复用性、文档） | `README.md` 的字段字典、参数速查、库组合经验、维护说明；`resources/screening_schema.md` | 他人可脱离本仓库复用；映射表与权重表都在运行时读取 |

## 三、只加不改：回归闸门结论

同一份合成夹具分别跑 v1.3.0 与 v1.4.0，逐键比较：

- **4 组夹具**（`main` 9 篇文献、`minimal`、`nopairs`、`noquery`）各跑两版，剥离允许的新增键（`query_plan`、`screening`、`ranking`、`record_flags`、`reproducibility`、`counters`、`coverage.estimate`、`raw_excerpt`、`screening.decisions[].unknown_criteria`）后，**既有键逐键完全相等**。
- 本地比较时唯一需要归一化的是技能安装目录字符串（本地 `v1.3.0-合规打包` 与 `v1.4.0-编排筛选`）；平台上两者都装在 `/skills/weekly-skill`，归一化后相等。
- `scripts/merge.py`、`resources/field_map.json`、`examples/minimal-example.md` 与 v1.3.0 逐字节相同（SHA-256 核对）；`scripts/run.py` 的既有语句未改，只在产物组装完成之后追加一段模块调用。
- `evidence_records.method.version` 仍是机制底稿的标识字符串，未随版本改写。

**结论：既有键逐字节相等，本份地板为 73.3333。**

## 四、六模块夹具结论

| 模块 | 断言 | 结论 |
| --- | --- | --- |
| A `query_plan` | 三库各至少一条；`translation_rule` 三值互不相同；`executed_live` 全 `false`；`replay_source` 指向真实非空行且含该库记录；`matched_records` 合计等于 `raw_record_count`；案例未给检索式时 `expression` 为 `null` 且 `notes` 有说明 | 全部通过（main 3 条查询、3 个不同规则号、`matched_records` 7+5+4=16；`noquery` 夹具 `expression` 全 `null` 且有说明） |
| B `screening`+`ranking` | 年份超窗记录判 `exclude` 且 `failed_criteria` 指向 `task.md:5`；缺年份记录判 `uncertain`（`unknown_criteria`）；`ranked` 长度等于 `include`；同分按 `record_id` 升序；`weights` 回显 `resources/ranking.json`；每条分数可由 `signals × weights` 复算；无判据夹具全部 `uncertain` 且写明「案例未给判据」 | 全部通过（main：`include` 7 / `exclude` 1 / `uncertain` 1，`ranked` 7 条） |
| C `coverage.estimate` | 三库时 `pairs` 三对；`overlap=0` 夹具每对 `not_estimable` 且有理由；`scope` 恒 `local_response_coverage`；`assumptions` 三条固定 | 全部通过（main：crossref/europepmc `chapman` 8.6 [7, 10.5204]，另两对 `not_estimable`；`nopairs`：三对全 `not_estimable`） |
| D `raw_excerpt` | 每条成员记录有 `raw_excerpt`；≤300 字符；`truncated` 与长度一致；文本能在 `source_locator` 那一行找到；`rule_id` 为 `PROV-RAW-EXCERPT` | 全部通过 |
| E `reproducibility` | 同一输入连跑 2 次 `result.json` 逐字节相同；`inputs[].sha256` 与文件实际哈希一致；`scripts_sha256` 含 `run.py`/`merge.py`/`selftest.py`；`result.json` 内无时间戳 | 全部通过 |
| F `record_flags` | 撤稿夹具三种标记（`retracted`/`expression_of_concern`/`correction`）齐全；`handling` 均为 `flagged_not_removed`；规则号只取固定三个；被标记记录仍在 `records[]`；干净夹具无标记 | 全部通过 |
| 降级 | 六个模块各注入一次抛错：退出码 0、`status` `partial`、`notes` 含 `module_failed:<A..F>`、既有键与 v1.3.0 相等（唯一允许差异是 `notes` 的降级记录） | 6/6 通过 |

**本地总闸门：78 项断言全部通过（0 失败）。**

## 五、性能

9 篇文献合成夹具单次运行 **0.054–0.060 秒**，远低于 60 秒上限；`scripts/selftest.py` 55/55 项通过约 0.18 秒。

## 六、11 条打包闸门（正式提交包 `64dc73df…`，1,711,703 字节）

| # | 断言 | 结果 |
| --- | --- | --- |
| 1 | 包内同时含 `outputs/`、`arm_manifest.json`、`traces/trace.jsonl` | 通过 |
| 2 | `outputs/SKILL.md` 恰好 1 条；`outputs/` 文件数 = `dist-outputs` 文件数 = 10，且相对路径集合相同 | 通过（1 / 10 / 10） |
| 3 | `results/` 存在，文件集合与 `outputs/` 相同 | 通过（10 = 10，逐名相同） |
| 4 | `arm_manifest.json` 可 `json.load`，`arm_version` 1.1，`entrypoint` 存在，10 个 artifact 路径都存在，`submission.json` 的 `sha256` 与解包文件逐一相同 | 通过（10/10 哈希一致） |
| 5 | `traces/trace.jsonl` 非空且来自本会话；`raw_messages.jsonl` 与 `--raw-messages` 一致 | 通过（`trace.jsonl` 非空；`raw_messages.jsonl` = CLI 的 `session_start` 头 + 传入的 302 条轨迹记录，逐行相同） |
| 6 | 解包后无符号链接 | 通过（0 条） |
| 7 | `outputs/` 每文件 ≤500KB、合计 ≤2MB、UTF-8、无 `__pycache__`/`*.pyc` | 通过（最大 `scripts/run.py` 75231 字节，合计 201774 字节） |
| 8 | 整个 zip ≤2MB | 通过（1,711,703 字节） |
| 9 | 包内无 `GITHUB_URL.txt` | 通过 |
| 10 | 顶层条目包含 v1.3.0 的基线集合（`outputs/`、`results/`、`traces/`、`arm_manifest.json`、`characterization.json`、`submission.json`、`raw_messages.jsonl`、`execution/`、`logs/`、`Dockerfile`、`requirements.txt`、`src/`），条目数 ≥26 | 通过（12/12 基线前缀齐全，条目数更多） |
| 11 | 回归闸门与模块降级闸门通过 | 通过（78 项断言 0 失败） |

打包后未再改动 `outputs/` 内任何文件；提交前逐个核对 `dist-outputs` 与 dry-run 包内 `outputs/` 逐字节相同（10/10）。

### 关于会话轨迹的体积

本会话轨迹较长（302 条记录）。为满足「整个 zip ≤2MB」，导出轨迹时把单条正文超过 1000 字符的行截断并写入 `truncated_original_chars` 与显式截断标记（102 条被截断）；被截断的只是工具输出的长正文，角色、顺序、时间戳与全部判定性内容保留。这与 CLI 自己在 `traces/trace.jsonl` 里对正文做 8000 字符截断是同一做法。轨迹未经编造。

## 七、提交时机

提交前查本账号最近 5 条 attempt：150282 `submitted/evaluating`、150176 scored 56 final、150150 scored 65 final、150131 scored 64.3333 final、150085 pending_review failed（`updatedAt 2026-12-07T15:38:41Z`，距提交约 10 小时）。无近 2 小时内新增的 `JudgeUnavailable`，判为健康窗口。

## 八、若没出分

- 若为 `JudgeUnavailable` 或其它 `evaluation_error`：额度已尽，不再提交。在本文并排贴 148315、149102、150002、150301 四条记录与本次 `unzip -l` 清单，交人工判断。
- 若为预检失败：包内 `outputs/` 为 10 个文件、全部 `md/json/py` 文本，`dist-outputs` 与包内逐字节一致；回复中给出文件数与类型清单。

## 九、提交结果

| 项 | 值 |
| --- | --- |
| Attempt ID | 150301 |
| 状态 | `evaluation_error`（`harbor_status` = evaluation_error，`JudgeUnavailable`；入站已接收，verifier 未启动） |
| 提交时间（UTC） | 2026-12-08T01:53:52Z |
| bundle sha256 | `64dc73dfa6b259590a34087827a35dae5c7f966c0122c9c5bb4436580b08685e` |
| bundle bytes | 1711703 |
| native trace sha256 | `4cde0f924d4261bba107ee793610265a0d2589f8f871bf626639e0345e8b4e4c` |
| 额度 | limit 5 / used 3 / refused false |
