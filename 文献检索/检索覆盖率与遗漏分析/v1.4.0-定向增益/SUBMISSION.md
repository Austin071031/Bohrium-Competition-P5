# v1.4.0-定向增益

| 项 | 内容 |
| --- | --- |
| 挑战 ID | challenge-0467f5db |
| Attempt ID | 140583 |
| 方向 | 定向增益：按漏检主类各做一条本地补检查询（分次 pass）+ 同参考集前后对照 |
| 父版本 | v1.2.0-不可用处置（attempt 139061，终分 78.3333） |
| 评分点 | 使用增益 25（质量增益 15、效率增益 5、增益可验证性 5）+ 创新增益 15（新增能力 5、方法改进 5、创新证据 5） |
| 状态 | 已出分（`status=scored`，`harbor_status=scored`，`scoreIsFinal=true`，`state=final`） |
| 得分 | 75（低于父版本 78.3333 共 3.3333 分） |
| 查询命令 | `playground status --attempt-id 140583 --json` |

<!-- platform-verbatim attempt=140583 -->
评语（scoringDetails.summary）：Received and graded in full. Solid — refine for a more complete and rigorous solution.
execLog：null
<!-- /platform-verbatim attempt=140583 -->

出分说明（2026-12-05 10:56 北京时间查询；平台只回总分与上述原句，无分项分）：本份按漏检主类拆出的分次补检 pass 没有换来加分，终分 75 比父版本 v1.2.0 的 78.3333 低 3.3333，也比 v1.3.0 的 76.6667 低 1.6667。平台未给分项，低分原因是推断而非平台说明：最可能是把一条混合补检查询拆成按类定向查询后，某些类的定向查询在平台隐藏案例上少召回了父版本混合查询本可命中的记录。下一版本若继续，应以 v1.2.0 为父版本，不以此份为父版本。

一句话方向：父版本 v1.2.0 把使用增益、创新增益全写成「还没碰过」。本份只改补检策略——把原来一条混着所有原因的 `supplement-001`，改成按漏检主类各做一条定向本地查询，每条查询单独成一次 pass、命中断只属于该 pass，并写 `same_reference_set_comparison` 前后对照。归因元数据读取、不可用处置均沿用 v1.2.0，不并入 v1.1.0 与 v1.3.0 的三处改动。

## 父版本与未并入声明

- 父版本是 **v1.2.0-不可用处置（attempt 139061，终分 78.3333）**，不是 v1.3.0。v1.3.0-补齐主产物（attempt 140012，终分 76.6667）低于父版本，整份丢弃，不从它复制。
- 未并入 v1.1.0-补检实证（attempt 138679，73）的规则：`target = local_hit or ref` 保持 v1.2.0 原样，没有改成「本地库无对应记录就一律不得补检命中」。
- 未并入 v1.3.0 的归因改动：`classify_miss()` 里年份与来源仍是 `record_year(local_hit or ref)`、`record_source(local_hit or ref)`。
- 未并入 v1.3.0 的补检过滤改动：`local_query_match()` 里用本地记录 `source`/`provider` 对查询来源过滤、以及年份窗过滤，均保持 v1.2.0 原样。

## 本次新增行为（四行 + 使用者少做的一步）

- 输入槽：`/input/case.json` 与 `task.md`，材料为 case.json `materials` 字段引用的 JSON 记录文件（reference_set / queries / search_results / local_records，均为 `{"records": [...]}`）。
- 输出槽：主产物 `/app/output/result.json` 内 `supplementary_search.passes[]` 与 `supplementary_search.same_reference_set_comparison`（并联动 `new_hits[].query_id`、`misses_decreased`、`coverage.coverage_rate_after_supplement`）。这条改动改变该槽的值：从一条混合查询变成每条漏检主类一条定向查询、各自成 pass；同参考集分母前后相等并写分子/漏检前后对照。
- 失败夹具：`checks/fixtures/directed-supplement/`（EXAMPLE，不进包）。两条不同主类漏检：`query_terms_missed_synonym`（原查询 AND 组没覆盖的词、仅同义词在场）与 `source_not_indexed`（记录来源未被检索）。父版本只产出混合 `supplement-001`（无 `passes`），`python3 checks/check_directed_supplement.py <父 run.py> checks/fixtures/directed-supplement` 退出码 1；本版本产出两条 `passes`（`designed_from_code` 不同、新命中各带 `query_id`、`denominator_before == denominator_after`），退出码 0。
- 守成夹具：`checks/fixtures/retracted-unavailable/`（不可用条目不在 `new_hits`、主归因 `unavailable_record`、补检后覆盖率不到 1）与 `checks/fixtures/clean-no-unavailable/`（父版本已找回的命中仍找回、覆盖率分子分母不变）——父版本与本版本退出码均为 0。`examples/minimal/` 分母仍是参考集条数 7（不是检索结果条数），撤稿条目仍是残余漏检。
- 使用者少做的一步：不再需要在演示时人工说明「哪一类漏检被哪一条补检查询找回」——技能按漏检主类各生成一条定向查询、每次 pass 的命中只属于该查询，并写同参考集前后对照；演示时直接读 `passes[]` 与 `same_reference_set_comparison` 即可。

