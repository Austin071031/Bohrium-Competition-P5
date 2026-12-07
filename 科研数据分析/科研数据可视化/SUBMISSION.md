# 科研数据可视化

- 赛道：科研数据分析
- 挑战 ID：`challenge-9562cc8d`
- 题目链接：https://play.bohrium.com/challenge/challenge-9562cc8d

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-探针 | 科研数据分析/科研数据可视化/v1.0.0-探针 | 139268 | 已出分 | 74.6667 | 五段式出图骨架：材料分类→有界机械准备→按数据结构选图并色盲安全编码→图上元素与源表重算核验→契约全字段预填（不加方向检查） |
| v1.1.0-增益补齐 | 科研数据分析/科研数据可视化/v1.1.0-增益补齐 | 140112 | 已出分 | 66 | 增益补齐：对数轴检测 + 分组显著性标注（Welch t/ANOVA）+ 目标期刊栏宽适配，父版本 v1.0.0-探针 |
| v1.2.0-分组分面 | 科研数据分析/科研数据可视化/v1.2.0-分组分面 | 140710 | 已出分 | 65.3333 | 分组分面：低基数整数类别改分组轴 + 多项测量分面 + 每成分分面散点，父版本 v1.0.0-探针 |
| v1.3.0-图上标注 | 科研数据分析/科研数据可视化/v1.3.0-图上标注 | 141403 | 已出分 | 66.3333 | 图上标注：柱/箱线图上 n + error bars: SD + 散点图注 n 改绘制点数 + 字典「单位」键回退，父版本 v1.0.0-探针 |
| v1.4.0-复刻修复 | 科研数据分析/科研数据可视化/v1.4.0-复刻修复 | 149793 | 已出分 | 72.6667 | 先复刻 UCI Concrete/Iris/Wine 三案例并建 48 格措辞×列名矩阵盲测父本；**计算层与 v1.0.0 逐字节一致**，新增 element_manifest.json 逐元素重算清单 + verify_manifest.py 独立复核；图注按题面九要素逐项补齐并修正两处与图面不符表述；UTF-16 BOM 解码与退化样本诚实 partial；reproduce.sh 可移植、plot_script.py 重画与管线逐字节一致；父版本 v1.0.0-探针 |

## 出分回填记录

本题在建立本目录前没有任何已登记的 attempt（题级表原为空），因此按开荒规则只交 1 个探针包（attempt 139268，bundle 66277 字节，sha256 9b2871dd20cc446b87fbbf0913ec15edf2ece26db407402e00a6594af5dcb0bc，配额 used 1/5）。

本文件的历史排队记录（外层 `status=submitted`、`scoringState.state=queued`、`scoreIsFinal=false`）已被 2026-12-03 的正式出分取代，以「榜单」一节与上表为准。

## 榜单

统计口径：本题本账号的提交共 5 次（`playground attempt list --challenge-id challenge-9562cc8d --limit 100 --json` 单页返回 5 条，`next_cursor` 为空，无其他分页），全部已在版本目录登记，无「平台上有、仓库没写过」的 attempt，因此 `提交登记说明.md` 无新增条目。分类依据 `playground status --attempt-id ID --json` 的 `status`、`resultsJson.harbor_status`、`resultsJson.non_scored_subtype`、`scoringState.scoreIsFinal`、`scoringState.state` 与 `execLog`。

| attempt | 版本 | status | harbor_status | scoreIsFinal / state | 分类 | score |
| --- | --- | --- | --- | --- | --- | --- |
| 139268 | v1.0.0-探针 | scored | scored | true / final | 已出分 | 74.6667 |
| 140112 | v1.1.0-增益补齐 | scored | scored | true / final | 已出分 | 66 |
| 140710 | v1.2.0-分组分面 | scored | scored | true / final | 已出分 | 65.3333 |
| 141403 | v1.3.0-图上标注 | scored | scored | true / final | 已出分 | 66.3333 |
| 149793 | v1.4.0-复刻修复 | scored | scored | true / final | 已出分 | 72.6667 |

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 5 |
| evaluation_error 次数 | 0 |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 0 |
| 待出分次数 | 0 |
| 最高终分（已出分记录最大 score） | 74.6667（attempt 139268，v1.0.0-探针） |
| 榜单分 | 74.67 |
| rank | 10 |
| 上一名差距 | 1.00（rank 9 Mingjun Xu，score 75.67，attempts 1；75.67 − 74.67 = 1.00） |
| 下一名差距 | 0.34（rank 11 henry，score 74.33，attempts 5；74.67 − 74.33 = 0.34） |
| 查询时间 | 2026-12-07 23:32（北京时间） |

榜单接口：`GET https://play.bohrium.com/api/leaderboard?challenge_id=challenge-9562cc8d`（单题榜，查询参数名为 `challenge_id`；本榜 29 行），本账号行 `userId=a0516`、`name=A0516`、`attempts=5`，直接采用该行 `rank=10` 与 `score=74.67`，未自行重排。仓库最高终分 74.6667 与榜单分 74.67 为同一条记录（attempt 139268）的两种精度，数值一致，无分歧。四次后续提交 140112（66）、140710（65.3333）、141403（66.3333）、149793（72.6667）都低于父版本，本题最高分仍取 74.6667，不取最新一次提交；配额已用满 5/5。附加分：状态中无 `github_reason: not_found`，仓库保持私有，未领 GitHub 公开链接 5 分。
