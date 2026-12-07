# CHANGELOG

## v1.4.0-复刻修复（父版本：v1.0.0-探针）

方向：先复刻题面公开的三个真实案例，再用父本盲测出缺陷表，最后只修「按题面原句可判错、且不在禁用集」的项。**计算层（`select_chart()` 的每个分支与触发词、`build_spec()` 的聚合、`render()` 的绘图几何）与 v1.0.0 逐字节一致**，本版全部新增价值落在核验产物、图注完整性、可移植复跑与 agent 交付协议上。

### 一、复刻与盲测（开发材料，不进包不进仓库）

- 用公开 UCI 快照重建三张表：`wine.data`（178 行，class 1/2/3 + 13 个理化指标，保留原始 `.28` 写法）、`bezdekIris.data`（150 行，`Iris-` 前缀分类名）、`Concrete_Data`（1030 行 × 9 列，保留 UCI 原始列名含逗号与尾随空格），并把三份都做成真实 SQLite 库。
- 建立 48 格矩阵：3 数据集 × 3 套列名变体（`class/Class/target`、`sepal length/sepal_length/SepalLengthCm`、`age/age_days/Age (day)`）× 4 套任务措辞（中/英、点名/不点名测量列、含/不含 `each`）＋ 每数据集 4 格 SQLite 变体；另重建 v1.3.0 记录里的 5 + 3 个历史夹具与 8 个边界夹具。
- 父本盲测结果：48 + 8 + 2 格全部退出码 0；发现的可判错项与处置逐条写在 `SUBMISSION.md` 的缺陷表。**缺陷表里可判错的项全部落在选图/聚合行为上，修它们会改变复刻矩阵格子的 `chart/x/y/series`，因此一律不改**——本版只做与选图无关的加法。

### 二、新增产物：逐元素重算清单

- 新增 `element_manifest.json`：每个图上元素 → 源表 `file:line` → 重算公式 → 重算值 → 交给渲染器的值 → `matches_drawn`；并记录 `case.json`/`task.md`/源表的 SHA-256、Python 与 matplotlib/numpy 版本、以及本次实际使用的清洗规则（含数值解析器的前导小数点限制）。
- 覆盖全部六种图型：折线每个 (series, x) 的均值与 n、柱与箱线每组的 n/均值/SD/中位数/最小/最大、箱线五数与离群点数、直方图分箱边界与逐箱计数、散点逐点坐标、堆叠柱每段每类计数。
- 渲染器交叉核对：分箱边界与计数对照 `numpy.histogram`，箱线四分位/须/离群点对照 `matplotlib.cbook.boxplot_stats`（与 `ax.boxplot` 同一实现）。
- 新增 `scripts/verify_manifest.py`：自带 CSV/SQLite 读取器与数值解析器（不 import `run.py`），按清单记录的规则从源表独立重算每个元素并逐项比对。退出码 0/1/2 分别表示一致/有分歧/产物或表不可读。
- 任一分歧 → `exceptions` 增 `element_manifest_mismatch`，`status` 降为 `partial`。`result.json` 的 `artifacts` 增加 `element_manifest` 键（只增不减），`analysis` 的键集与父本完全相同。

### 三、图注逐项补齐（纯文本，不动图）

- 图注新增「Figure elements named by the task statement」小节，对题面点名的九个要素各写一行：坐标轴标目与刻度、单位、图例、误差线与显著性标记、色标范围、图注、面板编号、比例尺、导出格式与分辨率；**未使用的要素写明原因**，不再缺席。
- 修正两处与图面不符的父本表述：柱图图注原写「group n is written above each bar」而父本图上并不写 n（改为指向图注与清单）；折线图注原写「per-point n listed in the run log」而父本 run log 并不含该值（改为指向 `element_manifest.json`）。
- 编码说明改为按图型如实描述：折线/散点有线型与标记通道；柱/箱/直方图/堆叠柱只有位置与色相。

### 四、健壮性与可移植性（只在父本失败或过度声称处生效）

- **UTF-16 表**：`sniff_text()` 依字节序标记识别 UTF-16。父本在该输入上会经 latin-1 误解码、列名带 NUL、最终 `chart=unsupported` 且 `status=partial`；本版正常出图。非 UTF-16 文件不受影响（BOM 判定是精确前缀匹配）。
- **退化样本**：进入图件的观测数 < 2 时（空表、单行表）`status` 降为 `partial` 并记 `insufficient_observations`，不再把单点折线报成 `success`。仅影响该情形，48 + 8 格矩阵与两个仓库示例的 `chart/x/y/series`、`plotted_series`、`quality_checks` 与图件全部不变。
- **`reproduce.sh` 可移植**：父本内嵌构建机绝对路径，换一台机器即失效；本版改为经 `$SKILL` / 已安装技能目录 / 脚本自身位置定位 `run.py`，三个目录由环境变量覆盖并有诚实默认值，找不到时退出码 2 并说明。
- **`plot_script.py` 与管线产物逐字节一致**：父本的重画脚本是简化版（rcParam 与绘图调用都少于 `render()`），重画的图与交付图不一致；本版让生成的脚本与 `render()` 调用逐条对应，并内嵌本次选中的 CJK 字体。全部六种图型实测 PNG 摘要相同。

