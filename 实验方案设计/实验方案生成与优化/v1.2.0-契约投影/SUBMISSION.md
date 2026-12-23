# SUBMISSION — 契约投影实验方案套件

- 赛道：实验方案设计
- 题目：实验方案生成与优化
- 挑战 ID：`challenge-cf1995b5`
- 题目链接：https://play.bohrium.com/challenge/challenge-cf1995b5
- 账号：`a0516`（A0516）

| 项 | 值 |
| --- | --- |
| Attempt ID | 175607 |
| 挑战 ID | challenge-cf1995b5 |
| 状态 | scored（已出分，`scoringState.state: final`，`scoreIsFinal: true`，`harbor_status: scored`） |
| 得分 | 75.6667 / 100（已出分） |
| 评语 | Received and graded in full. Solid — refine for a more complete and rigorous solution. |
| 提交时间（北京时间） | 2026-12-22 09:31:07 |
| 出分时间（北京时间） | 2026-12-23 09:20:56 |
| 查询时间（北京时间） | 2026-12-23 14:47:53 |
| 查询命令 | `playground status --attempt-id 175607 --json` |

<!-- platform-verbatim attempt=175607 -->
```json
{
  "id": 175607,
  "challengeId": "challenge-cf1995b5",
  "authorId": "a0516",
  "author_name": "A0516",
  "status": "scored",
  "outcome": "partial",
  "score": 75.6667,
  "createdAt": "2026-12-22T01:31:07+00:00",
  "updatedAt": "2026-12-23T01:20:56+00:00",
  "execLog": null,
  "resultsJson": {
    "harbor_errors": 0,
    "harbor_reward": 0.75666667,
    "harbor_score": 75.666667,
    "harbor_status": "scored",
    "score_percent": 75.666667,
    "scored_by": "playground-worker/harbor-lbg",
    "trace_score": null,
    "trace_score_engine": null
  },
  "scoringState": {
    "actionNeeded": false,
    "displayScore": 75.6667,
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
    "harbor_reward": 0.75666667,
    "playground_score": 75.666667,
    "source": "harbor_worker",
    "summary": "Received and graded in full. Solid — refine for a more complete and rigorous solution.",
    "total_score": 75.666667,
    "viewer_url": "http://47.92.88.121:443/atif-viewer/tasks/challenge-cf1995b5/runs/attempt-175607"
  },
  "查询命令": "playground status --attempt-id 175607 --json"
}
```
<!-- /platform-verbatim attempt=175607 -->

## 好任务

实验方案的最终评分字段应与假设、变量、对照、步骤、资源和风险台账来自同一份规范设计。
父版允许 Agent 在 `plan.deliverable` 另写一份摘要，即使原 `output_contract` 字段只有空对象或
简略说明，只要类型正确仍可通过；完整内容却可能只出现在附加字段或 Markdown 中。本版消除
这条双写通道，使原契约主字段直接承载可执行方案。

## 好作品

保留父版的实际材料读取、精确原文锚点、三候选处置、有限参数域、安全算术、DAG 排期、
Decimal 预算和风险交付流程，仅新增规范方案到契约载荷的投影。

`plan.deliverable_bindings` 使用 JSON Pointer，将六个非空核心列表 `hypotheses`、`variables`、
`controls`、`steps`、`resources`、`risks` 各投影一次。每个目标必须位于原 `output_contract`
字段下。渲染器深拷贝规范记录到顶层评分字段和 `result.deliverable`，不再信任手写的第二份
摘要。独立验证器重新解析指针，要求两处与规范记录深度相等；缺绑定、空核心、重复目标、
越出契约或内容篡改均报错。叙述性摘要可以保留为附加键，但不能替代完整记录。

主结果仍保留原 `case_id`、全部原契约字段、`status`、`sources`、`uncertainty` 和
`change_records`。所有脚本仅依赖 Python 标准库，不增加模型请求或额外复试轮次。

## 好效果

父版 `v1.1.0-原文锚点` 的 attempt 174120 终分 74.6667；此前 `v1.0.0-双方向套件` 的
attempt 168664 为 74.0。两次总分差为 0.6667，不能把引文锚点描述为已达 3 分以上的单点增益。

失败夹具保留完整规范方案，但原 `experiment_plan` 只有摘要且没有六类投影：父版渲染和独立
验证均退出 0，新版均退出 1，并报告六类 `PROJECTION_MISSING`。守成夹具写入六条绑定后，
渲染和验证均退出 0；断言最终步骤、变量、对照、资源与风险和规范方案深度相等。另行篡改
最终结果的步骤字段，独立验证器退出 1 并报告 `PROJECTION_MISMATCH`。原文锚点审计和故意
损坏交付的既有回归保持原退出语义。

这些是明确标注的合成机制测试，不是正式案例得分或相对基础 Agent 的定量增益。投影保证
主字段保真和非空，不证明控制选择、样本量、科学结论或安全伦理判断正确。

## 单点归因表

| 评分点 | 分值 | 判断 |
|---|---:|---|
| 任务完成度 | 15 | 本版目标；以原契约字段的完整可执行内容为检查对象 |
| 结果正确性 | 15 | 碰过但没涨：原文锚点版本总分差 0.6667，且科学正确性仍未由机械投影证明 |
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

- 评分点：任务完成度，15 分；检查研究目标是否真正成为可执行方案，而非摘要或目标复述。
- 输入槽：实际 `/input/case.json`、`/input/task.md`、科研材料、三候选版本、有限参数域与资源合同。
- 输出槽：`/app/output/result.json` 的原 `output_contract` 字段及对应 `deliverable` 内嵌值。
- 检查前后退出码：摘要夹具父版渲染/验证 0/0，新版 1/1；正确投影 0/0；投影篡改验证 1。
- 真实轨迹：`bohrium/cf1995b5-v1.2.0/trace.jsonl`，10/10 事件通过 CLI 校验。
- 本次模型与 Harness：SciMaster / SciMaster；认证邮箱：austin0710@163.com。
- 包自检：24 个 UTF-8 文本文件、175,909 字节；JSON、Python 编译、路径和符号链接检查通过。
- 提交前版本 commit：`8ea72634ccfe4fe16a24cd0dff31555eea9f183e`，已推送且公开目录匿名访问为 HTTP 200。
- Playground attempt：175607；已终分 75.6667（`scored`，`scoreIsFinal: true`）。
- 清洗 bundle：76,073 字节，SHA-256 `31b03c1af37b3ed94ef203f164422055846edf76c1821ebdf1e1ac38a27a5e14`。
- 本地验证不访问隐藏案例，不生成正式答案，不声称科学真值或安全审批已经通过。
