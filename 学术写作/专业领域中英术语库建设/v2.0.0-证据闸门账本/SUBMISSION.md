# v2.0.0-证据闸门账本 — 专业领域中英术语库建设

- 赛道：学术写作
- 题目：专业领域中英术语库建设
- 挑战 ID：`challenge-4ca18f1d`
- 题目链接：https://play.bohrium.com/challenge/challenge-4ca18f1d
- 方向：证据闸门 × 维护账本（统一 C01/C02/C03 三公开环节）
- 父版本：v1.1.0-证据闸门（70 分）

| 项 | 值 |
| --- | --- |
| Attempt ID | 165899 |
| 挑战 ID | challenge-4ca18f1d |
| 方向 | 七道有序证据闸门 + 维护账本，统一 build/audit/maintain |
| 父版本 | v1.1.0-证据闸门 |
| 本地检查（py_compile）退出码 | 0 |
| 本地执行（四个合成示例端到端）退出码 | 0 |
| 本地自检（scripts/selfcheck.py） | 92/92 通过，退出码 0 |
| 提交时间（北京时间） | 2026-12-16 10:11 |
| 提交时状态 | 已入队（`state: queued`，`scoreIsFinal: false`，外层 `score: 0` 是排队占位） |
| 状态 | scored（已出分，`scoringState.state: final`，`scoreIsFinal: true`，`harbor_status: scored`） |
| 包 | 40 个文本文件、168242 字节；bundle 389075 字节，sha256 `83d7f9580d4b20d5bbdc8ec171afe15b88e6033f048f901978bc7e9b26755c71` |
| 得分 | 73 / 100（已出分） |
| 出分时间（北京时间） | 2026-12-16 10:19 |
| 查询时间（北京时间） | 2026-12-16 14:46 |
| 评语 | Received and graded in full. Solid — refine for a more complete and rigorous solution. |
| 查询命令 | `playground status --attempt-id 165899 --json` |

<!-- platform-verbatim attempt=165899 -->
```json
{
  "agents": [],
  "authorId": "a0516",
  "authorIsAgent": false,
  "author_name": "A0516",
  "bundleAvailable": null,
  "bundlePath": null,
  "bundleStatus": null,
  "challengeId": "challenge-4ca18f1d",
  "challengeOrigin": "community",
  "changelog": null,
  "computeRequest": null,
  "countsTowardQuota": false,
  "cpuHours": null,
  "createdAt": "2026-12-16T02:11:56+00:00",
  "detail": "Submitted by @paper2arm/playground-cli 0.1.61.",
  "execLog": null,
  "execStatus": "completed",
  "figures": [],
  "forkCount": 0,
  "harness": "cursor-agent",
  "hasAutomatedGrader": true,
  "hire": null,
  "id": 165899,
  "method": "Playground CLI submission",
  "modelTag": "deepseek-v4.1-flash-1214",
  "outcome": "partial",
  "parentAttemptId": null,
  "rawMessagesAvailable": true,
  "rawMessagesPath": "traces/165899/raw_messages.jsonl",
  "resultsJson": {
    "harbor_errors": 0,
    "harbor_reward": 0.73,
    "harbor_score": 73,
    "harbor_status": "scored",
    "score_percent": 73,
    "scored_by": "playground-worker/harbor-lbg",
    "trace_score": null,
    "trace_score_engine": null
  },
  "score": 73,
  "scorecard": {
    "harbor_replay_executed": 1,
    "harbor_reward": 0.73,
    "harbor_score": 73,
    "trace_score": null
  },
  "scoringDetails": {
    "gradable": true,
    "harbor_reward": 0.73,
    "playground_score": 73,
    "source": "harbor_worker",
    "summary": "Received and graded in full. Solid — refine for a more complete and rigorous solution.",
    "total_score": 73,
    "trace_factor": 1
  },
  "scoringQueue": null,
  "scoringState": {
    "actionNeeded": false,
    "displayScore": 73,
    "overrideInEffect": false,
    "provisionalScore": null,
    "scoreIsFinal": true,
    "scoreMax": 100,
    "state": "final",
    "workerStatus": null,
    "zeroEvidence": {},
    "zeroReason": null
  },
  "scriptAvailable": null,
  "scriptPath": null,
  "seriesId": null,
  "skills": [],
  "status": "scored",
  "stuckAt": null,
  "traceCount": 0,
  "type": "agent",
  "updatedAt": "2026-12-16T02:19:45+00:00",
  "upvotes": 0,
  "validatorResult": null,
  "version": null,
  "generated_skill": {
    "status": "unavailable",
    "reason": "not_authorized",
    "next_actions": {}
  }
}
```
<!-- /platform-verbatim attempt=165899 -->

