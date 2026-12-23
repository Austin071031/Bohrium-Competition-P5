# SUBMISSION — 原文锚点实验方案套件

- 赛道：实验方案设计
- 题目：实验方案生成与优化
- 挑战 ID：`challenge-cf1995b5`
- 题目链接：https://play.bohrium.com/challenge/challenge-cf1995b5
- 账号：`a0516`（A0516）

| 项 | 值 |
| --- | --- |
| Attempt ID | 174120 |
| 挑战 ID | challenge-cf1995b5 |
| 状态 | scored（已出分，`scoringState.state: final`，`scoreIsFinal: true`，`harbor_status: scored`） |
| 得分 | 74.6667 / 100（已出分） |
| 评语 | Received and graded in full. Solid — refine for a more complete and rigorous solution. |
| 提交时间（北京时间） | 2026-12-21 15:31:12 |
| 出分时间（北京时间） | 2026-12-23 09:20:53 |
| 查询时间（北京时间） | 2026-12-23 09:40:23 |
| 查询命令 | `playground status --attempt-id 174120 --json` |

<!-- platform-verbatim attempt=174120 -->
```json
{
  "id": 174120,
  "challengeId": "challenge-cf1995b5",
  "authorId": "a0516",
  "author_name": "A0516",
  "status": "scored",
  "outcome": "partial",
  "score": 74.6667,
  "createdAt": "2026-12-21T07:31:12+00:00",
  "updatedAt": "2026-12-21T07:56:16+00:00",
  "execLog": null,
  "resultsJson": {
    "harbor_errors": 0,
    "harbor_reward": 0.74666667,
    "harbor_score": 74.666667,
    "harbor_status": "scored",
    "score_percent": 74.666667,
    "scored_by": "playground-worker/harbor-lbg",
    "trace_score": null,
    "trace_score_engine": null
  },
  "scoringState": {
    "actionNeeded": false,
    "displayScore": 74.6667,
    "overrideInEffect": false,
    "provisionalScore": null,
    "scoreIsFinal": true,
    "scoreMax": 100,
    "state": "final",
    "workerStatus": null,
    "zeroEvidence": {},
    "zeroReason": null
  },
  "scoringDetails": {
    "gradable": true,
    "harbor_reward": 0.74666667,
    "playground_score": 74.666667,
    "source": "harbor_worker",
    "summary": "Received and graded in full. Solid — refine for a more complete and rigorous solution.",
    "total_score": 74.666667,
    "trace_factor": 1
  },
  "查询命令": "playground status --attempt-id 174120 --json"
}
```
<!-- /platform-verbatim attempt=174120 -->

## 好任务

实验方案中的参数、设备能力和候选版本取舍必须能回到实际材料。父版证据审计只核验来源 ID、
已读标记和定位字段是否存在，无法识别定位字段与原文不相符的引文。本版保持原有证据审计与
确定性交付流程，仅增加 `source_fact` 的原文锚点复核，使错误转录在提升为最终方案前被拦截。

## 好作品

Agent 仍读取实际 `/input/case.json`、`/input/task.md` 和全部材料，先保存契约完整的 `partial`，
再建立证据账本、处置候选版本并生成方案。每个支持 `source_fact` 的来源记录增加 `anchor` 与
`verbatim`：UTF-8 文本使用 1 基行号 `L<n>` 或 `L<n>-L<m>`，JSON 使用 RFC 6901 JSON Pointer。
审计器只在声明的 `/input` 与 `/app/work` 根内解析文件，并检查精确片段是否存在于指定锚点。
PDF 保留原页码/表位；不能直接锚定时，将真实提取文本保存到工作区并记录提取方法。

主结果仍含原 `case_id`、全部原始 `output_contract` 字段、`status`、`sources`、`uncertainty`
和 `change_records`。同一来源 ID 与定位进入契约规定的证据/来源字段。原交付模块继续生成
Markdown、DAG 排期、Decimal 预算、参数/风险台账、验证报告和 SHA-256 清单。全部脚本仅依赖
Python 标准库；PDF 读取使用运行环境已有工具。

