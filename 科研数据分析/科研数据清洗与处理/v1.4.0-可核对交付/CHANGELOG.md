# CHANGELOG

## v1.4.0-可核对交付

整份复制自父版本 `v1.3.0-故障覆盖`（attempt 149756，终分 66.3333，本题当前最高，评语 "Solid — refine for a more complete and rigorous solution."）。v1.3.0 的清洗行为一格不改：`examples/minimal` 的 `cleaned_table.csv` 与 v1.3.0 逐字节相同（sha256 `24c3fe1adca03357a2c952df627514d40eae0797b06eb36ee808ecc6151de76e`），两份退出码均为 0。只新增下面六处，全部是**记录与读取能力**，不改一个数据格、不多删一行、不多填一个数；不并入 v1.1.0 的任何改动。

1. **契约全量填充与契约映射表**（`result.json` 的 `output_contract`/`contract_map[]`/`contract_coverage`）
   - 键名归一：小写 → 非字母数字压成单下划线 → 去尾部复数 `es`/`s`，得到比较键；同义表 `CONTRACT_SYNONYMS` 按"比较键的原始形 + 去复数形"双写，`rules`/`rule` 这类只差复数的写法都能命中。
   - 同义归并覆盖题面列出的每一族：清洗表位置、行数、列数/字段列表、缺失、异常、重复、转换、报告位置、变更日志、规则、状态与说明、单位/编码、复现、故障。
   - 三态 discipline：`filled`（键命中且本次运行算出了值）/ `absent`（键命中事实族但本案例没有该情形，写 0 或空数组**而不是 null**，`basis` 记 `zero_observed`）/ `unresolved`（键对不上任何事实，写 null，`reason` 说明"契约键未在本技能事实表内"，并进 `uncertainty`）。不猜、不用相近键冒充。
   - `contract_map[]` 每键一行：`contract_key`、`normalised_key`、`fact`、`value_kind`（`path`/`count`/`object`/`array`/`string`/`null`）、`basis`（`computed`/`zero_observed`/`artefact_path`/`policy`/`unresolved`）、`source`。`contract_coverage` 给 `{total, filled, zero_observed, unresolved}`。`output_contract` 本身仍按案例给的键写，一个不少。路径类写相对 `/app/output` 的文件名加绝对路径。
2. **故障覆盖矩阵**（`quality_report.json` 的 `fault_matrix[]`/`fault_coverage`，`quality_report.md` 同名一张表）
   - 18 个固定故障类一行都不能缺，命中 0 也写 0：`mojibake_latin1`、`control_chars`、`smart_quotes`、`fullwidth_or_unicode_minus`、`exotic_space`、`thousands_separator`、`excel_apostrophe`、`metadata_preamble`、`column_name_mismatch`、`inline_unit`、`unit_mismatch`、`missing_sentinel`、`below_detection_limit`、`number_as_text`、`primary_key_duplicate`、`near_duplicate`、`out_of_bounds`、`ragged_row`。
   - 每行：`class`、`detected`、`repaired`、`kept`、`status`（`repaired`/`flagged_only`/`absent`/`not_checkable`）、`action`、`rule`、`evidence`（至多 5 条 `file:line`，超出写 `truncated: true` 与 `evidence_total`）。
   - 对账：`detected` 来自对源材料的一次独立扫描加上解析期事件；`change_log` 侧统计带 `fault_class` 的记录条数。两边不等就写进 `consistency.fault_matrix_mismatch` 并进 `exceptions`，**不为了对齐去改清洗表**。
   - 没有可读材料时该行 `status` 记 `not_checkable` 并写明原因。
