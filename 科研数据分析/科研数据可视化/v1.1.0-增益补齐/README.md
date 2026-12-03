# 科研数据可视化 v1.1.0-增益补齐

本目录是玻尔 12 月赛「科研数据分析 / 科研数据可视化」的增益补齐版本技能包，父版本 `v1.0.0-探针`（attempt 139268，终分 74.6667）。技能本体为英文 `SKILL.md` 与 `scripts/run.py`；本文件与 `CHANGELOG.md` 为中文说明。本份在父版本五段式出图骨架上一次补齐三项「还没落地」的主产物能力，不另占实际效果、可靠体验、生态贡献一轮。

## 这道题要解决的科研问题

科研数据可视化不是「画张图」，而是从原始数据表到可投稿图件的一条链条：先确认数据口径（缺失值、异常值、重复记录如何处理），再判断能否安全编码，然后选图表类型、决定编码通道（位置、长度、颜色、形状、分面）、补标注与图注，最后按期刊要求导出。题面列出的典型失败是：图型与数据结构不匹配（无序分类画成饼图、时间序列画成并列柱）、坐标轴处理不当（柱图截断基线、对数轴当线性轴）、编码不可读（配色在灰度或色觉障碍下不可分辨）、标注缺失（无单位、误差线含义不明、无样本量）、导出不可用（分辨率不足、字体未嵌入、中文乱码）、过程不可复核。

本份用一条确定性 Python 管线覆盖：分类 → 有界机械准备 → 绘图（含对数轴、显著性标注、栏宽适配）→ 交付核验 → 契约预填。

## 怎么运行

技能安装目录为 `/skills/weekly-skill`，提交落点为 `/app/submission/SKILL.md`。评测环境里的第一条命令是：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

无参数时脚本自动读取 `/input/case.json` 与 `/input/task.md`，在 `/app/work` 下工作，产物写入 `/app/output`。本机用自带示例夹具复跑：

```bash
python3 scripts/run.py --input examples/minimal --work /tmp/viz-work --output /tmp/viz-out
python3 scripts/run.py --input examples/sqlite_case --work /tmp/viz-sql --output /tmp/viz-sql-out
```

退出码 0 表示 `result.json` 已写出；`result.json` 的 `status` 字段才是完成度判定（`success` / `partial` / `refused`）。

## 输入

- `/input/case.json`：`case_id`、材料角色（数据表、数据字典、工作单）与 `output_contract` 字段清单。
- `/input/task.md`：任务说明。管线从中提取分析目的（趋势/分布/相关/比较/构成）与显式点名的字段。
- 数据材料：CSV/TSV（自动探测 BOM、编码与分隔符）、SQLite 二进制库或 SQL 文本导出（题面固定案例给的是 UCI Concrete/Iris/Wine 的真实库）。

## 输出（均在 `/app/output`）

| 文件 | 内容 |
| --- | --- |
| `result.json` | 含 `case_id`、诚实 `status`、契约全部字段预填、图件与代码定位、逐系列统计、异常与不确定性清单、改动记录，另含 `analysis.axis_transforms`、`analysis.statistical_tests`、`analysis.export_spec` 三项新字段 |
| `figures/figure_01.png` | 300 dpi 位图 |
| `figures/figure_01.pdf` | 矢量，`pdf.fonttype=42`，字体以 TrueType 嵌入 |
| `figures/figure_01.svg` | 矢量，文字保留为可编辑文本 |
| `plot_script.py` | 内嵌本次聚合数值、可独立重跑出图的绘图代码 |
| `reproduce.sh` | 一条命令重跑全链条 |
| `figure_caption.md` | 可脱离正文独立读懂的图注：坐标轴标目与单位、误差线含义、显著性检验、对数轴说明、样本量、配色与线型说明、导出规格、选型理由与被排除图型 |
| `data_summary.csv` | 逐列描述统计 |
| `data_table_clean.csv` | 去重后的表，首列 `source_line` 回指源文件行号 |
| `quality_checks.json` | 图上元素与源数据的一致性校验，逐项带 `file:line` |
| `run_log.jsonl` | 机器可读步骤日志 |

## 关键方法

- 图型选择按「数据结构 + 分析目的」：时间/序数 x → 折线；分布 → 直方图（Sturges 分箱）；两连续变量 → 散点；无序分类比较 → 柱（基线固定为零）或箱线（每组 n≥8）；构成 → 堆叠柱。被排除图型连同理由写入图注，饼图对无序多分类一律排除。
- 编码：Okabe–Ito 色盲安全调色板，系列同时用线型与标记区分，保证灰度打印可辨。
- 标注：轴标目取数据字典的语义标签与单位；字典没给单位时保留源列名原文，不编造单位。柱图误差线明确写为样本标准差；散点图注标 n。分组比较（柱/箱线，≥2 组）自动跑 Welch t 检验（两组）或单因素 ANOVA（多组），把检验名、t/F、df、p 值与 ns/*/**/*** 阈值写进图注并画括线。
- 对数轴：正数值跨 ≥2 个数量级（max/min≥100）的折线/散点/箱线自动改用 log10，并在图注写明「这是数据变换、不是截断」。
- 栏宽适配：从 task.md 解析目标期刊或栏宽（89mm、单栏、双栏、期刊名），画布宽度按栏宽匹配；未给出时用默认 6.5 in。
- 中文字形：按实际待绘文本的字形覆盖率在可用 CJK 字体中挑选（实测排除只有部分字形的 AR PL 字体），避免方框乱码。
- 一致性核验：柱高、分组均值、直方图计数在成图后从源表重算并比对，任何不一致使 `status` 降为 `partial` 而非静默通过。

## 适用边界与不适用情况

- 适用：案例给出可读的数据表（CSV/TSV/SQLite/SQL），任务是选图、成图、标注与发表级导出。
- 不适用：需要实验设计、统计方法创新、论文写作或图像后期美化的任务；材料中没有可读表时，管线写 `partial` 并说明缺什么，不画无源之图。
- 不做的事：不插补缺失值、不删除异常值、不推断总体统计量、不做回归（散点不连线、不拟合趋势线）；显著性检验只用于分组比较的标注、不扩大到散点相关，不预制答案。

## 失败处理与自查

- matplotlib 缺失：统计、图注、代码照常产出，`exceptions` 记导入错误，`status=partial`，不伪造图件。
- 数据不可读 / 列缺失：记录确切路径与原因，`status=partial`。
- SQLite 查询失败：失败的 SQL 与错误一并记入 `exceptions`。
- 类别基数 > 12 的颜色编码、某列缺失 > 80%：作为可读性异常显式记录并给出建议，其余可用部分继续出图。
- 自查：执行 `reproduce.sh` 重跑，比对 `quality_checks.json` 全项 `pass`；用未登录窗口打开 PDF/SVG 检查字体；把 PNG 转灰度检查系列是否仍可区分。

## 依赖

Python 3.10+，标准库（`csv`、`sqlite3`、`statistics`、`re`、`argparse`）加 `matplotlib`（缺失时降级为 `partial`）。管线本身不发起模型请求、不联网。