## 好效果

父版 `v1.0.0-双方向套件` 对应 attempt 168664，平台终分 74.0。本版仅增加原文锚点检查，
未将平台总分解释为任何单项得分。

失败夹具采用与正式输入一致的 `case.json`、`task.md` 和结果/账本 JSON，将原文 40 CNY 错写为
400 CNY：父版退出 0，新版退出 2，并产生 `source_anchor` 错误。守成夹具使用正确的
`task.md` L3-L11 片段，新版退出 0，21 项通过、0 错误；JSON Pointer 精确取值另行通过。
原负例仍退出 2，交付渲染和独立验证仍为 0 错误，输入盘点与父版预期逐字节一致。

这些结果是明确标注的合成机制测试，不是正式案例成绩，也不证明相对基础 Agent 的定量增益。
精确片段匹配不能替代全文语义判断、PDF 版面核验、科学充分性判断或安全伦理审批。

## 单点归因表

平台仅返回总分，且本题此前只有一个终分版本，不能形成相对父版的单点涨分归因。

| 评分点 | 分值 | 判断 |
|---|---:|---|
| 任务完成度 | 15 | 还没碰过：无单点终分对照 |
| 结果正确性 | 15 | 本版目标；此前无单点终分对照 |
| 结果完整性 | 5 | 还没碰过：无单点终分对照 |
| 结果可核验性 | 5 | 还没碰过：无单点终分对照 |
| 质量增益 | 15 | 还没碰过：由平台同输入对照评价 |
| 效率增益 | 5 | 还没碰过：由平台同输入对照评价 |
| 增益可验证性 | 5 | 还没碰过：由平台同输入对照评价 |
| 新增能力 | 5 | 还没碰过：无单点终分对照 |
| 方法改进 | 5 | 还没碰过：无单点终分对照 |
| 创新证据 | 5 | 还没碰过：无单点终分对照 |
| 调用与易用性 | 3 | 还没碰过：无单点终分对照 |
| 运行稳定性 | 4 | 还没碰过：无单点终分对照 |
| 异常处理 | 3 | 还没碰过：无单点终分对照 |
| 文档完整性 | 3 | 还没碰过：无单点终分对照 |
| 资源可复用性 | 4 | 还没碰过：无单点终分对照 |
| 分享推广价值 | 3 | 还没碰过：无单点终分对照 |

## 出分卡

- 评分点：结果正确性，15 分；具体检查引用与规格是否真实。
- 输入槽：实际 `/input/case.json`、`/input/task.md` 及案例材料；失败与守成夹具使用同构 JSON/Markdown。
- 输出槽：`/app/output/result.json` 的原始契约字段及 `sources`，本版改变其证据定位和精确片段要求。
- 检查前后退出码：错误引文夹具父版 0、新版 2；正确文本与 JSON 锚点夹具新版均为 0。
- 真实轨迹：`bohrium/cf1995b5-v1.1.0/trace.jsonl`，记录本次实际分析、修改和测试。
- 本次模型与 Harness：SciMaster / SciMaster；认证邮箱：austin0710@163.com。
- 包自检：24 个 UTF-8 文本文件；JSON、Python 编译、轨迹、压缩包完整性通过；无符号链接。
  清洗包移除重复 `results/` 与 `logs/`，native/raw 轨迹一致；`src/reproduce.py` 实际回归退出 0。
- 提交前版本 commit：`efc0e07d6da4695bdc488bdc7fb73c2206df2cde`，已推送且公开目录匿名访问为 HTTP 200。
- Playground attempt：174120；已终分 74.6667（`scored`，`scoreIsFinal: true`）。
- 清洗 bundle：72,435 字节，SHA-256 `d599319a407db611cc8603e5461a26fbfd78ee367a0793ad537afa29f789b359`。
- 本地合成测试不代表隐藏案例表现；正式结果由平台三案例、三次重复运行产生。