3. **多源输入**（`sources`、`uncertainty`、清洗表）
   - SQLite（`.sqlite`/`.sqlite3`/`.db`）：标准库 `sqlite3` 只读打开。表的选择顺序是 工作单或 `case` 点名的表名 → 唯一表 → 表名含 `data`/`clean`/`table` 的第一张 → 行数最多的表。选中后当普通表格处理，`sources` 记 `sqlite_table`/`sqlite_row_count`/`columns`；其余表名写进 `uncertainty`（`other_tables_ignored`），**不做合并**。
   - xlsx 字典与 xlsx 数据表：标准库 `zipfile` + `xml.etree.ElementTree` 读第一个工作表，解析共享字符串表；字典走 `_coerce_field` 同一套归一。解析失败一律 `dictionary_unparsed`，不崩溃、不猜类型。
   - JSON 记录：`data` 指向 `.json`/`.jsonl` 时，对象数组、包在 `records`/`data`/`rows`/`items` 下的数组、或每行一个对象，都直接当记录表，键名走列名归一。
   - 乱行与重名列：行列数与表头不一致时缺的补空串、多的进 `_extra_cells`，记 `ragged_row` 与 `file:line`，行保留；重名列改名为 `<名字>__2`、`<名字>__3` 并记 `duplicate_header`，不丢弃第二列的数据。
4. **可复现清单**（`/app/output/run_manifest.json`，`result.json` 的 `reproducibility` 引用同一份内容）
   - `skill`（`name`/`version`/`entrypoint`/`python`）、`inputs[]`（`role`/`path` 相对 `/input`/`bytes`/`sha256`）、`outputs[]`（`path` 相对 `/app/output`/`bytes`/`sha256`）、`determinism`（`timestamp_free`/`random_free`/`network_calls: 0`/`model_requests: 0`/`rerun_identical`）、`policy`（`imputed_cell_count: 0`/`population_statistics_inferred: false`/`outliers_deleted: 0`/`near_duplicates_deleted: 0`）。
   - 清单不能携带自己的摘要，`result.json` 又原样内嵌这份清单，所以两者在 `excluded_self_references` 里点名而不列摘要；其余每个条目的 sha256 写完后回读校验，不一致进 `exceptions`。
   - 产物里不写运行时刻、主机名、临时路径或随机数。
5. **拒绝与异常分型**（`result.json` 的 `typed_exceptions[]`/`status_reason`/`status_detail`）
   - 十个 code：`no_case_file`(undetermined)、`no_task_file`(partial)、`no_data_table`(refused)、`unsupported_container`(refused)、`empty_table`(refused)、`all_rows_unparseable`(refused)、`dictionary_unparsed`(partial)、`dictionary_conflict`(partial)、`primary_key_missing`(partial)、`permission_denied`(refused)。
   - 每条带 `code`、`status`、`severity`、`detail`、`next_step`（一句人能执行的动作）、`evidence`。多条异常按严重度排序，`status` 取最严重那条。
   - `status_reason` 只取这十个 code 之一或 `ok`，不再写自由文本；v1.3.0 的自由文本说明移到 `status_detail`，信息一条不少。
   - 十种情形都写 `result.json` 且退出码 0。`dictionary_conflict` 用先出现的边界并记冲突；`primary_key_missing` 不做去重、记原因。
6. **下游交接与可复用模板**（`quality_report.json`/`result.json` 的 `downstream_handoff[]`，`templates/`）
   - 每字段一条：`field`、`unit`、`scale`（`numeric`/`categorical`/`date`/`text`）、`n_valid`、`n_missing`、`missing_subtypes`、`outlier_flag_present`、`conversion_applied`、`usable_as_numeric`、`blockers[]`。只写已经算出来的事实，不出现均值、中位数、分位数、标准差——这一节回答"能不能直接交给下游"，不回答任何统计问题。
   - 三个模板（纯文本，合计不超过 5KB）：`templates/data_dictionary_template.json`、`templates/workorder_template.md`、`templates/quality_report_template.md`。

### 本机 EXAMPLE（`checks/`，不进提交包、不进期次仓库）

`checks/run_fixtures.py` 对 v1.3.0 与 v1.4.0 各跑一遍：新夹具在父版本退出码 1、在本版本退出码 0；八个回归夹具在两边都是退出码 0。

