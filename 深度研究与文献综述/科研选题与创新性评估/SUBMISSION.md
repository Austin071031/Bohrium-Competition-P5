# 科研选题与创新性评估

- 赛道：深度研究与文献综述
- 挑战 ID：`challenge-041f89c5`
- 题目链接：https://play.bohrium.com/challenge/challenge-041f89c5
- 作品链接：https://github.com/Austin071031/Bohrium-Competition-P5/tree/main/深度研究与文献综述/科研选题与创新性评估/v1.0.0-选题评估

## 题目要点（只取自 `GET /api/challenges/{id}` 的 content）

- 主产物：四个连在一起的交付——可检验的问题定义、按任务/方法/数据/评价/结论的已有工作比较矩阵、区分方法/数据/场景/结论的创新点台账、带条件且前提有来源或标为假设的可行性判断。
- 判据：研究问题要拆成可检验表述；创新点要与最近工作逐条划界；可行性结论每个前提要么有来源要么标为假设；每条判断可回链到具体文献位置。
- 要求：结果保留输入标识、主结果、证据/来源定位、运行状态和不确定性；提交包根 `SUBMISSION.md`（好任务/好作品/好效果）。
- 评分维度：实际效果 40（任务完成 15 / 结果正确 15 / 完整 5 / 可核验 5）、使用增益 25（质量 15 / 效率 5 / 可验证 5）、创新增益 15（新能力 5 / 方法 5 / 证据 5）、可靠体验 10（调用 3 / 稳定 4 / 异常 3）、生态贡献 10（文档 3 / 复用 4 / 分享 3）。GitHub 公开链接另加 5 分。

## 版本总表

| 版本 | 路径 | Attempt | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-选题评估 | `v1.0.0-选题评估/` | 161976 | evaluation_error（`JudgeUnavailable`，不算已出分） | 无（外层 `score: 0` 不是 0 分） | 四项选题交付：可检验问题定义 + 任务/方法/数据/评价/结论比较矩阵 + 创新点增量台账（逐条覆盖判定）+ 带条件可行性判断（前提有来源或标假设）；十方面恒全量拆解；fail-closed 闸门；selftest PASS 61/61 |
| v1.1.0-前提闸门 | `v1.1.0-前提闸门/` | 163408 | scored / final（`harbor_status: scored`、`scoreIsFinal: true`，`outcome: partial`） | **66 / 100** | 方向一·上游证据真实性：前提台账逐条准入（逐字引文 + 页码 + 行号三档），可用性主张须处置性表述，反证只认同名词数字冲突；`feasible` 不可达当任一前提为假设；selftest PASS 38/38 |
| v1.1.0-增量划界 | `v1.1.0-增量划界/` | 163412 | evaluation_error（`JudgeUnavailable`，不算已出分） | 无（外层 `score: 0` 不是 0 分） | 方向二·下游增量划界：五维比较矩阵 + 逐维 delta + 增量四型 + 区别性术语覆盖判定 + go/revise/no_go；`uncertainty.scope` 限缩为相对提供工作集；selftest PASS 29/29 |

两个方向相互独立、零共享文件：`v1.1.0-前提闸门` 只判可行性前提能否成立（不问创新），`v1.1.0-增量划界` 只判增量边界（不问可行性），脚本模块、references、示例材料、契约字段均不重叠。

## 榜单

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 1 |
| evaluation_error 次数 | 2 |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 0 |
| 待出分次数 | 0 |
| 最高终分 | 66（attempt `163408`，`v1.1.0-前提闸门`） |
| 榜单分 | 66 |
| rank | 17 |
| 上一名差距 | 0.67（rank 16，白露霜，score 66.67，attempts 1） |
| 下一名差距 | 0.33（rank 18，陈勇润，score 65.67，attempts 8） |
| 查询时间（北京时间） | 2026-12-16 17:33 |

- 榜单来源：`GET https://play.bohrium.com/api/leaderboard?challenge_id=challenge-041f89c5`，返回 38 行；本账号行 `userId a0516` / 显示名 `A0516`，rank 17，score 66.0，attempts 1。榜单分 66 与仓库最高终分 66 一致。
- 附加分：平台未返回 `github_reason: not_found`；仓库保持私有，本题未领 GitHub 公开链接 5 分附加分。不改仓库可见性，也不据此重交。
- attempt 列表：`playground attempt list --challenge-id challenge-041f89c5 --limit 100 --json` 返回 3 条（`163412`、`163408`、`161976`），`next_cursor` 为 null；三个号都已写在对应版本目录，无仓库外 attempt，未新建 `提交登记说明.md`。

## A/B 验证摘要（本地真实材料，不进提交包）

- 两条臂输入 12 文件逐字节相同（sha256 校验）。
- 五维度考察内容行为覆盖 recall：基础 0.3125 → 技能 1.0000；precision 0.8387 → 1.0000；quote veracity 0.8387 → 1.0000；locator veracity 0.8387 → 1.0000。
- 打分脚本 `score_topic_ab.py` 退出码 0，六项闸门全过；verdict 摘要见版本目录 `SUBMISSION.md`。

## 备注

- 平台 3 个隐藏案例未拉取、未放进包；金标准建立在本机真实公开材料上。
- 本地 A/B 通过是必要不充分，不作为平台得分写入任何位置。
- 161976 的失败在判官启动阶段（`JudgeUnavailable`），不是包结构被拒；不原样重交。
