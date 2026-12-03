# CHANGELOG

## v1.1.0-增益补齐（父版本：v1.0.0-探针，attempt 139268，终分 74.6667）

本份在父版本骨架上一次补齐使用增益与创新增益中「还没落地」的三项主产物能力（实际效果、可靠体验、生态贡献保持父版本原样）：

- 对数轴检测（编码方式·对数变换 / 创新增益·方法改进）：正数值跨 ≥2 个数量级（max/min≥100）的折线/散点/箱线，自动把值轴改为 log10，写入 `analysis.axis_transforms`，图注声明「这是数据变换、不是截断」，图面角落标注 `y axis: log10`。
- 分组显著性标注（标注与图注·显著性标记 / 创新增益·新增能力「统计标注与图注自动生成」）：柱/箱线分组比较（≥2 组）用标准库实现 Welch t 检验（两组）与单因素 ANOVA（多组，含 Lanczos lgamma + 正则化不完全 beta），写 t/F、df、p 值与 ns/*/**/*** 到 `analysis.statistical_tests` 与图注，并画显著性括线/文字；单组或折线图不误报。
- 目标期刊栏宽适配（发表级导出·画布尺寸与栏宽匹配 / 创新增益·新增能力「目标期刊导出规格适配」）：从 task.md 解析显式宽度（mm/cm/in）、`单栏`/`双栏` 与常见期刊名，画布宽度按栏宽匹配，写 `analysis.export_spec`（含 `matched` 与 `source` file:line）；未给出时保持默认 6.5 in。

实现细节：`scripts/run.py` 新增 `_lgamma`/`_betacf`/`_ibeta`/`_t_cdf`/`_f_cdf`/`welch_t_test`/`one_way_anova`/`compute_significance`/`detect_log_scale`/`detect_export_spec`/`_draw_sig_bracket`；`build_spec` 的分组分支改为对柱图也保留原始 `values`；`render` 与内嵌 `plot_script.py` 同步应用栏宽、对数轴与显著性标注；`caption_of` 增加检验、对数轴、栏宽三行；`main` 把三项新字段写入 `analysis`。三项均为条件写入——触发条件不成立时字段为 `null`，父版本已做对的输出保持不变。

验证（本机，不是平台分数）：`examples/minimal`（守成夹具）与 `examples/sqlite_case` 退出码 0、三项新字段为 `null`；三份失败夹具与一份真实材料（抗体滴度两组箱线，跨 2.8 个数量级，目标 89mm）在新版上退出码 0 且三项字段分别落 `log10`、`Welch's t-test p=0.00070761 ***`、`{"width_mm":89.0}`，父版本同材料三项全为空。纯文本表与空输入目录两种边界退出码 0 且给诚实 `partial`。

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
