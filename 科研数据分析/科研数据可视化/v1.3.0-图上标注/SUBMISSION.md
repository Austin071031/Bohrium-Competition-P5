# v1.3.0-图上标注

| 项 | 内容 |
| --- | --- |
| 挑战 ID | challenge-9562cc8d |
| Attempt ID | 141403 |
| 状态 | 已出分（`status=scored`，`resultsJson.harbor_status=scored`，`scoringState.state=final`，`scoreIsFinal=true`）；`outcome=partial` |
| 得分 | 66.3333 |
| 出分时间 | 2026-12-04 16:56（北京时间；平台 `updatedAt=2026-12-04T08:56:06+00:00` 换算） |
| 查询命令 | `playground status --attempt-id 141403 --json` |
| 父版本 | v1.0.0-探针（attempt 139268，终分 74.6667）。**不是** v1.1.0-增益补齐（140112，66），**不是** v1.2.0-分组分面（140710，65.3333） |
| 方向 | 图上标注：柱/箱线补图上 n、柱补 `error bars: SD`、散点图注 n 改绘制点数、字典单位键增加 `单位`；选图与数据几何与 v1.0.0 完全一致 |

## 父本与不继承声明

- 代码从 `v1.0.0-探针`（attempt 139268，终分 74.6667）整份复制，`name` 仍是 `scientific-data-visualization`，运行命令仍是 `python3 "$SKILL/scripts/run.py"`。
- v1.1.0（对数轴、Welch t / ANOVA 星号、栏宽解析，终分 66，−8.6667）与 v1.2.0（整数类别改分组轴、多项测量分面、每成分分面散点、`encoding_check`，终分 65.3333，−9.3334）的行为都没有进入本份：不设对数轴、不算 t/F/p、不画星号、不解析 mm/cm/in/栏宽、不改 `select_chart` 任何分支与触发词、不把整数类别改成 categorical、不分面、不从折线触发删 `relationship between`。
- 三版评语都是同一句 “Received and graded in full. Solid — refine for a more complete and rigorous solution.”，不能用来决定改哪里；本份不写增益自证卡、不写分数、不写「高于基础 Agent」。

## 本份只改的两处

1. **图上写出已经算好的 n 和 SD。** 柱状图每根柱上方写 `n=<该组 counts>`（用现有 `series` 字段，不重新分组），图内左上写 `error bars: SD`；误差线仍是样本标准差，不算 p 值、不画星号、不画括线。箱线图类别刻度写成 `名称\nn=<counts>`；箱子、须、离群点不变。折线不在点上标 n。散点图上已有的 `n = ` 保持为实际绘制点数，图注里的 n 由表行数改为同一个绘制点数（无缺失丢点时两数相同）。直方图图上 n 不动。`plot_script.py` 重画同样的 n 与 `error bars: SD` 文字。
2. **字典用「单位」时轴标目带上这个单位。** `label()` 在同列字典项没有 `unit` 时回退读 `单位`；只绑这一列，不跨列、不从 `task.md` 抓单位、不换算数值。父本已能读 `unit` 的列轴字符串与父本完全相同（`examples/minimal` 叶绿素轴不变）。

## 选图回归（本机，五次全部一致才提交）

用 v1.0.0 和本份各跑一次，`analysis.chart_selection` 的 `chart`、`x`、`y`、`series` 逐项比对：

| 输入 | 父本 | 本份 | 一致 |
| --- | --- | --- | --- |
| `examples/minimal` | 折线（line / month / chlorophyll_a / station） | 相同 | 是 |
| `examples/sqlite_case` | 折线，x=age_days | 相同 | 是 |
| 整数 class 1/2/3，`Compare the three wine classes.`（dev-v120/int_class，EXAMPLE，不进包不进仓库） | 直方图，y=class | 相同 | 是 |
| 字符串物种加四列，`Compare iris species on the four measurements.`（dev-v120/iris_multi，EXAMPLE） | 单面板箱线，只画 sepal_length | 相同 | 是 |
| 多成分加 age_days，`each mixture component and strength_MPa`（dev-v120/concrete_each，EXAMPLE） | 折线，x=age_days | 相同 | 是 |

三份折线输入的 `plotted_series`（y 值）父本与本份逐项相同。本份 `analysis` 里没有 `axis_transforms`、`statistical_tests`、`export_spec`、`encoding_check`、`panels`、`not_drawn`。

## 夹具（EXAMPLE，放 `dev-v130/`，不进包不进仓库）

| 夹具 | 父本 | 本份 |
| --- | --- | --- |
| 两组柱（4 行/组） | 图注写 n，图上无 `n=`、无 `error bars: SD`（检查退出码 1） | 图上每组 `n=4`、`error bars: SD`；图注同 n；退出码 0 |
| 两组箱线（10 行/组） | 刻度只有组名（退出码 1） | 刻度 `A\nn=10`、`B\nn=10`；退出码 0 |
| 单位夹具（同 minimal 表，字典 `chlorophyll_a` 只有 `单位`） | y 轴无 μg/L（退出码 1） | y 轴为 `叶绿素a (μg/L)`，`plotted_series` 与父本逐项相同；退出码 0 |

守成：`examples/minimal`（字典键为 `unit`）y 轴字符串父本与本份相同；两个仓库示例退出码都是 0。`plot_script.py` 独立重跑（`python3 plot_script.py`）退出码 0，重画出的 SVG 与管线渲染的 n 文字逐项相同。使用者少做的一步：不用再把样本量抄到柱或箱子上、不用再把字典里的「单位」抄到轴上。

## 出分卡

- [x] 父本 = v1.0.0-探针（139268，74.6667）
- [x] v1.1.0、v1.2.0 的行为均未进入
- [x] 只改两处：图上 n/SD 标注、`单位` 键回退
- [x] 五份选图回归与父本逐项一致
- [x] 两个仓库示例退出码 0
- [x] 增益不自证，交平台对照
- [x] 包形状按 v1.0.0 落点
- [x] 不领 GitHub 公开链接 5 分（无 `GITHUB_URL.txt`，仓库保持私有）
- 出分后在此回填终分与评语

评语与 zeroReason 原文见下（`scoringDetails.summary` 与 `scoringState.zeroReason`；`execLog` 平台返回为空）。

<!-- platform-verbatim attempt=141403 -->
- scoringDetails.summary: Received and graded in full. Solid — refine for a more complete and rigorous solution.
- scoringState.zeroReason: null
- execLog: （空，平台该字段为 null）
- scorecard: {"harbor_replay_executed": 1, "harbor_reward": 0.66333333, "harbor_score": 66.33333300000001, "trace_score": null}
- outcome: partial
<!-- /platform-verbatim attempt=141403 -->