| 夹具 | 父版本 v1.3.0 | 本版本 v1.4.0 |
| --- | --- | --- |
| `contract-synonyms/` | 退出码 1（八个隐藏风格键全是 null） | 退出码 0（前八个按同义表填真值，`expected_effect_size` 为 null 且进 `uncertainty`，`contract_coverage.unresolved=1`） |
| `fault-matrix/` | 退出码 1（没有 `fault_matrix` 字段） | 退出码 0（18 类齐全，十类 `detected≥1`，其余八类 `detected=0` 且 `status=absent`，与 `change_log` 对账成立） |
| `sqlite-input/` | 退出码 1（库当文本读、xlsx 字典 `dictionary_unparsed`） | 退出码 0（读 `water_2011`、`other_tables_ignored` 里有 `notes`、xlsx 字典解析出字段） |
| `determinism/` | 退出码 1（没有 `run_manifest.json`） | 退出码 0（两次运行逐字节相同、输入输出 sha256 与文件一致、产物不含当日日期与主机名） |
| `refusal-codes/` | 退出码 1（只有前三种，`status_reason` 是自由文本） | 退出码 0（五个 `status_reason` 分别是 `no_data_table`/`empty_table`/`all_rows_unparseable`/`dictionary_conflict`/`primary_key_missing`，`next_step` 全非空） |
| `handoff/` | 退出码 1（没有 `downstream_handoff`、没有模板） | 退出码 0（单位未知那条 `usable_as_numeric=false` 且 `blockers` 含 `unit unresolved`，全文无 `mean`/`median`/`quantile`/`std`，三个模板存在且可解析） |
| `messy-header/`（回归） | 退出码 0 | 退出码 0 |
| `encoding-faults/`（回归） | 退出码 0 | 退出码 0 |
| `sentinels-lod/`（回归） | 退出码 0 | 退出码 0 |
| `inline-units/`（回归） | 退出码 0 | 退出码 0 |
| `workorder-rules/`（回归） | 退出码 0 | 退出码 0 |
| `near-dup/`（回归） | 退出码 0 | 退出码 0 |
| `who-reference/`（回归） | 退出码 0 | 退出码 0 |
| `wide-metrics/`（回归） | 退出码 0 | 退出码 0 |

## v1.3.0-故障覆盖

整份复制自父版本 `v1.2.0-字段增益`（attempt 140625，终分 58，本题最高）。`examples/minimal` 的 `cleaned_table.csv` 与父版本逐字节相同（cmp 无差异），两份进程退出码均为 0。只新增下面五处，每处都改变主产物字段；不并入 v1.1.0 的任何改动。v1.2.0 的 `value`/`measure`/`result`/`concentration` 长表分支、`UNIT_FACTORS` 换算、`physical_bounds` 打标、工作单步骤账、`consistency` 原样保留。

1. **输入形态鲁棒性**（`result.json` 的 `uncertainty`、`change_log.json` 的 `field_matched`）
   - 表头探测：取前 20 行，选"按当前分隔符切分后列数 ≥2、且其后连续数据行列数与表头一致"的第一行作表头；被跳过的标题/空行等元数据行原样记入 `uncertainty`，`code=metadata_preamble`，带 `file:line`、`line_start`/`line_end` 与原文，不进清洗表。一个都选不出时退回父版本的第 0 行。
   - 字典多格式：JSON 之外接受 Markdown 表格（`| name | type | ... |`）与 CSV 字典，统一归一成 `fields`/`primary_key`/`physical_bounds`/`rules` 形状；`missing_sentinels` 支持 JSON 数组字符串或 `; | ,` 分隔。三种都解析不出：退回父版本的无字典行为，`status=partial`，`uncertainty` 写 `dictionary_unparsed`，不崩溃、不猜字段类型。
   - 列名↔字段名归一：双方小写折叠、空白与标点压成单下划线后相等即匹配（`Nitrate (mg/L)` ↔ `nitrate_mg_L`），每次匹配写 `change_log` 动作 `field_matched`，带 `original_column`/`field_name`；归一后一对多记 `uncertainty`（`field_match_ambiguous`）；对不上的列维持父版本"未提及列"行为。不做语义猜配，不调用模型。
