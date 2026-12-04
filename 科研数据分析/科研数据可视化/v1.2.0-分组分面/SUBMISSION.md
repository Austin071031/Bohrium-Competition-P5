# v1.2.0-分组分面

| 项 | 内容 |
| --- | --- |
| 挑战 ID | challenge-9562cc8d |
| Attempt ID | 140710 |
| 状态 | 已出分（`status=scored`，`resultsJson.harbor_status=scored`，`scoringState.state=final`，`scoreIsFinal=true`）；`outcome=partial` |
| 得分 | 65.3333 |
| 出分时间 | 2026-12-04 12:24（北京时间；平台 `updatedAt=2026-12-04T04:24:04+00:00` 换算） |
| 查询命令 | `playground status --attempt-id 140710 --json` |
| 父版本 | v1.0.0-探针（attempt 139268，终分 74.6667）。**不是** v1.1.0-增益补齐（attempt 140112，终分 66） |
| 方向 | 分组分面：低基数整数类别改分组轴、多项测量分面、每个成分对结果的分面散点；另加箱线逐组核验与 `analysis.encoding_check` |

## 父本与不继承的声明

- 代码从 `v1.0.0-探针`（attempt 139268，终分 74.6667）整份复制后只改下面三件事；`name` 仍是 `scientific-data-visualization`，运行命令仍是 `python3 "$SKILL/scripts/run.py"`。
- **不从 v1.1.0 继承**：`detect_log_scale`、`compute_significance`、`welch_t_test`、`one_way_anova`、`detect_export_spec`、`_draw_sig_bracket` 均未进入本份；不调用 `set_yscale`；不写 p 值 / t / F / ns / 星号；不解析 mm、cm、in、inch、单栏、双栏、期刊名来改画布。单面板画布保持 6.5×4.0 in，多面板只按行数加高、宽度仍为 6.5 in。
- v1.1.0 相对 v1.0.0 终分 −8.6667、评语未变（“Received and graded in full. Solid — refine for a more complete and rigorous solution.”），三条行为整份一起交、分不出是哪一条单独扣的，所以三条都不再交，也不换实现重交同一条。

## 本份新增（每条都落到图件和 `result.json` 主产物）

1. **低基数整数类别是分组轴，不是直方图的 y。** 一列仅在「整数、unique 2–8、非缺失/unique ≥ 8、列名命中 class/species/cultivar/variety/label/group/category/target/组别/类别/品种/等级、且列名不命中 age/day/week/month/year/time/dose/cycle/epoch/龄/天/周/剂量」时判为分组因子，改类型为 categorical 并进入分组轴；从直方图 y / 散点 x,y / 折线 y 的数值列里排除。任务只点一个测量列时 y 取该列；一个都没点时 y 取剩余数值列里（max−min）最大的列；点名多个时交给第 2 条分面。任务明确要分布且没有比较/分组/按类别词时仍画该列直方图。字符串类别已选对的 x/y 不改。
2. **任务要多项测量时按测量分面，不画第一列。** 同时满足「已有分组因子、任务含 each/every/all/four/measurements/各项/各指标/每个/全部/所有/四项/四个 或点名 ≥2 个非分组数值列、测量列 ≥2」时分面：每组 n≥8 箱线、否则柱；面板顺序按正文点名出现顺序、否则表头顺序；最多 8 个面板，其余写 `not_drawn`（原因 `more than 8 measures; not drawn so one figure stays readable`）。面板字母 A、B、C… 从左到右、从上到下；每行 2 个面板，宽 6.5 in，高度按行数增加。`plot_script.py` 重画同样的多面板图。
3. **「每个成分和结果的关系」不被龄期折线吞掉。** 从折线触发里去掉单独的 `relationship between` / `relationship of`（仍可进散点分支）。优先于折线：任务含 each/every/per/每个/各成分/各自、且点名一个结果列、且其余非常数数值列 ≥2 时，画分面散点：y 固定为结果列，每个预测变量一个面板，最多 8 个，顺序与第 2 条相同，多的写 `not_drawn`；不拟合直线、不设对数轴、不画显著性；每个面板图注写明成对非缺失 n。「随龄期变化」而非「每个成分」时不触发，折线分支照父本。

另两处补强（不改图型选择输出槽，只补核验与结构化检查）：

