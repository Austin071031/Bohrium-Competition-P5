# CHANGELOG

## v1.2.0-分组分面（父版本：v1.0.0-探针，attempt 139268，终分 74.6667）

从 `v1.0.0-探针` 整份复制，只改三处选型规则并补两处核验；**不**从 `v1.1.0-增益补齐`（attempt 140112，终分 66）继承对数轴、显著性检验、栏宽解析。

- 新增 `mark_grouping_factors`：低基数整数列（unique 2–8、非缺失/unique ≥ 8、列名命中分组词且不命中序数词）改判 categorical 进分组轴，不再画类别代码直方图；单测量未点名时取极差最大的测量列。
- 新增多项测量分面：each/all/four/measurements/各项/每个 等触发词或点名 ≥2 数值列时，按测量分面，面板 A–H（最多 8），其余写 `not_drawn`；每行 2 面板、宽 6.5 in、高度按行数增加。
- 新增每成分分面散点：each/every/per/每个/各成分/各自 且点名结果列时，每个预测变量一个散点面板（y 固定为结果列）；`relationship between/of` 从折线触发中移除。
- 新增箱线逐组核验 `group_median_matches_source`（每箱重算 n 与中位数）与 `analysis.encoding_check`（分组 ≥2 时，Okabe–Ito、位置区分、pass）。
- `render`、`write_plot_script`、`caption_of`、`verify`、`build_spec` 支持多面板；`plot_script.py` 重画同样的多面板图。
- 守成：`examples/minimal` 与 `examples/sqlite_case` 的 chart/x/y/series 与 v1.0.0 逐项相同；不设对数轴、不做检验、不解析 mm/cm/in/栏宽；画布单面板 6.5×4.0 in。
- 本机核对：两个示例 + 五个开发夹具（`dev-v120/`，不进包不进仓库）全部退出码 0，输出槽断言通过。

## v1.0.0-探针（父版本：无）

本版本只做一件事：交一份能在评测预算内跑通并落盘契约主产物的骨架，不加方向检查。

- 新建 `SKILL.md`（英文，frontmatter `name: scientific-data-visualization`）与 `scripts/run.py`（约 1250 行，标准库 + matplotlib，不发起模型请求、不联网）。
- 管线收成五段职责：分类（BOM/编码/分隔符探测，CSV/SQLite/SQL 文本导出三种材料，逐列判类型与宽表/长表形态）、有界机械修复（去空白、精确重复行去重并留 `file:line`、数值与日期强制转换失败记为缺失而不插补）、交付核验（图上分组均值/计数与源表重算比对、三种导出文件非空校验）、契约预填（按字段名匹配产物路径，无实测值的字段写 `null` 并登记 `draft` 不确定性）、一条运行命令。
- 图型选择按数据结构与分析目的写死规则：时间/序数 x 走折线、分布走直方图（Sturges）、两连续变量走散点、无序分类比较走柱（基线固定零，误差线为样本 SD）或箱线（每组 n≥8）、构成走堆叠柱；被排除图型连同理由写入图注，饼图对无序多分类一律排除。
- 编码与可读性：Okabe–Ito 色盲安全调色板，系列同时用线型与标记区分以保灰度可辨；字号下限 7.5–10 pt，去掉上/右脊线，网格线置底。
- 发表级导出：PNG 300 dpi + PDF（`pdf.fonttype=42`，TrueType 嵌入）+ SVG（文字保留为可编辑文本），画布 6.5×4.0 in；按实际待绘文本的字形覆盖率在可用 CJK 字体中挑选字体，避免中文方框乱码。
- 新增 `examples/minimal/`（CSV 夹具：中文列名、`-999`/空值/`ND`/`未检测` 缺失哨兵、精确重复行、`2024-13` 非法日期、带单位的数值后缀）与 `examples/sqlite_case/`（SQL 文本导出夹具，对应题面固定案例给的真实 SQLite 库形态）。两份夹具本机跑通，退出码 0，`status=success`。
- 输出 `result.json`（`case_id` + 全部 `output_contract` 字段 + 诚实 `status`）、`figures/figure_01.{png,pdf,svg}`、`plot_script.py`、`reproduce.sh`、`figure_caption.md`、`data_summary.csv`、`data_table_clean.csv`、`quality_checks.json`、`run_log.jsonl`；证据一律带 `file:line`。
- 边界情形保持诚实：无可绘结构的表给 `partial` + `no_plottable_structure` 异常；无输入文件给 `partial` + `input_missing`，`result.json` 仍写出。
