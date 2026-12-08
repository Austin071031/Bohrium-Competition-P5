# v1.4.0-可核对交付

| 项 | 内容 |
| --- | --- |
| 挑战 ID | challenge-a0e888fa |
| 赛道 / 题目 | 科研数据分析 / 科研数据清洗与处理 |
| 版本目录 | `科研数据分析/科研数据清洗与处理/v1.4.0-可核对交付` |
| Attempt ID | 150150 |
| 状态 | 已出分（scored / final） |
| 得分 | 65 |
| 查询命令 | `playground status --attempt-id 150150 --json` |
| 父版本 | v1.3.0-故障覆盖（attempt 149756，终分 66.3333，评语 "Solid — refine for a more complete and rigorous solution."，本题当前最高） |
| 方向 | 可核对交付：契约映射、故障覆盖矩阵、多源输入、可复现清单、异常分型、下游交接与模板 |
| 运行命令 | `python3 "$SKILL/scripts/run.py"`（评测环境 `$SKILL=/skills/weekly-skill`） |

## 好任务

案例是发表过的科研汇总表转写，带故意注入的存储/编码故障、数据字典、按指标写的单位与 QC 规则、一份明确的清洗工作单；不是原始实验数据。真实课题里难的不是"写出一个清洗脚本"，而是**一次做对、反复做对、并且让别人也能核对**：报告最后一页的数字要对得上清洗后的表，哪一类故障被查过、命中几条、修了几条要有账，改了哪一格要有 `file:line`，别人拿同一份输入要能复算出同一份字节。隐藏的来源与故障 provenance 直接参与评分，所以"修了"必须升级成"逐类点算并留证"。

## 好作品

`SKILL.md`（英文）+ `scripts/run.py`（单文件，仅 Python 标准库）+ `templates/` 三个可复用模板 + `examples/minimal/` 最小调用示例。一条命令跑完八件事：读取分类 → 有界机械修复 → 工作单规则 → 交付核验 → 契约映射 → 故障矩阵 → 多源读取 → 可复现清单。

输入 `/input/case.json` + `/input/task.md` + 它们点名的材料；材料形态可以是分隔文本（CSV/TSV，可带 BOM、CRLF、元数据前言行）、SQLite 库、xlsx 工作表或 JSON/JSONL 记录，字典可以是 JSON / Markdown 表 / CSV / xlsx。产物固定七个，都在 `/app/output`：`result.json`、`cleaned_table.csv`、`quality_report.json`、`quality_report.md`、`change_log.json`、`rules_applied.json`、`run_manifest.json`。

本份只新增六处，全部是**记录与读取**能力，不改一个数据格、不多删一行、不多填一个数：

1. **契约全量填充与契约映射表**：键名归一 + 同义归并表，把每个 `output_contract` 键映射到本次运行**已经算出**的事实；三态 discipline（`filled` / `zero_observed` 写 0 或空数组而不是 null / `unresolved` 写 null 并进 `uncertainty`）；`contract_map[]` 每键一行说明事实、值类型与依据，`contract_coverage` 给三个计数。
2. **故障覆盖矩阵**：`quality_report.json` 的 `fault_matrix[]` 固定 18 类逐行点算（`detected`/`repaired`/`kept`/`status`/`action`/`rule`/`evidence`），`quality_report.md` 同名一张表；命中数来自对源材料的独立扫描加解析期事件，`change_log` 侧按 `fault_class` 统计，两边不等写进 `consistency.fault_matrix_mismatch` 并进 `exceptions`，**不为了对齐改清洗表**。
3. **多源输入**：SQLite（标准库 `sqlite3`，点名表 → 唯一表 → 含 `data`/`clean`/`table` 的第一张 → 行数最多；其余表名进 `uncertainty`，**不做合并**）、xlsx 字典与数据表（`zipfile` + `ElementTree`，读第一个工作表并解析共享字符串）、JSON/JSONL 记录表、乱行（缺的补空串、多的进 `_extra_cells`，行保留）与重名列（改名 `<名字>__2`，不丢第二列数据）。
4. **可复现清单**：`run_manifest.json` 记 `skill`、`inputs[]`（`role`/相对 `/input` 的路径/`bytes`/`sha256`）、`outputs[]`（相对 `/app/output`）、`determinism`（`timestamp_free`/`random_free`/`network_calls: 0`/`model_requests: 0`/`rerun_identical`）、`policy`；产物里不写运行时刻、主机名、临时路径或随机数；`result.json` 的 `reproducibility` 引用同一份内容。
5. **拒绝与异常分型**：十个 code（`no_case_file`/`no_task_file`/`no_data_table`/`unsupported_container`/`empty_table`/`all_rows_unparseable`/`dictionary_unparsed`/`dictionary_conflict`/`primary_key_missing`/`permission_denied`），每条带 `status`、`next_step`、`evidence`，按严重度排序；`status_reason` 只取这十个 code 之一或 `ok`，v1.3.0 的自由文本说明移到 `status_detail`，信息一条不少；十种情形退出码都是 0 且都写出 `result.json`。
6. **下游交接与模板**：`downstream_handoff[]` 每字段一条（`unit`/`scale`/`n_valid`/`n_missing`/`missing_subtypes`/`outlier_flag_present`/`conversion_applied`/`usable_as_numeric`/`blockers[]`），只写已经算出的计数与标记，不出现均值/中位数/分位数/标准差；`templates/` 三个纯文本模板（数据字典、工作单、质量报告骨架）。

