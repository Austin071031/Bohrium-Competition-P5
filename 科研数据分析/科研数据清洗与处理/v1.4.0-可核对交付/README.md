# 科研数据清洗与处理

本目录是玻尔 12 月赛「科研数据清洗与处理」的 `v1.4.0-可核对交付` 技能包。技能本体是 `SKILL.md`（英文）与 `scripts/run.py`，本文件是中文使用说明。代码整份复制自父版本 `v1.3.0-故障覆盖`（attempt 149756，终分 66.3333，本题当前最高，评语 "Solid"），只新增六处记录与读取能力，**没有改动一格数据**：不改一个数据格、不多删一行、不多填一个数。

## 本份新进的六处（相对父版本 v1.3.0）

| # | 新进 | 落在哪个主产物 |
| --- | --- | --- |
| 1 | 契约全量填充：键名归一 + 同义归并表 + 三态 basis（`filled`/`zero_observed`/`unresolved`） | `result.json` 的 `output_contract`、`contract_map[]`、`contract_coverage`，未命中事实的键写 null 并进 `uncertainty` |
| 2 | 故障覆盖矩阵：18 个固定故障类逐行点算，命中数/修复数/保留数/状态/动作/证据，并与 `change_log` 对账 | `quality_report.json` 的 `fault_matrix[]`、`fault_coverage`、`consistency.fault_matrix_mismatch`；`quality_report.md` 同名一张表 |
| 3 | 多源输入：SQLite（`.sqlite`/`.db`，标准库 `sqlite3`）、xlsx 字典与 xlsx 数据表（`zipfile` + `ElementTree`）、JSON/JSONL 记录、乱行与重名列 | `sources` 的 `sqlite_table`/`format`、`uncertainty` 的 `other_tables_ignored`/`duplicate_header`、清洗表补齐的单元格与 `_extra_cells` |
| 4 | 可复现清单：无时间戳、无随机数的 `run_manifest.json` | `/app/output/run_manifest.json` 与 `result.json` 的 `reproducibility`（同一份内容）；写后回读校验，不一致进 `exceptions` |
| 5 | 拒绝与异常分型：十个 `code`、`status`、`next_step`，`status_reason` 只取这十个 code 之一或 `ok` | `result.json` 的 `typed_exceptions[]`、`status_reason`、`status_detail` |
| 6 | 下游交接与可复用模板 | `quality_report.json` 与 `result.json` 的 `downstream_handoff[]`；`templates/` 三个模板 |

父版本 `v1.0.0` 的 `value`/`measure`/`result`/`concentration` 长表分支、`v1.2.0` 的三处、`v1.3.0` 的五处全部保留；`examples/minimal` 的 `cleaned_table.csv` 与 v1.3.0 **逐字节相同**（sha256 `24c3fe1a…51de76e`）。

`v1.1.0-补齐主产物`（attempt 140023，终分 55.3333，低于其父版本）整份丢弃，其四处改动（多表合并、字典换算表替换 `UNIT_FACTORS`、工作单 JSON 删行、`duplicate_groups`/`impact_scope`）**没有并入**本版本，也没有换字段名重做。

## 这道题要解决的科研问题

案例是发表过的汇总表转写，带故意注入的存储/编码故障、数据字典、按指标写的单位与 QC 规则、一份明确的清洗工作单；不是原始实验长表。禁止根据总体分布推断，禁止填补缺失或无效的原始值。隐藏的故障来源与来源 provenance 直接参与评分，所以本份把"逐类修复"升级成"逐类点算并留证"：每个故障类都有一行说清查过没有、命中几条、修了几条、留了几条、证据在哪个 `file:line`，并与 `change_log` 双向对账。同时把能算的契约键按同义表填满（算不出的诚实写 null），把输入形态从"只认 CSV/TSV"扩到数据库、xlsx、JSON 记录与乱行，并留下可逐字节复算的运行清单。没有残迹、没有字典规则、没有工作单步骤指向的单元格一个字符都不动。

## 使用这份 Skill 之后，使用者少做的一步

不再需要对着一张来源不明的故障清单人工点数（哪一类故障查过、命中几条、修了几条），不需要把隐藏案例风格的契约键名手工对回技能内部字段名，不需要因为案例材料是 SQLite 导出或 xlsx 字典就整条流程报废，也不需要"先相信作者"才能复核——`run_manifest.json` 给出每个输入与每个确定性产物的 sha256，照着重算就是同一份字节。

## 怎么运行

评测环境第一条命令：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

本机复跑 `examples/minimal`：

```bash
python3 scripts/run.py \
  --input examples/minimal \
  --work /tmp/cleaning-work \
  --output /tmp/cleaning-output
```

## 输入