2. **编码与存储故障宽覆盖**（清洗表 + `change_log.json` 的 `encoding_repair`/`number_repair`）
   - 显式残迹映射表，按残迹字符数从长到短匹配：`Î¼`→`μ`、`Âµ`→`µ`、`Â°`→`°`、`Â±`→`±`、`Â·`→`·`、`Â²`→`²`、`Â³`→`³`、`Ã—`→`×`、`â€™`→`'`、`â€˜`→`'`、`â€œ`→`"`、`â€`→`"`、`â€“`→`–`、`â€”`→`—`、`â„ƒ`→`℃`，以及直引号化的 `‘ ’ “ ”`。`â€` 是其余 `â€*` 的前缀；最长优先保证 `measuredâ€™s`→`measured's`，不会碎成 `"` 加残片。每条替换写 `before_value`/`after_value` 与 `file:line`。
   - 控制字符：清除 NUL 与除制表/换行外的 C0 控制字符（含 DEL），动作 `encoding_repair`。
   - Excel 前导撇号（`'123`）、全角数字 `０-９` 与全角小数点 `．`、单元格开头的 Unicode 负号 `−`（U+2212）：只在替换后整个单元格能按数值解析时才改，动作 `number_repair`；改不动就原样留下。千分位严格匹配 `^\d{1,3}(,\d{3})+(\.\d+)?$` 且本文件分隔符不是逗号时去逗号，其他带逗号单元格不动。
   - 不间断空格 U+00A0、零宽空格 U+200B、零宽 BOM U+FEFF 并入空白折叠。微符号 `µ`(U+00B5)/`μ`(U+03BC) 比较时同单位，单元格文本改写成字典 `canonical_unit` 的写法；`ug/L`、`mcg/L`、`µg/L`、`μg/L` 同单位，`mg/l`、`MG/L` 大小写不敏感。文本改写只限上面这些残迹与微符号变体，不做单位名美化。
   - 科学计数法单元格用 `Decimal` 参与比较，文本不改写。
3. **缺失哨兵扩展与检出限分类**（清洗表的 `<字段>_missing`/`<字段>_raw` + `change_log.json`）
   - 录入缺失 `entry_missing`：空白、`NA`、`N/A`、`n/a`、`null`、`NULL`、`NaN`、`.`、`-`、`missing`、`缺失`、`未录入`（及父版本已有集合）。未检测 `not_detected`：`未检测`、`ND`、`nd`、`N.D.`、`未检出`、`n.d.`、`nd.`、`not detected`。低于检出限 `below_detection_limit`：`<LOD`、`<lod`、`BDL`、`bdl`、`低于检出限`、`<DL`、`<dl`。三型互不合并。
   - 数值型哨兵只来自字典 `missing_sentinels` 与父版本已有全局集合，不新增全局数值哨兵。真值 `0` 与 `"0"` 永远不是缺失。
   - 检出限模式 `^[<≤]\s*(\d+(\.\d+)?)$`（`<0.01`、`≤ 0.5`）：分类 `below_detection_limit`，单元格置空，原文进 `<字段>_raw`，阈值写进 `change_log` 的 `detail`（动作 `mark_missing`）。禁止把阈值或其一半写回清洗表。
4. **内嵌单位单元格与工作单规则提取**（清洗表指标列 + `change_log.json` + `quality_report.json` 的 `workorder_steps[]`）
   - `"1.5 mg/L"`、`"250 µg/L"` 形：抽出数值与单位；单位等价归一；与字段 `canonical_unit` 相同只落数值（`unit_strip`）；不同且有显式因子（字段 `factor`/`multiplier`，或 `UNIT_FACTORS` 里这一对）时换算（`unit_convert`，带 `before_value`/`after_value`/`factor`/`inverse_factor`）；两个单位都认不出或没有因子：原文不动，`uncertainty` 记 `unit_unresolved`，不猜因子。
   - 工作单步骤账在原有动作之外加两条提取（仍按 `^\s*\d+\.` 切步骤）：目标单位步骤（转换/换成/以 X 表示/convert ... to X，X 可识别且有显式因子或命中 `UNIT_FACTORS`）→ `applied: true`、`action: unit_convert`；QC 阈值步骤（大于/超过/不得低于/must not exceed/flag ... above N，给定数值与列名，且字典该字段无上下限）→ 用 N 越界打标、行保留、`applied: true`、`action: flag_outlier`，`detail` 写明阈值来自第几步。字典已有上下限时工作单不覆盖。
   - `delete_refused`、`impute_refused` 判定不变，行一个不删、值一个不填。