## 好效果

- **可核验性**：故障矩阵把"逐类修复"变成"逐类点算并留证"，18 类在每份报告里都有一行，命中 0 也写 0；每类带动作名与 `file:line` 证据，并与 `change_log` 双向对账。另加"契约三态"与"产物确定性"两条纪律。
- **可复现性**：`run_manifest.json` 给出每个输入与每个确定性产物的 sha256，写完回读校验；同一输入连跑两次逐字节相同，不需要先相信作者。
- **稳健性**：材料是 SQLite 导出、xlsx 字典、JSON 记录或带乱行/重名列的转写时不再整条流程失效；读不出来的容器诚实返回 `unsupported_container`。契约键名与技能内部字段名不一致时，能算的值不再被记成"没有"。
- **格式**：`examples/minimal` 的 `cleaned_table.csv` 与父版本 v1.3.0 **逐字节相同**（sha256 `24c3fe1adca03357a2c952df627514d40eae0797b06eb36ee808ecc6151de76e`），两份退出码均为 0；v1.3.0 的八个夹具在本份上全部仍然退出码 0。
- **对照**：平台自己会跑基础 Agent 与加载 Skill 的 Agent 的公平对照，本份不写自评分数、不做对照自评。

## 与父版本的关系

整份复制自 `v1.3.0-故障覆盖`。v1.3.0 的 `v1.0.0` 长表路径、`v1.2.0` 的三处、`v1.3.0` 的五处全部保留（编码探测与多格式字典、表头探测与 `metadata_preamble`、列名归一与 `field_matched`、指标列字段规则、编码/存储残迹映射最长优先、哨兵三型与检出限分类、内嵌单位与工作单规则提取、主键去重、字段级 `field_summary[]`、`consistency` 与可逆核验、近似重复标记不删、`imputed_cell_count=0`、`population_statistics_inferred=false`、`partial`/`refused`/`undetermined` 退出码均为 0）。

`v1.1.0-补齐主产物`（attempt 140023，终分 55.3333，低于其父版本）整份丢弃，其四处改动（多表合并、字典换算表替换 `UNIT_FACTORS`、工作单 JSON 删行、`duplicate_groups`/`impact_scope`）**没有并入**本版本，也没有换字段名重做。字典换算仍走 `UNIT_FACTORS` + 字段显式 `factor`；多表情况的处置是"只读一张、其余表名写进 `uncertainty` 但不合并"；工作单的删行/填补步骤仍然只记 `delete_refused`/`impute_refused`，不执行。

## 守成（提交前本机实测）

- `examples/minimal`：v1.3.0 与本份各跑一次，`cleaned_table.csv` **逐字节相同**（`cmp` 无差异），两份进程退出码均为 0。
- `consistency.imputed_cell_count = 0`；`population_statistics_inferred = false`；minimal 工作单无显式因子，`workorder_steps` 无 `applied: true` 的换算步骤；`consistency.reversible.ok = true`。
- 同一份 minimal 用同一个输出目录连跑两次，`/app/output` 七个产物**逐字节相同**（v1.3.0 自身连跑两次也相同）。
- 未覆盖 `/input` 原文件；脚本零模型请求、零网络调用；单案例远低于 60 秒。

## 本机夹具退出码（只放开发目录 `checks/`，标明 EXAMPLE，不进提交包、不进期次仓库）

`checks/run_fixtures.py` 对 v1.3.0 与 v1.4.0 各跑一遍。新夹具：父版本退出码 1、本份退出码 0；八个回归夹具：两边都是退出码 0。

