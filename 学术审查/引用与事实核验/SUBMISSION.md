# 引用与事实核验

- 赛道：学术审查
- 挑战 ID：`challenge-cbe96f01`
- 题目链接：https://play.bohrium.com/challenge/challenge-cbe96f01

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-审证链 | `学术审查/引用与事实核验/v1.0.0-审证链` | 150429 | 已出分 | 0 | 一条 prepare→判读→check→finalize 审证链：分层队列、逐字闸门、契约透传、审计报告；六类覆盖与 16 行落点 |
| v2.0.0-引证核验 | `学术审查/引用与事实核验/v2.0.0-引证核验` | 150926 | 已出分 | 69.3333 | 转向对齐评分细则六类得分点：立场/引用/证据判读 + 四值引用判定 + orphan/ambiguous/uncited 绑定 + 来源状态机 + fail-closed 闸门 + 契约透传；22 文件、selftest 0、四种退化输入均写出 result.json |

## 榜单

| 项目 | 数值 |
| --- | --- |
| 已出分次数（含 0 分） | 2 |
| evaluation_error 次数 | 0 |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 0 |
| 待出分次数 | 0 |
| 最高终分 | 69.3333（attempt 150926） |
| 榜单分 | 69.33 |
| rank | 22（共 31 名） |
| 上一名差距 | 0.34（rank 21，微信用户3SWc，score 69.67，attempts 3） |
| 下一名差距 | 0.33（rank 23，bohrbc7e92，score 69.0，attempts 1） |
| 查询时间（北京时间） | 2026-12-08 22:47 |

榜单分 69.33 与仓库最高终分 69.3333 一致（榜单接口四舍五入到两位）。本账号在榜上的 attempts 为 2，与已出分次数相同。平台返回的状态字段中没有 `github_reason: not_found`；仓库保持私有，未领公开链接 5 分。平台上有、但未写入任何版本目录的 attempt：无，故不建 `提交登记说明.md`。


## 提交提示词

- 第一次提交：`第一次提交提示词.md`，落地版本目录 `v1.0.0-审证链`。方向是 `prepare → 判读 → check → finalize` 一条审证链：prepare 建主张/引用/数字队列，模型逐批判读并写四值判定，check 做 fail-closed 引文闸门，finalize 按 `output_contract` 透传写 `result.json`。
- 第二次提交：`第二次提交提示词.md`，落地版本目录 `v2.0.0-引证核验`（attempt `150926`）。第一次 0 分后转向对齐评分细则六类得分点：prepare 建分层队列、绑定引用标记、扫描来源状态；模型先判立场再判问题类型与严重度，引用支持类给四值判定与来源对象；check 做逐字引文/立场防线/严重度三问 fail-closed 闸门；finalize 契约透传写 `result.json` 与 `review_report.md`。