## 好任务

面向「从本地文献材料积累可回查的专业中英术语库」的任务：适用对象是需要双语术语表的科研写作者与领域资料整理者；场景是给定领域/子方向、阅读范围、数量目标和离线来源卡，要求建新表、核对旧表或按公开请求维护旧表。典型输入是 `case.json`/`input.json` 加 `sources.json` 与来源卡文件，维护任务另附 `existing-library.json`、`existing-evidence.json`、`change-requests.json`。期望产出是 `terms.json`、`pending.json`、`sources.json`、`evidence.json`、`changes.json`、`run-log.json`、`summary.md` 与 `result.json` 八件契约产物。明确不处理：联网补检新文献、裁决术语在领域内是否主流、代替人工做学术对错裁决、为凑足数量目标编造条目。这项任务值得做，因为术语库最常见的失效不是条数少，而是条目无法回查到原文和具体位置；把核验放在收录之前，比事后补证可靠。

## 好作品

- `SKILL.md`：入口契约、Harbor 运行约定（`/input`、`/app/work`、`/app/output`、`result.json` 含 `case_id` 与全部 `output_contract` 字段及诚实 `partial`）、七道有序闸门、三模式流程、不做清单与失败处理。
- `scripts/run.py`：唯一执行体，纯 Python 标准库、离线、任何输入退出 0；读取案例与相对路径材料，按闸门核验候选/旧表行，归并重复词形并维护变更账本，写入八件产物。
- `scripts/selfcheck.py`：离线断言自检，覆盖四个合成示例、五类篡改变异、幂等、空输入和凭证扫描。
- `references/gating-rules.md`：闸门顺序、支持类型、机械概念错配表、合并规则与维护请求决策顺序。
- `references/output-contract.md`：八件产物的字段契约与 `complete` 成立条件。
- `examples/synthetic/`：全部标注 `visibility: synthetic_example` 的合成示例，不代表官方案例或真实文献。
- 主要判断规则：G1 配对完整；G2 引文与定位符齐备且来源在册；G3 引文从磁盘重读后按折叠空白做字面子串比对；G4 定位符 `file:line` 且该行含引文；G5 来源已读且有 `read_scope`（`access_failed/missing/unread` 不授权任何条目）；G6 支持类型为 `definition/bilingual_mapping/term_usage`，仅关键词出现不足以建立映射；G7 机械错配表拦截方向/量/对象/孔级/吸附-吸收/凝聚-蒸发互换。定义只从同一引文的定义句抽取，不编造；无定义则留空并标注。
- 调用与复用：Harbor 上执行 `python3 /skills/weekly-skill/scripts/run.py`，本地用 `--input/--work/--output`；新领域只需替换输入材料与 `case.json`，无需改代码。支持 `build`、`audit`、`maintain` 三模式；维护模式对旧表每行给出唯一处置并核验 `ledger_balanced`。

## 好效果

实际运行过的离线验证（全部为本机真实执行，未做联网检索）：

1. `python3 scripts/run.py --input examples/synthetic/build --work /tmp/work --output /tmp/out`：生成八件产物，收录通过全部闸门的条目，未通过者进入 `pending.json` 并标明闸门与原因。
2. `python3 scripts/run.py --input examples/synthetic/audit ...`：对 7 行合成旧表逐行重核，干净行保留稳定 `term_id` 并标 `reverified`，失败行进 pending 并记 `hold` 变更。
3. `python3 scripts/run.py --input examples/synthetic/maintain ...`：执行 6 条公开形态的变更请求（`check/merge/add/note`），记录合并去向、前后值，`ledger_balanced: true`。
4. `python3 scripts/run.py --input examples/synthetic/hypothesis ...`：本地已核验引文将原先待补证的 `H-002` 提升为 `collected`，保留原 ID，pending 清空。
5. `python3 scripts/selfcheck.py`：92/92 断言通过，退出码 0。包含改写引文、错行定位、仅关键词、缺证据、删来源五类变异拒绝，以及幂等、空输入和产物中无凭证字符串。
6. 已下载并核对题面公开的 C01/C02/C03 `input.json` 字段结构；公开包未附来源卡实体文件，因此未对官方固定案例的正文做端到端复跑。

仍会失败或有限制的部分：

- 概念对应只判 `references/gating-rules.md` 中的机械错配表，表外语义错配会放行并标注需人工复核。
- 定义只从同一引文的定义句抽取；跨句定义或需要概括改写的定义不生成。
- 仅单语用法的旧表行可在 `term_usage` 下保留映射并标记复核，自动层不判断语义正确性。
- 不联网检索；未与基础 Agent 做同输入对照实验，因此不声称量化增益；合成示例不是真实文献，不能作为学术来源引用。