| 夹具 | 断言要点 | v1.3.0 父本 | v1.4.0 本份 |
| --- | --- | --- | --- |
| `contract-synonyms/` | 八个隐藏案例风格键填真值（`n_rows` 等于清洗表行数、`missing_summary` 是对象、`fault_coverage` 是故障矩阵摘要、`reproducibility` 是清单），`expected_effect_size` 为 null 且进 `uncertainty`，`contract_coverage.unresolved = 1` | 退出码 1 | 退出码 0 |
| `fault-matrix/` | 18 类齐全；`mojibake_latin1`/`control_chars`/`fullwidth_or_unicode_minus`/`thousands_separator`/`exotic_space`/`inline_unit`/`below_detection_limit`/`missing_sentinel`/`out_of_bounds`/`ragged_row` 十类 `detected ≥ 1` 且 `status` 为 `repaired` 或 `flagged_only`；其余八类 `detected = 0` 且 `status = absent`；`detected` 之和与 `change_log` 对账成立 | 退出码 1 | 退出码 0 |
| `sqlite-input/` | 读 `water_2011`、`sources` 记 `sqlite_table` 与 `format`、`other_tables_ignored` 里有 `notes`、清洗出 3 行；xlsx 字典解析出字段并记 `format: xlsx` | 退出码 1 | 退出码 0 |
| `determinism/` | 同一输出目录连跑两次，七个产物 sha256 全部相同；`run_manifest.json` 的 `inputs[].sha256`/`outputs[].sha256` 与文件一致；产物文本不含当日日期与主机名 | 退出码 1 | 退出码 0 |
| `refusal-codes/` | 五个子夹具退出码都是 0，`status_reason` 分别是 `no_data_table`/`empty_table`/`all_rows_unparseable`/`dictionary_conflict`/`primary_key_missing`，`typed_exceptions[].next_step` 都非空 | 退出码 1 | 退出码 0 |
| `handoff/` | `downstream_handoff` 字段齐全；单位未知那条 `usable_as_numeric = false` 且 `blockers` 含 `unit unresolved`；全文不含 `mean`/`median`/`quantile`/`std`；三个模板存在且能按各自格式解析、不超过 60 行 | 退出码 1 | 退出码 0 |
| `messy-header/`（回归） | 两条元数据进 `metadata_preamble`、一条 `field_matched`、`1.5`→`1500` | 退出码 0 | 退出码 0 |
| `encoding-faults/`（回归） | `−5`→`-5`、`１２`→`12`、`1,234`→`1234`、NBSP 折叠、`'7`→`7`、`â€™s` 整体变 `'s`、`Â°C`→`°C`、NUL 清除，全部带日志 | 退出码 0 | 退出码 0 |
| `sentinels-lod/`（回归） | `NA`/`n.d.`/`<0.01`/`0`/`0.0`/`-999` 六格分类正确、原文进 `_raw`、`imputed_cell_count=0` | 退出码 0 | 退出码 0 |
| `inline-units/`（回归） | `1.5 mg/L`→`1500` 带 `inverse_factor`、`2 µg/L`→`2`、`3.2`→`3200` | 退出码 0 | 退出码 0 |
| `workorder-rules/`（回归） | `250` 打标留行、阈值来源写工作单第 2 步、第 1 步 `applied: true`、第 3 步 `impute_refused`、第 4 步 `delete_refused` | 退出码 0 | 退出码 0 |
| `near-dup/`（回归） | 完全相同的 `S1` 仍去重、NBSP 与空格之差的行 `near_duplicate_flag` 一条、两行都在表里 | 退出码 0 | 退出码 0 |
| `who-reference/`（回归） | `Âµ`→`µ`、全角数字 `０.０１`→`10`、`<0.001` 置空且原文在 `_raw`、`imputed_cell_count=0` | 退出码 0 | 退出码 0 |
| `wide-metrics/`（回归） | `1.5`→`1500`、`-999` 记缺失、`250` 打标、`delete_refused`/`impute_refused` 在账、可逆 OK、行数对账 | 退出码 0 | 退出码 0 |

## 真实发表汇总表 EXAMPLE（本机，不进包、不进仓库）

- **出处**：WHO. *Guidelines for drinking-water quality: fourth edition incorporating the first addendum.* Geneva: World Health Organization; 2017. 化学品健康参考值（饮水指导值）子集，共 16 个指标（arsenic、cadmium、lead、mercury、antimony、barium、boron、chromium、copper、cyanide、fluoride、manganese、nitrate、nitrite、selenium、uranium）。
- **本机副本手工注入**：① 一个 `Âµ` 编码残迹（arsenic 行 note 列的 `mg/L` 写成 `Âµg/L`）；② 一个全角数字 `０.０１`（arsenic 行取值）；③ 一个 `<0.001` 检出限值（cadmium 行取值）。本地字典对四列给 `stored_unit=mg/L, canonical_unit=μg/L, factor=1000`。
- **三条结论**（`checks/who_example.py` 实测，v1.4.0 退出码 0）：
  1. `fault_matrix` 里编码类与检出限类 `detected > 0`：`mojibake_latin1` detected=1 repaired=1、`below_detection_limit` detected=1 repaired=1，另有 `fullwidth_or_unicode_minus` detected=1、`unit_mismatch` detected=15（mg/L→μg/L 逐行换算）。
  2. `contract_map` 把 `n_rows` 与 `missing_summary` 填成真实值：`n_rows = 16`，与清洗表实际 16 行一致；`missing_summary` 是对象 `{"total": 1, "subtypes": {"below_detection_limit": 1}, "by_field": {...}}`；`contract_coverage = {total: 4, filled: 4, zero_observed: 0, unresolved: 0}`。
  3. `run_manifest` 的输入 sha256 与文件一致：`case.json`、`task.md`、`materials/who_reference_values.csv`、`materials/dictionary.json` 四条逐一回读比对全部 match。
