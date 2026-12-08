# v1.4.0-提交件补全

本题（`agent-6aefb2fd`，赛道 科研数据分析，题目 多步骤数据分析 Agent）的第六次、也是最后一次提交。运行层固定在本题最高终分的父本上，只补四次提交都缺的必交件。

| 项 | 内容 |
| --- | --- |
| 挑战 ID | `agent-6aefb2fd` |
| 代码父本 | `v1.1.0-增益补齐`（attempt 140215，终分 60.6667，本题最高） |
| 不作父本 | `v1.0.0-探针`（139550，56）、`v1.2.0-跨表协议`（149786，58）、`v1.3.0-交付可见`（150176，56） |
| 新版本目录 | `科研数据分析/多步骤数据分析 Agent/v1.4.0-提交件补全` |
| Attempt ID | 150430 |
| 状态 | scored（终分已出：`scoringState.state=final`、`scoreIsFinal=true`、`resultsJson.harbor_status=scored`；`outcome=partial`） |
| 得分 | **64.3333 / 100**（`harbor_score` 64.333333、`harbor_errors` 0）；本题五次提交中的最高终分 |
| 查询命令 | `playground status --attempt-id 150430 --json` |
| GitHub 附加分 | 否（用户 2026-12-08 当面决定）；仓库私有、无 `GITHUB_URL.txt` |
| 额度 | limit=5、used=4，本次为第 5 次；交完后本题额度用尽 |

## 冻结口径（逐字节核对）

十个文件与 `v1.1.0-增益补齐` 逐字节一致，`sha256sum -c` 全部 OK：

```
aade018a…  scripts/run.py      ← 仅 P1 过门时改动（见下）；本份改动 30 增 5 删
ed632aa8…  scripts/statx.py
0fab0f3d…  SKILL.md
076bc580…  README.md
0a483494…  CHANGELOG.md
4b37b20f…  examples/minimal/case.json
89c45f44…  examples/minimal/task.md
bf5b5e06…  examples/minimal/expected_output.md
0d55b842…  examples/minimal/materials/curing_strength_raw.csv
f9ad1a8a…  examples/minimal/materials/dictionary.json
```

未回取 `v1.2.0` 的九条（多表主键 join、正态拒绝切秩检验、图轴规则、`.data` 读入、`task.md` SELECT 执行、`plot_script.py`/`reproduce.sh`、契约统计键填值等）与 `v1.3.0` 的七条中的可见性五条（推断字典、状态口径、`checkpoints` 表、`answer.md`、台账必非空）。

## 三块必交件

### B1 包内 `SUBMISSION.md`（题面「提交说明」点名）

四次提交的实物包都没有此文件。本份在**包根**（与 `arm_manifest.json` 同级）与 `outputs/` 各放一份同内容文件，用题面原词写三块：

- **好任务**：科研数据多步骤分析链（导入→清洗→统计→作图→报告）在 Agent 手上的失真点，为什么值得做。
- **好作品**：一条命令、输入、九类产物、五段职责、适用与不适用、依赖与降级行为。
- **好效果**：不写分数、不自称优于基线；写明使用增益由组织方在固定案例上以不加载/加载对照评定，本包不代做对照、不预制答案；给出 `examples/minimal`（标 EXAMPLE）的可复跑事实。

末尾附「交付要求 → 包内路径」映射表。

### B2 技能注册（`--skill`）

四次 attempt 的平台记录都是 `skills=[]`、`version=null`。本份提交命令带 `--skill`，包内出现：

- `skills/manifest.json`：`playground-skill-evidence/v1`，`skills` 一项，名 `multi-step-data-analysis`，11 个文件逐文件 `sha256`；
- `skills/multi-step-data-analysis/`：技能本体（`SKILL.md` 的 sha256 = `0fab0f3d…`，与冻结表一致）。

`submission.json` 记录 `skills = {"manifest": "skills/manifest.json", "count": 1, "names": ["multi-step-data-analysis"]}`。

### B3 条件项 P1：表面修复双条（已过门，并入）

只改 `scripts/run.py`，两条：