- **箱线逐组核验**：每箱新增 `quality_checks` 条目 `group_median_matches_source`，从源表重算该组 n 与中位数，对不上即 fail、`status` 走 partial。父本那条恒为 pass 的整列描述统计保留，但不代替逐组核对。柱沿用父本组均值核对 `series_means_match_source`。
- **`analysis.encoding_check`**：分组 ≥2 时写入 `palette=okabe-ito`、`colors_distinct=true`、`grayscale`（分组靠位置区分、Okabe–Ito 颜色是冗余通道）、`result=pass`。不换颜色、不为检查改图。

## 增益可验证性与创新证据

由平台在同一案例上对照基础 Agent 与 Skill Agent；本份不写自评表、不写分数、不写「高于基础 Agent」。可核验的分组 n、中位数/均值与面板清单留在 `result.json`（`analysis.chart_selection.panels`、`analysis.plotted_series`）、`figure_caption.md` 与 `quality_checks.json`。

## 本地核对

本机有 matplotlib（3.10.9）。两个仓库示例（`examples/minimal`、`examples/sqlite_case`）父本与本份各跑一次，四次进程退出码都是 0：

| 示例 | 父本 chart/x/y/series | 本份 chart/x/y/series | 一致 |
| --- | --- | --- | --- |
| minimal | line / month / chlorophyll_a / station | line / month / chlorophyll_a / station | 是 |
| sqlite_case | line / age_days / compressive_MPa / — | line / age_days / compressive_MPa / — | 是 |

本份 `analysis` 无 `axis_transforms`、`statistical_tests`、`export_spec`；`examples/minimal` 图注不出现 log10 / Welch / ANOVA / 按 mm 解析画布。

五个开发夹具（标明 EXAMPLE，放 `dev-v120/`，不进提交包、不进期次仓库；退出码指对输出槽的断言检查）：

| 夹具 | 父本输出 | 父本检查退出码 | 本份输出 | 本份检查退出码 |
| --- | --- | --- | --- | --- |
| 整数 class 1/2/3，任务 compare the classes | histogram，y=class | 1 | boxplot，x=class，y=极差最大的测量列（proline，range 582），无星号、无 log | 0 |
| 字符串 species + 四列，任务 four measurements | 单面板，只画 sepal_length，无面板字母 | 1 | 4 面板 A–D，四列都在，x 仍为 species | 0 |
| 同一张物种表，任务只点 sepal_length | 单面板箱线 y=sepal_length | 0 | 单面板箱线 y=sepal_length，图注无面板字母 A | 0 |
| 多成分 + age_days，任务 each component and strength | line，x=age_days | 1 | 分面散点，y=strength_MPa，面板 x 含 cement/slag/water/age_days，无拟合线 | 0 |
| 只有 age_days + strength_MPa，任务「强度随龄期变化」 | 折线 | 0 | 折线，x/y 与父本相同 | 0 |

`examples/sqlite_case`（龄期折线）本份 chart/x/y/series 与父本相同，检查退出码 0。

## 出分卡

- [x] 父本 = v1.0.0-探针（139268，74.6667），不是 v1.1.0
- [x] v1.1.0 的对数轴 / Welch/ANOVA / 栏宽解析未进入本份
- [x] 三个新行为各改了主产物输出槽（整数类别→分组轴、多项测量→分面、每成分→分面散点）
- [x] 箱线逐组核验 `group_median_matches_source` + `analysis.encoding_check`
- [x] 五个开发夹具 + 两个仓库示例核对通过（退出码如上）
- [x] 增益可验证性与创新证据不自证，交平台对照
- [x] 包形状按 v1.0.0 落点；`name` 仍为 `scientific-data-visualization`；一条运行命令
- [x] 不领 GitHub 公开链接 5 分（包内无 `GITHUB_URL.txt`，仓库保持私有）
- 出分后在此回填终分与评语

评语与 zeroReason 原文见下（`scoringDetails.summary` 与 `scoringState.zeroReason`；`execLog` 平台返回为空）。

<!-- platform-verbatim attempt=140710 -->
- scoringDetails.summary: Received and graded in full. Solid — refine for a more complete and rigorous solution.
- scoringState.zeroReason: null
- execLog: （空，平台该字段为 null）
- scorecard: {"harbor_replay_executed": 1, "harbor_reward": 0.65333333, "harbor_score": 65.33333300000001, "trace_score": null}
- outcome: partial
<!-- /platform-verbatim attempt=140710 -->
