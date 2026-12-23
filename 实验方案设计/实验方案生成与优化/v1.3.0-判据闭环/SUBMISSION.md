# SUBMISSION — 判据闭环实验方案套件

- 赛道：实验方案设计
- 题目：实验方案生成与优化
- 挑战 ID：`challenge-cf1995b5`
- 题目链接：https://play.bohrium.com/challenge/challenge-cf1995b5
- 父版本：`v1.2.0-契约投影`，attempt 175607，终分 75.6667

| 项 | 值 |
| --- | --- |
| Attempt ID | 177967 |
| 挑战 ID | challenge-cf1995b5 |
| 状态 | scored（已出分，`scoringState.state: final`，`scoreIsFinal: true`，`harbor_status: scored`） |
| 得分 | 70.0 / 100（已出分） |
| 评语 | Received and graded in full. Solid — refine for a more complete and rigorous solution. |
| 提交时间（北京时间） | 2026-12-23 11:43:38 |
| 出分时间（北京时间） | 2026-12-23 14:47:42 |
| 查询时间（北京时间） | 2026-12-23 14:47:53 |
| 查询命令 | `playground status --attempt-id 177967 --json` |
| 清洗 bundle | 82,361 字节；SHA-256 `d12c157c186874465f8a9d64a4a4ffc9084445b608fa38b985a3bd261c10fa12` |

<!-- platform-verbatim attempt=177967 -->
```json
{
  "id": 177967,
  "challengeId": "challenge-cf1995b5",
  "authorId": "a0516",
  "author_name": "A0516",
  "status": "scored",
  "outcome": "partial",
  "score": 70,
  "createdAt": "2026-12-23T03:43:38+00:00",
  "updatedAt": "2026-12-23T06:47:42+00:00",
  "execLog": null,
  "resultsJson": {
    "harbor_errors": 0,
    "harbor_reward": 0.7,
    "harbor_score": 70,
    "harbor_status": "scored",
    "score_percent": 70,
    "scored_by": "playground-worker/harbor-lbg",
    "trace_score": null,
    "trace_score_engine": null
  },
  "scoringState": {
    "actionNeeded": false,
    "displayScore": 70,
    "overrideInEffect": false,
    "provisionalScore": null,
    "scoreIsFinal": true,
    "scoreMax": 100,
    "state": "final",
    "workerStatus": "scored",
    "zeroEvidence": {},
    "zeroReason": null
  },
  "scoringDetails": {
    "gradable": true,
    "harbor_reward": 0.7,
    "playground_score": 70,
    "source": "harbor_worker",
    "summary": "Received and graded in full. Solid — refine for a more complete and rigorous solution.",
    "total_score": 70,
    "viewer_url": "http://47.92.88.121:443/atif-viewer/tasks/challenge-cf1995b5/runs/attempt-177967"
  },
  "查询命令": "playground status --attempt-id 177967 --json"
}
```
<!-- /platform-verbatim attempt=177967 -->

## 好任务

实验方案不仅需要列出假设、变量和对照，还需要在获得数据前规定如何判读。父版的规范假设只有
`id` 与 `statement`，比较、测量、对照和判读标准可以散落在叙述中；即使主字段完整、投影一致，
仍可能把技术失败误作科学无效，或在没有等效界值时把未检出差异写成等效。本版针对这一可证伪
缺口建立假设—测量—对照—判据闭环。

## 好作品

保留父版实际材料读取、精确原文锚点、三候选处置、有限参数域、安全算术、DAG 排期、Decimal
预算、六类核心契约投影和确定性交付，仅强化假设及其判读规则。

每条假设必须通过 `independent_variable_id`、`dependent_variable_id` 和非空 `control_ids`
链接到已声明记录；变量角色必须匹配，自变量必须有水平和单位，因变量必须有测量定义和单位。
`comparison`、`effect_rule`、`null_rule`、`inconclusive_rule`、`exclusion_rule` 与 `scope`
分别作为非空字段进入规范假设，并由既有 JSON Pointer 投影直接写入原 `output_contract` 主字段。
效应规则说明统计量、方向和阈值依据；科学无效与技术不可判定分开；没有等效界值时不得声称等效。

渲染器执行链接与判据检查，独立验证器重新读取计划及结果并复核相同语义链接、契约投影、清单
哈希和干净目录逐字节复跑。机检不判断阈值或对照是否在科学上充分，也不把结构通过写成科学真值。

## 候选检查四要素