## 定向补检的分次规则（对应使用增益/创新增益）

| 漏检主类 | 新查询 | fields | time_window | source |
| --- | --- | --- | --- | --- |
| `query_terms_missed_synonym` | 只加该条漏检里、原查询 AND 组没覆盖的词 | title+abstract | 不限 | 不限 |
| `field_too_narrow` | 查询词不变 | title → title+abstract | 原样 | 原样 |
| `time_window_cutoff` | 查询词不变 | 原样 | 扩到含该条记录年份 | 原样 |
| `source_not_indexed` | 查询词不变 | 原样 | 原样 | 改为该条记录所在来源 |
| `identifier_anomaly` / `not_in_local_corpus` / `residual_unclassified` | 不发明查询 | — | — | —（在 `passes` 写明不触发原因） |
| `unavailable_record` | 不生成查询、不进 `new_hits` | — | — | — |

一次 pass 的新命中只属于这一条查询；某一类 pass 新增命中为 0 就停止加宽这一类，全部类别不再增加命中时停止。`misses_decreased` 只在漏检数下降、有新增命中、且每条命中都能归到某次 pass 时才为 true。

## 真实论文 EXAMPLE（不进包、不进仓库；只记录公开书目）

- 标题：A lithium superionic conductor
- 作者：Noriaki Kamaya, Kenji Homma, Yuichiro Yamakawa, et al.
- 期刊/年份：Nature Materials 10(9): 682–686, 2011
- DOI：10.1038/nmat3066
- PMID：21804556
- 来源：PubMed

本地验证（配一条故意过窄的查询 `lithium superionic conductor`，title 字段、时间窗 2015–2024、PubMed，加一条本地记录）：`miss_classifications` 点名该查询（主归因 `time_window_cutoff`，reasons.query = `lithium superionic conductor`），`same_reference_set_comparison.denominator_before` 等于 `denominator_after`（均为 1），定向补检把时间窗扩到 2011 后命中。该论文不是平台的 3 个隐藏案例，本地通过不等于平台分数。

## 出分卡

| 项 | 值 |
| --- | --- |
| 失败夹具退出码（父版本 / 本版本） | 1 / 0（`directed-supplement`） |
| 守成夹具退出码（父版本 / 本版本） | 0 / 0（`retracted-unavailable`、`clean-no-unavailable` 均 0） |
| examples/minimal 分母 | 7（参考集条数，非检索结果条数）；撤稿条目仍残余 |
| 包自检 | 通过：outputs/SKILL.md 唯一且在 outputs 根（name=retrieval-coverage-audit）；21 个文件、116284 字节（≤25 文件/200KB，也低于 50 文件/2MB 硬上限）；全部 UTF-8；无符号链接；无 *.pyc/__pycache__；全部 JSON 可解析；run.py 通过 py_compile；无占位标记；无 GITHUB_URL.txt；无 results/logs/checks/fixtures；native_trace/native_trace.jsonl 恰好一份且 submission.json 的 outputs sha256 与打包一致 |
| 真实轨迹路径 | work5/native_trace.jsonl（conversation-record JSONL，本会话真实对话导出；未入库） |
| 本次真实的 model / harness | claude / dsh |
| auth 邮箱 | austin0710@163.com |
| 已推送到私有仓库的 commit | b2ec053（origin/main，仓库保持私有） |
| 领取 GitHub 附加分 | 否（无 GITHUB_URL.txt，仓库保持私有） |