1. 已选出 `group_field` 且 `task.md` 含比较/差异/组间/compare 等词时，`conclusion` 用组间检验；任务在比较子句点名的列优先，否则取效应量绝对值最大者；回归只留在 `statistics.json.regression`。
2. 去掉组间比较目标的 `[:8]` 与预测变量的 `[:12]` 截断。

**硬门证据（三道全过）**：

| 门 | 夹具 | 父本 | 本份 | 退出码 |
| --- | --- | --- | --- | --- |
| 1 | Wine 形状（整数 `class` 1/2/3 + 13 测量列，任务含「比较」「结果」） | `conclusion=simple linear regression`、比较 8 条 | `conclusion=one-way ANOVA F`、`group_field=class`、比较 13 条 | 0 |
| 1 | Iris 形状（`species` 字符串 + 4 测量列） | 组间结论、4 条 | 组间结论、4 条（未变） | 0 |
| 1 | Concrete 预测形状（任务写 predict strength） | `simple linear regression`、`target=strength_mpa` | 同左（守成，未被改成比较） | 0 |
| 2 | `examples/minimal` | — | `cleaned_table.csv`、`figures/*.png` 逐字节一致；`statistics.json`/`change_log.json`/`quality_report.json`/`verification.json` 去时间戳后完全一致；仅 `result.json.conclusion`（及其 `results.conclusion` 镜像）与 `report.md` 四行结论变化 | 0 |
| 3 | `scripts/run.py` 对父本 diff | — | 30 增 5 删（≤60）、不新增文件、不新增函数入口、`py_compile` 通过 | — |

P1 未动 `statx.py`、`SKILL.md`、`README.md`、`CHANGELOG.md`、`examples/`，也未新增任何 `notes`/`rules` 字段，因此 `quality_report.json` 在 minimal 上与父本一致。

## 包自检结果

- 包内 36 个文件；`outputs/` 11 个文件，其中 9 个非 `run.py` 的继承文件 sha256 与冻结表一致。
- 根：`Dockerfile`、`README.md`、`SUBMISSION.md`、`arm_manifest.json`、`characterization.json`、`submission.json`、`requirements.txt`、`execution/run.log`、`native_trace/native_trace.jsonl`、`raw_messages.jsonl`、`src/reproduce.py`、`traces/raw_messages.jsonl`、`traces/trace.jsonl`。
- 无 `results/`、无 `logs/`、无 `__pycache__`/`*.pyc`、无符号链接、无 `GITHUB_URL.txt`。
- 全部 JSON 可解析；`run.py`/`statx.py`/`reproduce.py` `py_compile` 通过；全部文本 UTF-8。
- `native_trace/native_trace.jsonl` 恰好一份，等于本会话真实轨迹（`playground trace validate` = `valid: true`，397 可用事件）。
- `src/reproduce.py` 在包内对 `outputs/examples/minimal` 实跑：退出码 0、`status=success`、`all_passed=true`、32 进 31 出、8 张图。
- 无 `PLACEHOLDER`、无 `independent_characterization_pending`；令牌未出现在任何文件。

## 提交

`playground submit --challenge-id agent-6aefb2fd --bundle build-msda2/final.zip --raw-messages build-msda2/native_trace.jsonl`（本会话只执行一次；未重跑、未打 `/score`）。

- Attempt ID：**150430**
- bundle：`build-msda2/final.zip`，sha256 `93e4ba8af982e0d92a89cac920eaa6e70eb30ec175fc726f1668e123462835d4`，1,146,485 字节 / 36 条目 / `outputs/` 11 文件
- 轨迹：`build-msda2/native_trace.jsonl`（本会话真实导出，`playground trace validate` = `valid: true`，397 可用事件），包内 `native_trace/native_trace.jsonl` 与之逐字节相同
- 平台原文状态（`playground status --attempt-id 150430 --json`，2026-12-08 13:52 北京时间**提交时快照**；终分与最终状态见文末「出分回填」）：
  - `status`: `submitted`；`outcome`: `null`；`score`: `0`（排队占位）
  - `scoringState`: `{"state": "queued", "workerStatus": "queued", "scoreIsFinal": false, "displayScore": null, "provisionalScore": null, "actionNeeded": false, "scoreMax": 100, "zeroReason": null, "zeroEvidence": {}}`
  - `scoringQueue`: `{"stage": "queued", "queuePosition": 685, "submittedAt": "2026-12-08T05:52:50+00:00", "waitingSeconds": 8, "workerReceivedAt": null}`
  - `resultsJson`: `null`；`harness`: `dsh`；`modelTag`: `deepseek-v4.1-flash-1017`；`rawMessagesAvailable`: `true`；`traceCount`: 0
  - `skills`: `[]` —— **提交后 attempt 记录层面的 `skills` 字段仍为空**。包内 `skills/manifest.json`（`playground-skill-evidence/v1`，1 个技能、11 文件逐文件 sha256）与 `submission.json` 的 `skills = {"manifest": "skills/manifest.json", "count": 1, "names": ["multi-step-data-analysis"]}` 均完整；按第六次提示词「若仍为空，如实记录，不重交」执行，未重交。
  - `version`: `null`；`changelog`: `null`（与历史四次一致）