5. **字段级问题清单与近似重复保守标记**（`quality_report.json`/`quality_report.md` + `change_log.json`）
   - `field_summary[]` 每字段一行：`name`、`rule_source`（`dictionary`/`workorder`/`global`/`none`）、`missing_count`、`missing_subtypes`、`missing_rate`（缺失数/数据行数，4 位小数）、`outlier_count`、`conversion_count`、`actions`（该字段动作去重列表）。数字从清洗表与 `change_log` 现数。`quality_report.md` 增加对应字段级表格。
   - `consistency.field_summary_total`：各字段 `missing_count` 之和与全局 `missing_count.from_table` 对账，不等则 `equal: false` 并进 `exceptions`。
   - 近似重复：在父版本主键去重之外，把每个单元格大小写折叠、Unicode 空白折叠、单位变体归一后拼成行键；两行行键相同但原文不逐字节相同，记 `change_log` 动作 `near_duplicate_flag`，带两行 `file:line` 与差异字段名；**两行都保留，不删**。`quality_report.json` 记 `near_duplicate_count`。不删的理由写进 `SKILL.md`：汇总表转写里的近似重复可能是同一样品的两次转写，隐藏溯源未明的行不丢。

## 本机 EXAMPLE（不进提交包、不进期次仓库）

全部在 `checks/fixtures/`（gitignored）。每个夹具一个 `check.py`：父版本 v1.2.0 退出码 1，本版本退出码 0。

| 夹具 | 父版本 v1.2.0 | 本版本 v1.3.0 |
| --- | --- | --- |
| `messy-header/` | 退出码 1（把标题行当表头，`1.5` 原样） | 退出码 0（两条元数据进 `metadata_preamble`、一条 `field_matched`、`1.5`→`1500`） |
| `encoding-faults/` | 退出码 1（`−5`、`１２`、乱码与 NUL 原样） | 退出码 0（`−5`→`-5`、`１２`→`12`、`1,234`→`1234`、NBSP 去、`'7`→`7`、`â€™s` 整体变 `'s`、`Â°C`→`°C`、NUL 清除） |
| `sentinels-lod/` | 退出码 1（`n.d.`、`<0.01` 落成不可解析文本） | 退出码 0（`NA`→entry_missing、`n.d.`→not_detected、`<0.01`→below_detection_limit 且原文在 `_raw`、阈值在 `detail`；`0`/`0.0` 原样；`imputed_cell_count=0`） |
| `inline-units/` | 退出码 1（`1.5 mg/L` 停在 `1.5`） | 退出码 0（`1.5 mg/L`→`1500` 带 `inverse_factor`；`2 µg/L`→`2`；`3.2` 按既有字段规则） |
| `workorder-rules/` | 退出码 1（无上下限的 `250` 不打标） | 退出码 0（`250` 打标留行、阈值来源写工作单第 2 步；第 1 步换算 `applied: true`；第 3 步 `impute_refused`） |
| `near-dup/` | 退出码 1（大小写折叠主键把 `s1 ` 当精确重复丢掉） | 退出码 0（`near_duplicate_flag` 一条、两行都在表里、`near_duplicate_count=1`；完全相同的 `S1` 仍去重） |
| `who-reference/` | 退出码 1（`Âµ`、全角数字、`<0.001` 三处原样） | 退出码 0（三处全修，`imputed_cell_count=0`） |
| `wide-metrics/`（父版本回归守成） | 退出码 0 | 退出码 0（`1.5`→`1500`、`-999` 记缺失、`250` 打标、`delete_refused`/`impute_refused` 在账、可逆 OK） |

`who-reference/` 出处：WHO. *Guidelines for drinking-water quality: fourth edition incorporating the first addendum.* Geneva: World Health Organization; 2017. 化学品健康参考值示例子集。本机副本手工注入两条编码残迹（一个 `Âµ`、一个全角数字）和一个 `<0.001` 检出限值。这不是平台 3 个隐藏案例，本地通过不等于平台分数。