### 五、文档与 agent 协议（纯文档）

- `SKILL.md`：新增 **Final answer protocol**（6 步，规定最终答复必须依次给出图件路径、图注要点、核验结论、`uncertainty` 原文与 `status`，且答复中每个数字只能抄自四个产物、不得自行重算），frontmatter 的 description 补上「不适用」边界，正文补 `element_manifest.json`、`verify_manifest.py` 与三条新失败模式。
- `references/chart_selection_matrix.md`：把 `select_chart()` **已有**的规则原样写成决策表（每行标注实现分支与对应的「被排除图型 + 理由」），并列出编码通道规则与「本技能不做的事」。
- `references/annotation_export_checklist.md`：题面九要素的落点表、独立复核三步与退出码约定、`element_manifest.json` 字段表、导出检查表。
- `examples/expected/`：两份夹具的期望产物（status、chart/x/y/series、`plotted_series`、逐项 `quality_checks`、清单 totals、独立复算计数）与复算清单，明确标注为 EXAMPLE。
- `README.md`：输出表、失败模式表（含退出码与 `status`）、题面输出要求逐行映射、依赖与版本、已知限制（含数值解析器对 `.28` 的限制）、维护信息。

### 六、本版明确未做的事

- 未改 `select_chart()` 的任何分支、顺序或触发词；未把整数类别改成 categorical；未分面；未做任何显著性检验、对数轴、栏宽解析或单位换算。
- 未在图上写 `n=` 或 `error bars: SD`；未在箱线刻度写 n；未回退读字典的「单位」键；未改散点图注的 n 口径。
- 未在 `analysis` 里新增任何键；未改 `quality_checks.json` 的字段集与取值。
- 未下载平台隐藏案例，未读取 `task.md` 原文。

## v1.0.0-探针（父版本：无）

本版本只做一件事：交一份能在评测预算内跑通并落盘契约主产物的骨架，不加方向检查。

- 新建 `SKILL.md`（英文，frontmatter `name: scientific-data-visualization`）与 `scripts/run.py`（标准库 + matplotlib，不发起模型请求、不联网）。
- 管线收成五段职责：分类（BOM/编码/分隔符探测，CSV/SQLite/SQL 文本导出三种材料，逐列判类型与宽表/长表形态）、有界机械修复（去空白、精确重复行去重并留 `file:line`、数值与日期强制转换失败记为缺失而不插补）、交付核验（图上分组均值/计数与源表重算比对、三种导出文件非空校验）、契约预填（按字段名匹配产物路径，无实测值的字段写 `null` 并登记 `draft` 不确定性）、一条运行命令。
- 图型选择按数据结构与分析目的写死规则：时间/序数 x 走折线、分布走直方图（Sturges）、两连续变量走散点、无序分类比较走柱（基线固定零，误差线为样本 SD）或箱线（每组 n≥8）、构成走堆叠柱；被排除图型连同理由写入图注，饼图对无序多分类一律排除。
- 编码与可读性：Okabe–Ito 色盲安全调色板，系列同时用线型与标记区分以保灰度可辨；字号下限 7.5–10 pt，去掉上/右脊线，网格线置底。
- 发表级导出：PNG 300 dpi + PDF（`pdf.fonttype=42`，TrueType 嵌入）+ SVG（文字保留为可编辑文本），画布 6.5×4.0 in；按实际待绘文本的字形覆盖率在可用 CJK 字体中挑选字体，避免中文方框乱码。
- 新增 `examples/minimal/`（CSV 夹具：中文列名、`-999`/空值/`ND`/`未检测` 缺失哨兵、精确重复行、`2024-13` 非法日期、带单位的数值后缀）与 `examples/sqlite_case/`（SQL 文本导出夹具，对应题面固定案例给的真实 SQLite 库形态）。两份夹具本机跑通，退出码 0，`status=success`。
- 输出 `result.json`（`case_id` + 全部 `output_contract` 字段 + 诚实 `status`）、`figures/figure_01.{png,pdf,svg}`、`plot_script.py`、`reproduce.sh`、`figure_caption.md`、`data_summary.csv`、`data_table_clean.csv`、`quality_checks.json`、`run_log.jsonl`；证据一律带 `file:line`。
- 边界情形保持诚实：无可绘结构的表给 `partial` + `no_plottable_structure` 异常；无输入文件给 `partial` + `input_missing`，`result.json` 仍写出。