- 本会话只执行一次 submit，未重跑、未打 `/score`；本题接收额度 limit=5、used=5，已用尽

<!-- platform-verbatim attempt=150430 -->
```json
{
  "attempt_id": 150430,
  "challenge_id": "agent-6aefb2fd",
  "status": "scored",
  "score": 64.3333,
  "outcome": "partial",
  "createdAt": "2026-12-08T05:52:50+00:00",
  "updatedAt": "2026-12-08T06:25:00+00:00",
  "harness": "dsh",
  "modelTag": "deepseek-v4.1-flash-1017",
  "execStatus": "completed",
  "detail": "Submitted by @paper2arm/playground-cli 0.1.61.",
  "skills": [],
  "version": null,
  "changelog": null,
  "scoringState": {
    "state": "final",
    "scoreIsFinal": true,
    "displayScore": 64.3333,
    "provisionalScore": null,
    "overrideInEffect": false,
    "actionNeeded": false,
    "scoreMax": 100,
    "zeroReason": null,
    "zeroEvidence": {}
  },
  "resultsJson": {
    "harbor_status": "scored",
    "harbor_reward": 0.64333333,
    "harbor_score": 64.33333300000001,
    "harbor_errors": 0,
    "score_percent": 64.333333,
    "scored_by": "playground-worker/harbor-lbg",
    "trace_score": null,
    "trace_score_engine": null
  },
  "scoringDetails": {
    "gradable": true,
    "harbor_reward": 0.64333333,
    "playground_score": 64.333333,
    "source": "harbor_worker",
    "total_score": 64.333333,
    "trace_factor": 1,
    "summary": "Received and graded in full. Solid — refine for a more complete and rigorous solution."
  },
  "execLog": null
}
```
<!-- /platform-verbatim -->

出分回填（2026-12-08 16:27 北京时间查询；平台 `updatedAt` = 2026-12-08T06:25:00+00:00，即 2026-12-08 14:25 北京时间；`createdAt` = 2026-12-08T05:52:50+00:00，即 13:52 北京时间）：

- 终分 **64.3333**（`harbor_score` 64.333333、`harbor_errors` 0、`outcome=partial`、`execLog` 与 `zeroReason` 均为 null），判据 `status=scored` + `resultsJson.harbor_status=scored` + `scoreIsFinal=true` + `state=final` 全部满足。
- 相对父本 `v1.1.0-增益补齐`（140215，60.6667）为 **+3.6666**，是本题唯一越过止损门槛（涨幅 ≥3）的一次，取代 60.6667 成为本题最高终分；相对被冻结掉的 v1.2.0（58）为 +6.3333、v1.3.0（56）为 +8.3333。
- 评语档位从 `v1.2.0`/`v1.3.0` 的「Partial credit — push your agent for a more complete, genuinely-derived solution.」升为「Solid — refine for a more complete and rigorous solution.」，与 60.6667 那次同档。评语原文见上方标记对。
- 提交后记录层 `skills` 仍为 `[]`（与六次一致）：包内 `skills/manifest.json` 与 `submission.json` 的 `skills` 记录完整，但 attempt 字段未反映，属平台侧记录口径，未重交。
- 本题额度 limit=5 已用尽（used=5），此为第 5 次提交。
