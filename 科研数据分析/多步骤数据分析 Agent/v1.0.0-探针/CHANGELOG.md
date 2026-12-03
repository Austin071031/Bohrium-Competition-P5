# CHANGELOG

## v1.0.0-探针

本题首个版本，父版本「无」。只做一件事：交出一份能跑通的骨架，让主产物尽早落盘，不加方向检查。

- 新建 `SKILL.md`（英文，frontmatter `name: multi-step-data-analysis`，与技能目录名一致）：写清用途、适用与不适用条件、一条调用命令、输入输出表、五段职责、状态判定口径、边界、示例与依赖、本机自查方法。
- 新建 `scripts/run.py`（约 1.7k 行，stdlib + 可选 matplotlib/scipy，0 模型请求，异常兜底也落 `result.json` 且退出码为 0）。收成五段职责：
  - 分类：定位 `case.json`/`task.md`，解析 `materials` 角色并判型（`csv`/`tsv`/`json`/SQLite `.db`/`.sql` 文本转储），文本按 UTF-8-BOM → UTF-8 → GBK → latin-1 逐级回退并记录所用编码；`case.json` 不可解析时从原始文本回捞 `case_id`/`materials`/`output_contract`；案例未声明但输入树里存在的表型文件也读入并记 `undeclared_material`。
  - 有界机械修复：列名对齐数据字典（`exact`/`alias`/`substring`，未映射列保留原名并上报，字典中未出现的列记 `missing_column`）；缺失单元格按列分类为 `empty`/`sentinel`/`nan` 后保持缺失、不填补；仅当字典声明了换算因子才换算（`kPa->MPa`、`ratio->%`），未声明的单位差异保留原数量级并记 `unit_unresolved`；越界值打标且保留原值；精确重复行删除保留最早源行号；主键冲突两行都保留并打标；字典未声明类型时按「非哨兵单元格 ≥80% 为纯数字」推断数值列，依据写入 `rules.type_inference`。
  - 分析：描述统计（n/mean/sd/median/q1/q3/min/max 与列内缺失数）；分组字段依次按字典声明、`task.md` 提及、最低基数选取并记录 `group_basis`；两组 Welch t 检验、多组单因素 ANOVA F，附 Levene 型方差齐性筛查与最小样本量闸门（任一组 n<2 拒绝比较）；效应量 Cohen's d、η²；配对完整 Pearson 相关；图形（分组均值柱标 n、直方图、散点）的聚合值一律从清洗表重算。
  - 交付核验：回读 `cleaned_table.csv` 重算每个上报均值并要求误差为 0；检查图形存在且体积非平凡；检查 `result.json` 可解析、`case_id` 在位、契约字段无缺失；检查交付文本无 `FILL`/`PLACEHOLDER`/`TODO`/`XXX`/`TBD`。
  - 契约预填：`output_contract` 每个键映射到交付产物；映射不到的键写入实测事实并标 `{"draft": true, "declared_requirement", "measured", "next_step"}`，列入 `draft_contract_fields`，状态保持 `partial`。`result.json` 在分类阶段后即写出第一版，随证据增长覆盖。
- 新建 `examples/minimal/` 示例夹具（合成、标注 EXAMPLE）：`case.json`（含 8 字段 `output_contract`）、`task.md`、`materials/curing_strength_raw.csv`（32 行原始数据，注入别名列名、`N/A`/`-`/`pending` 缺失、`32700 kPa`、`55 %`、950 °C 越界温度、精确重复行、`C-011` 主键冲突、`see lab notebook` 非数值文本）、`materials/dictionary.json`（字段类型/单位/上下限/别名/主键/分组字段/换算因子）。
- 新建 `examples/minimal/expected_output.md`：该夹具的示意输出与部分/拒绝路径说明，标明为示例。
- 新建中文 `README.md` 与本 `CHANGELOG.md`。
- 本地夹具检查（示例夹具）：`python3 scripts/run.py --input examples/minimal --work /tmp/probe-work --output /tmp/probe-out` 退出码 0，输出 `status=success`、`all_checks_passed=true`、32 行进 31 行出、8 张图，计数 `missing_sentinel=3`、`type_error=1`、`unit_converted=2`、`out_of_range=1`、`pk_conflict=1`、`row_dropped_exact_duplicate=1`。初版无父版本，故没有「改动前」退出码。
- 失败模式夹具（`/tmp` 下临时构造，不入库）：仅表头的 CSV + 真实 SQLite 库 → `partial`（无字典）并完成 iris 分组比较；`case.json` 截断不可解析 + `.sql` 转储 + latin-1 字节 + 未知契约键 → `partial` 且三个未知键落为 draft；空输入目录 → `partial` 且不回退到示例数据；仅 PDF 材料 → `partial` 并记 `unsupported_format`。四例退出码均为 0。
- 修掉的三处骨架缺陷：核验阶段先于 `result.json` 写出导致契约完成度检查自相矛盾；显式 `--input` 指向空目录时静默回退到 `examples/minimal` 从而分析错数据；数值类型只在字典声明时生效导致无字典案例统计与图形全空。