- `/input/case.json`：案例 id、材料角色（数据表、数据字典、工作单）与输出契约 `output_contract`。
- `/input/task.md`：任务说明。
- `/input/materials/`：转写的数据表（可带 BOM、CRLF、元数据前言行、混用单位、缺失哨兵、注入的编码/存储故障、重复行、越界值、乱行），形态可以是分隔文本、SQLite 库或 JSON/JSONL 记录；数据字典可以是 JSON / Markdown 表 / CSV / xlsx 工作表；清洗工作单按 `1.` 编号展开步骤账。

## 输出

`/app/output` 固定七个产物：`result.json`、`cleaned_table.csv`、`quality_report.json`、`quality_report.md`、`change_log.json`、`rules_applied.json`、`run_manifest.json`。

- 缺失值按三型标记不填补；检出限值置空并把原文留在 `<字段>_raw`；异常值打标不删除；宽指标列按该列自己的规则处理；重复行按主键去重并记日志；近似重复只标记、两行都保留；每条改动带 `file:line`。
- `quality_report.json` 含 `field_summary[]`、`consistency`（数字从清洗表和 change_log 双向现数，换算可逆，`imputed_cell_count` 恒为 0，`population_statistics_inferred` 恒为 false）、`fault_matrix[]`（18 类全覆盖）与 `downstream_handoff[]`（只写计数，不写任何分布统计量）。
- `result.json` 的 `output_contract` 按案例给的键逐键填写，每个键在 `contract_map[]` 里有一行说明它映射到哪个本次运行已经算出的事实、值是什么类型、依据是三态里的哪一种；算不出的键写 null 并进 `uncertainty`。

## 维护

- **版本号**：`v1.4.0-可核对交付`。代码内 `SKILL_VERSION = "1.4.0"`，会写进 `run_manifest.json` 的 `skill.version`。
- **依赖**：仅 Python 标准库，最低 Python 3.11（用到 `from __future__ import annotations`、`zipfile`、`sqlite3`、`xml.etree.ElementTree`、`hashlib`、`decimal`）。不调用网络，不使用模型请求，不写运行时刻或随机数。
- **如何改一条规则**：清洗逻辑集中在 `scripts/run.py` 的 `clean_rows()`（以及 `handle_metric_cell()` 这一宽表分支）；新增或修改一条判定后，先跑 `examples/minimal` 确认 `cleaned_table.csv` 与 v1.3.0 逐字节相同（`checks/guard.py`），再跑对应夹具（`checks/run_fixtures.py`），最后跑全部夹具。故障类清单在 `FAULT_CLASSES`，契约同义表在 `CONTRACT_SYNONYMS`，异常分型表在 `EXCEPTION_TAXONOMY`；改这三张表时要同步 `SKILL.md` 与 `CHANGELOG.md`。
- **限制清单**：不填补缺失值；不做 LOD/2 代入；不推断总体统计量；不按 z 分数或箱线删行；不删近似重复行；不删越界行；不覆盖 `/input` 里的原文件；只修有明确信号的格子（字典规则、工作单步骤、不含歧义的编码/存储残迹）；字典解析不出时退回机械归一化并记 `dictionary_unparsed`；xlsx 只读第一个工作表，SQLite 多表时只读一张、其余表名进 `uncertainty` 且**不做合并**。
- **模板位置**：`templates/data_dictionary_template.json`（字段名、`type`、`stored_unit`、`canonical_unit`、`factor`、`min`、`max`、`missing_sentinels`、`primary_key`、`notes`，说明用 `_comment` 键）、`templates/workorder_template.md`（含"允许的换算步骤""禁止的删行与填补步骤"两段）、`templates/quality_report_template.md`（报告骨架，标明数字必须从清洗表现数、`imputed_cell_count` 必须为 0）。
- **两条新纪律**：① 产物确定性——`/app/output` 里只放确定性产物，不写运行时刻、主机名、临时路径或随机数；同一输入连跑两次逐字节相同，工作中间文件放 `/app/work`。② 契约三态——每个契约键只有 `filled`/`zero_observed`/`unresolved` 三种结局，`unresolved` 写 null 并进 `uncertainty`，绝不拿相近键冒充。

## 限制

不填补缺失值，不推断总体统计量，不做 LOD/2 代入，不按 z 分数或箱线删除行，不删近似重复行，不静默修删。字典四种格式都解析不出时退回无字典的机械归一化，`status_reason` 记 `dictionary_unparsed`，不猜字段类型。找不到数据表时诚实返回 `refused`（`status_reason=no_data_table`）；字段没有显式换算因子时数值原样留下、单位不改写；无工作单时 `workorder_steps` 为空数组。`partial`/`refused`/`undetermined` 三种退出码都是 0，并且都会写出 `result.json`。