- 输入槽：组织方原始 `/input/case.json`、`/input/task.md`、实际科研材料、三个候选版本、有限参数域和资源合同；测试使用同结构的合成 JSON 输入。
- 输出槽：`/app/output/result.json` 原契约中的 `experiment_plan.hypotheses`，同时保留 `deliverable` 内嵌投影及顶层规范 `hypotheses`。
- 失败夹具：父版合成计划只有 H1 的 `id` 和 `statement`，没有变量/对照链接和六类判据；父版渲染/验证退出 0/0，新版退出 1/1。夹具仅在仓库外测试目录，不进提交包。
- 守成夹具：补齐 H1 的 V-PASSES、V-MASS、C-BASE 链接和六类判据后，渲染/验证均退出 0；既有排期、预算、投影和证据测试保持通过。

## 好效果

父版旧示例渲染/验证退出 **0/0**；同一旧示例在本版退出 **1/1**，渲染报告 9 个错误，
独立验证报告 11 个错误，覆盖六项判据和三类链接缺失。补齐后的示例渲染/验证退出 **0/0**，
`hypothesis_decision_traceability` 通过，六类投影、清单哈希和八份产物的干净目录逐字节复跑通过。

既有故意损坏交付仍退出 1；上游证据合成正例的盘点退出 0、审计 21 项通过且退出 0，损坏账本
仍报告 5 个错误并退出 2。以上均为明确标注的合成机制验证，不是正式案例成绩或相对基础 Agent
的定量增益；正式科学质量与增益由平台固定三案例、重复运行和白板对照评价。

## 单点归因表

| 评分点 | 分值 | 判断（推断） |
|---|---:|---|
| 任务完成度 | 15 | 碰过但没涨：契约投影相对父版增加 1.0；本版不改该检查 |
| 结果正确性 | 15 | 本版目标；原文锚点此前仅增加 0.6667，本轮失败夹具针对假设、测量、对照和判据链接，而非引文 |
| 结果完整性 | 5 | 还没碰过：无独立单点终分对照 |
| 结果可核验性 | 5 | 碰过但没涨：原文锚点版本总分差 0.6667 |
| 质量增益 | 15 | 还没碰过：由平台同输入基础 Agent 对照评价 |
| 效率增益 | 5 | 还没碰过：不制作技能自评对照表 |
| 增益可验证性 | 5 | 还没碰过：由平台固定对照评价 |
| 新增能力 | 5 | 还没碰过：无独立单点终分对照 |
| 方法改进 | 5 | 还没碰过：无独立单点终分对照 |
| 创新证据 | 5 | 还没碰过：无独立单点终分对照 |
| 调用与易用性 | 3 | 还没碰过：无独立单点终分对照 |
| 运行稳定性 | 4 | 还没碰过：无独立单点终分对照 |
| 异常处理 | 3 | 还没碰过：无独立单点终分对照 |
| 文档完整性 | 3 | 还没碰过：无独立单点终分对照 |
| 资源可复用性 | 4 | 还没碰过：无独立单点终分对照 |
| 分享推广价值 | 3 | 还没碰过：无独立单点终分对照 |

## 出分卡

- 评分点：结果正确性，15 分；检查假设可检验、变量与测量匹配、对照排除混杂及判读边界是否形成可执行闭环。
- 输入槽：实际 `/input/case.json`、`/input/task.md`、科研材料、三候选版本、有限参数域与资源合同。
- 输出槽：原 `output_contract` 的实验方案假设字段及其 `deliverable` 内嵌值，不再允许只有一句假设陈述。
- 检查前后退出码：旧假设夹具父版渲染/验证 0/0，新版 1/1；补齐判据后新版 0/0；既有损坏交付渲染 1；证据正例/负例审计 0/2。
- 真实轨迹：`bohrium/cf1995b5-v1.3.0/trace.jsonl`，12/12 事件通过 CLI 校验。
- 本次模型与 Harness：SciMaster / SciMaster；认证邮箱：austin0710@163.com。
- 包自检：23 个 UTF-8 文本文件、195,822 字节；JSON、Python 编译、路径和符号链接检查通过；Playground dry-run 成功。
- 提交前版本 commit：`fc43d7389cf92a2e803d416febf4fde6a117d2ca`，已推送到期次仓库默认分支。
- Playground attempt：177967；2026-12-23 14:47:42 出分 70.0（已出分）；低于父版 75.6667，当前最高终分仍为 v1.2.0-契约投影；未重复提交或轮询。
- 本地验证不访问隐藏案例，不生成正式答案，不声称科学真值、阈值适当性或安全审批已经通过。
