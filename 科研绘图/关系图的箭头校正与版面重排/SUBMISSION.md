# 关系图的箭头校正与版面重排

- 赛道：科研绘图
- 挑战 ID：`challenge-1233bebf`
- 题目链接：https://play.bohrium.com/challenge/challenge-1233bebf

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-初版 | `v1.0.0-初版/` | 158185 | 已出分（scored / final） | 97 | 声明关系为唯一真值，逐边对账修正箭头方向/含义，按目标版面无损重排 |
| v1.1.0-公开链接 | `v1.1.0-公开链接/` | 175609 | 已提交（排队中） | 待出分 | 管线与 v1.0.0 相同，提交根增加公开仓库 GITHUB_URL.txt |

## 提交总表

| Attempt | 版本 | 状态 | 得分 |
| --- | --- | --- | --- |
| 158185 | v1.0.0-初版 | 已出分（scored / final） | 97 |
| 175609 | v1.1.0-公开链接 | 已提交（排队中） | 待出分 |

本题最高终分取自已出分记录的最大值：**97**（attempt 158185）。该号的 Attempt ID 未写入任何版本目录 `SUBMISSION.md` 表内，按约定不自动配对版本，已登记在 `提交登记说明.md` 待人工确认。

## 提交记录

### v1.0.0-初版（attempt 158185）

- 提交时间：北京时间 2026-12-12 23:06
- 平台状态：`scored` / `final`，`scoringState.scoreIsFinal: true`
- 得分：97 / 100（`outcome: partial`，`harbor_reward: 0.97`，`harbor_errors: 0`）
- 评语：Received and graded in full. Strong submission.
- 包：`outputs/SKILL.md`（单落点），22 文件 / 72,366 字节，sha256 `cb06923f5ee0fdb60b9b2fdaf1f1513cd82bf5053f93588a392d1da9914a2ecf`
- 无 `results/` 副本，`native_trace/native_trace.jsonl` 恰好一份
- 账号：`austin0710@163.com`（a0516）
- 提交时状态：`submitted` / `queued`，`scoreIsFinal: false`（返回里的 `score: 0` 是排队占位，现已出分 97）

<!-- platform-verbatim attempt=158185 -->
- 查询时间：2026-12-14 14:41（北京时间）
- status：scored；score：97；outcome：partial
- resultsJson.harbor_status：scored；resultsJson.harbor_score：97；resultsJson.harbor_reward：0.97；harbor_errors：0
- scoringState.scoreIsFinal：true；scoringState.state：final
- scoringDetails.summary：Received and graded in full. Strong submission.
- execLog：无
- 提交时间（北京时间）：2026-12-12 23:06；出分时间：2026-12-12（updatedAt 2026-12-12T17:12:25+00:00）
- 包：`outputs/SKILL.md`（单落点），22 文件 / 72,366 字节，sha256 `cb06923f5ee0fdb60b9b2fdaf1f1513cd82bf5053f93588a392d1da9914a2ecf`
<!-- /platform-verbatim attempt=158185 -->

**做了什么**：一条命令 `python3 scripts/run.py` 完成 解析 → 对账 → 修正 → 重排 → 渲染 → 核验 → 说明。

- 声明关系为唯一真值，逐边分类 `confirmed` / `reversed` / `retyped` / `missing` / `spurious`。
- 含义决定箭头：激活→箭头、抑制→横杠、普通→圆点、双向→两端加头。
- 版面重排：最长路径分层沿目标轴摆放；源朝向≠目标朝向时强制重排；有界确定性避让；声明画布不覆盖；不删节点/标签/关系。
- 读回核验 15 项覆盖题面四维。
- 契约预填：`case_id` + 可推导字段填满，无实测值留 `null` 并记原因。

**验证**：真实 sub-agent 加载 Skill 跑真实案例（12 节点 RTK-MAPK 级联 + 故意画错的 SVG），独立脚本（只读产出 SVG 的几何与文字）判分 **7/7**；不加载 Skill 的基线 agent 同案 **4/7**；易例两者均 7/7。差距集中在"连线与箭头方向是否正确"。

**自检中修掉的真缺陷**：同端点不同含义被误判 `confirmed`；反馈/抑制边被错误的"沿轴前进"检查误杀（已删该冗余检查）；素材 id 未映射到声明 id 致全部落 `spurious`/`missing`；朝向不一致时仍保留源坐标。

## 备注

- 本题提交包只收文本类文件，PNG 等二进制由平台测试期生成，不入包。
- 参数「领取GitHub附加分：否」→ 不放 `GITHUB_URL.txt`。

## 榜单

- 已出分次数（含 0 分）：1
- evaluation_error 次数：0
- 预检失败次数：0
- 缺包次数：0
- 被取代次数：0
- 待出分次数：0
- 最高终分：97（v1.0.0-初版，attempt 158185）
- 榜单分：97.0
- rank：9（共 31 行）
- 上一名差距：0（rank 8，bohr37f387，attempts 2，score 97.0）
- 下一名差距：5（rank 10，Quetzal，attempts 5，score 92.0）
- 查询时间：2026-12-14 14:41（北京时间）

接口：`GET https://play.bohrium.com/api/leaderboard?challenge_id=challenge-1233bebf`（单题榜，共 31 行）。账号 `a0516`（A0516）出现在该题单题榜内，rank 9，score 97.0，attempts 1，与本题最高终分 97 一致。榜单接口未返回 `github_reason: not_found`，仓库保持私有，未领 GitHub 附加分 5 分，也不据此重交。