- v1.3.0 在同一张表上退出码也是 0，但没有 `fault_matrix`、没有 `contract_map`、没有 `run_manifest.json`。
- 这**不是**平台的 3 个隐藏案例，本地通过不等于平台分数。

## 包形状

- `outputs/SKILL.md` 在 `outputs/` 根上，有且只有一条；frontmatter 的 `name` 仍是 `scientific-data-cleaning`。
- 一条运行命令：`python3 "$SKILL/scripts/run.py"`。输入 `/input/case.json` 与 `/input/task.md`，材料按 case 里的路径读。产物在 `/app/output` 七个文件。
- `result.json` 带 `case_id` 与该案例 `output_contract` 的全部键，值经 `contract_map` 填；未命中事实的键为 null 并在 `uncertainty` 说明。
- 最小调用示例 `examples/minimal/`，文内标明 EXAMPLE；`templates/` 三个模板入包。
- 只含 UTF-8 文本，无 `__pycache__`、无 `*.pyc`、无符号链接；`checks/`、夹具、正式答案、`GITHUB_URL.txt` 均不入包；仓库保持私有。
- 脚本对正式输入的退出码是 0，包括 `partial`、`refused`、`undetermined`；先写完 `result.json` 再结束。

## 提交

- 本会话提交数：1。
- 提交命令：`playground submit --challenge-id challenge-a0e888fa --outputs <outputs 目录> --raw-messages native_trace/native_trace.jsonl --model deepseek-v4.1-flash-1017 --harness dsh`（若 CLI 0.1.61 改口径，按它提示用 `--trace` 或 `--bundle`，不重复消耗额度）。
- 打包：`playground submit --dry-run` 生成 ARM 包后解包，删 `results/` 与 `logs/`，换掉 CLI 占位的 `src/reproduce.py`、`Dockerfile`、`requirements.txt`、`README.md` 与 `characterization.json` 的 `independent_characterization_pending`，放入 `native_trace/native_trace.jsonl`（本会话真实轨迹，与传入的 `--raw-messages` 文件逐字节相同），再压回 zip 提交。
- 不编造轨迹；`native_trace/native_trace.jsonl` 恰好一份。

## 提交回执

<!-- platform-verbatim attempt=150150 -->
- 提交命令（提交会话只执行一次，未重跑、未打 `/score`）：`playground submit --challenge-id challenge-a0e888fa --bundle submission-v140.zip --raw-messages native_trace/native_trace.jsonl --model deepseek-v4.1-flash-1017 --harness dsh`
- 提交回执：`schema_version=playground-submission/v0`、`status=submitted`、`attempt_id=150150`、`modelTag=deepseek-v4.1-flash-1017`、`harness=dsh`、`model_source=declared`、`harness_source=declared`、`bundle_sha256=9b4d280df961bf897990107b63f0a5c8c0e229e39157e9b6a50d994c344a0487`、`bundle_bytes=216268`、`native_trace_sha256=1e387e0361ee35897c82cebf452e0d8deaeb538984c1691713cff933d768623b`。
- 额度：`contest-rounds-v5-20261203-bohr-dec-5`，`limit=5`、`used=5`、`refused=false`（本题第 5 次，也是最后一次额度）。
- 出分结果（2026-12-08 10:21 北京时间查询）：`status=scored`；`resultsJson.harbor_status=scored`；`scoringState.scoreIsFinal=true`；`scoringState.state=final`；score：`65`（harbor_reward 0.65，score_percent 65，total_score 65）。
- 评语（scoringDetails.summary）：Received and graded in full. Solid — refine for a more complete and rigorous solution.
- zeroReason：（空）；execLog：（空）；harbor_errors：`0`。
- outcome：`partial`；execStatus：`completed`。
- createdAt：2026-12-07 16:12:38 UTC（北京时间 2026-12-08 00:12:38）；updatedAt：2026-12-07 16:40:29 UTC（北京时间 2026-12-08 00:40:29）。
- 分类：已出分（score 65 记这一次出分；低于父版本 149756 的 66.3333，本题最高终分仍为 66.3333）。
<!-- /platform-verbatim attempt=150150 -->

