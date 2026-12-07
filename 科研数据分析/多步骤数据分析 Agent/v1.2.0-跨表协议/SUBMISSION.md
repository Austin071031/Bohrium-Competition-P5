# v1.2.0-跨表协议

| 项 | 内容 |
| --- | --- |
| 挑战 ID | `agent-6aefb2fd` |
| 题目链接 | https://play.bohrium.com/challenge/agent-6aefb2fd |
| 赛道 / 题目 | 科研数据分析 / 多步骤数据分析 Agent |
| 代码父本 | `v1.1.0-增益补齐`（attempt 140215，已出分 60.6667） |
| 不使用的退回版本 | `v1.0.0-探针`（attempt 139550，56）——它是父本的父本，不是本版代码来源 |
| Attempt ID | 149786 |
| GitHub 公开链接附加分 | 否 |
| 仓库可见性 | 私有（未改） |
| 技能目录名 / frontmatter `name` | `multi-step-data-analysis`（未改） |
| 运行命令 | `python3 "$SKILL/scripts/run.py"`（默认 `--input /input --work /app/work --output /app/output`） |
| 依赖 | Python 标准库；可选 matplotlib / scipy / numpy，缺失降级并记录 |
| 状态 | scored（终分已出：`scoringState.state=final`、`scoreIsFinal=true`、`resultsJson.harbor_status=scored`；`outcome=partial`） |
| 得分 | 58 / 100 |
| 查询命令 | `playground status --attempt-id 149786 --json` |

## 父本归属

代码父本是 `v1.1.0-增益补齐`（attempt 140215，60.6667），不是 `v1.0.0-探针`（56）。本版整份复制 `v1.1.0-增益补齐`，父本第二次涨分的四条行为全部留下并在本地逐项复验：

- 整数编码分组（`class`/`label`/`group`/`species` 词元提示或 1..k 连续小整数码）——Wine 形状 `group_field=class`，不回退成「只扫非数值列」；
- 预测任务的回归（`predict`/`regression`/`预测`/`回归` 触发，目标列按名称强信号 → 任务点名 → 末列）——Concrete 形状 `target=strength_mpa`，回归函数不删；
- 前提记录——每组 Shapiro-Wilk 与 Levene；>2 组两两 Welch + Holm；无 scipy 时 `normal=null` 且不用近似冒充 p 值；
- `result.json.conclusion` 结构化 verdict / primary_test / 效应量 / 区间，无数据时为 `null`。

父本的其他守成行为原样保留：缺失不填补、越界只打标不删、精确重复去重保留最早源行、单位只在字典声明因子时换算、退出码在 success 与 partial 都是 0、先写 `result.json` 再覆盖、契约未命中落 draft（新增统计量名命中优先）、分组柱样本 SD 且最多 4 张、单表 SQLite 选表结果不变。

## 本版改了哪十处

前五条来自从未被评分的 `第三次提交提示词.md`，后五条为本版新增（其中第 6 条同时删掉与代码矛盾的句子）。

| # | 改动 | 改变的输出槽 |
| --- | --- | --- |
| 1 | 比较任务的结论回到组间检验，不被「结果」/strength 换成回归；任务点名的比较列优先，否则取绝对值最大效应量 | `result.json.conclusion.primary_test` / `.variable` / `.group_field` |
| 2 | 多表 SQLite 按数值列最多选测量表，再按唯一主键左连接并入缺失列；标识列不进分组/比较/图轴 | `cleaned_table.csv` 表头、`conclusion.variable`、`quality_report.json.rules.join` |
| 3 | 每一组正态被拒（scipy 判定）时主检验改秩检验，参数检验留在 `parametric` | `statistics.json.group_comparison[].test` / `.parametric`、`conclusion.primary_test` |
| 4 | 分组码与标识列不作图轴；有分组用前两测量列，预测任务散点 y 用结果列、x 用 R² 最大预测变量 | `result.json.results.figures[].variable` / `.variables` |
| 5 | 去掉 `[:8]`/`[:12]` 列上限；`.data` 与 data 角色的 `.txt` 按表读；无表头快照认列名并识别分组列 | `statistics.json.group_comparison` 长度、`cleaned_table.csv` |
| 6 | `SKILL.md` 加 `## Final answer protocol`，删掉 "Normality is not tested" 与过时的多表口径 | `SKILL.md` 文本 |
| 7 | 交付 `plot_script.py`（只读清洗表重画同名 png）与 `reproduce.sh`，写进 `quality_evidence` | `/app/output` 文件与 `quality_evidence` |
| 8 | 契约里点名统计量的键（`primary_p_value` 等）填已算出的值，不再落 draft | `result.json.contract_results`、`draft_contract_fields` |
| 9 | `task.md` 里显式 `SELECT` 在只读连接执行并写 `query_results`；写/DDL 语句拒绝 | `result.json.results.query_results` |
| 10 | 由第 1、4 条共同实现：比较型与预测型不再共用一个过宽触发词，图轴与结论同源 | 同 1、4 |

## 增益可验证性与创新证据

使用增益·增益可验证性（5）与创新增益·创新证据（5）不写自评对照表、不在 `result.json` 写分数、不写「高于基础 Agent」。对照由平台在同一固定案例上对基础 Agent 与技能 Agent 完成。本版只把可核验的证据留在主产物里：`result.json.conclusion`、`statistics.json.group_comparison[].test` / `.parametric`、`figures` 的 `kind`/`variable`/`axis_basis`、`quality_report.json` 的 `rules.join` / `rules.identifier_columns`，以及能从清洗表重算的 n、均值、检验名与选图依据和一键重跑脚本。

## 本地核对（合成 EXAMPLE 夹具，父本 vs 本版）

夹具全部是合成示意数据，放在仓库外的开发目录 `checks/fixtures/`，不进提交包、不进期次仓库。`python3 checks/fixtures/check_all.py` 输出 22 项、0 不一致。管线本身在两个版本上对全部夹具的进程退出码都是 0；下表「检查退出码」指对该输出槽的断言：父本输出槽值错/缺故断言退出 1，本版补齐故退出 0。

| 夹具 | 输出槽断言 | 父本 | 本版 |
| --- | --- | --- | --- |
| 有表头 Wine（class + 13 测量，任务含比较/结果） | 结论是组间检验且变量在比较内；无 class 直方图；散点 `[alcohol, malic]` | 1（结论是回归、8 条比较、有 class 直方图、散点 `[class, alcohol]`） | 0（组间检验、13 条比较、散点 `[alcohol, malic]`） |
| Predict strength（无分组列） | 回归目标不变；散点 y 为 `strength_mpa` | 1（散点 `[cement, blast_furnace_slag]`） | 0（散点 `[age_day, strength_mpa]`） |
| 两表 SQLite（measurements + labels，各 45 行） | 表头含三个化学列与 class、45 行、比较变量非 `sample_id`；`rules.join` 记录左连接 | 1（表头只有 sample_id/class） | 0（表头含化学列与 class、45 行、`rules.join.applied=true`） |
| 单表 SQLite `wine(class, alcohol, malic)`，36 行 | `group_field=class`、比较 alcohol 与 malic、36 行 | 0 | 0 |
| 三组偏态 value（scipy 在场） | `test=Kruskal-Wallis H` 且 `parametric` 仍有 ANOVA F | 1（`one-way ANOVA F`） | 0（Kruskal + `parametric.anova.F`） |
| 两组近似正态 | `test` 为父本 Welch 字符串、`post_hoc=null` | 0 | 0 |
| 无 scipy 的偏态表 | `test` 仍为 ANOVA 字符串、`normal=null` | 0 | 0 |
| 字符串 species + 四列测量 | 四张柱、散点 `[sepal_length, sepal_width]` | 0 | 0 |
| 1 个 class + 10 个数值测量列 | `group_comparison` 长度 10 | 1（长度 8） | 0（长度 10） |
| 无表头 `.data` 快照 | 有清洗表、行数等于数据行数、分组列为 1/2/3 那列 | 1（无清洗表） | 0（45 行、`column_1` 为分组） |
| 任一能出图的夹具 | `plot_script.py`/`reproduce.sh` 存在、重画退出 0、png 数相同 | 1（两文件都不存在） | 0 |
| `SKILL.md` 文本 | 有 protocol 一节、无 "Normality is not tested" | 1 | 0 |
| 两组对照 + 统计键契约 | `primary_p_value`/`primary_effect_size` 填实测值且不入 draft | 1（两格 draft） | 0（p=2e-06、效应量对象、draft 为空） |
| SQLite + `task.md` 含 SELECT | `query_results` 有该语句结果，`row_count=3`、`columns=["class","AVG(alcohol)"]` | 1（无该条目） | 0 |

`examples/minimal` 守成：两版进程退出码都是 0；清洗表 32 行进、31 行出，六个计数相同（`missing_sentinel=3`、`type_error=1`、`unit_converted=2`、`out_of_range=1`、`pk_conflict=1`、`row_dropped_exact_duplicate=1`），`group_field=curing_regime`，5 条组间比较与 8 张图的 `kind` 与变量逐项相同；本版 `conclusion.variable=strength_28d_mpa`、`primary_test=one-way ANOVA F`（父本为回归）。`cleaned_table.csv` 与 `statistics.json` 除时间戳外逐字节相同；`change_log.json`/`quality_report.json` 除版本号与新增的 `rules.identifier_policy`/`rules.identifier_columns`/更新后的 `rules.test_selection` 文本外与父本相同。

## 包形状与自检

- 技能载荷 11 个文件、199,929 字节，最大文件 `scripts/run.py`（约 122 KB），低于 25 文件与 200 KB 的操作余量，也低于 Harbor 的 50 文件 / 单文件 500 KB / 合计 2 MB。
- `outputs/SKILL.md` 在 `outputs/` 根，`find . -name SKILL.md` 恰为 1；frontmatter `name` 未改。
- 全部 UTF-8 文本、无符号链接、无 `__pycache__`/`*.pyc`；`examples/` 只保留父本那份 minimal 并标明 EXAMPLE；新夹具只在仓库外 `checks/fixtures/`。
- 不生成 `GITHUB_URL.txt`；仓库保持私有；不领 GitHub 附加分。
- `native_trace/native_trace.jsonl` 恰好一份，等于本会话真实轨迹（`playground trace validate` 返回 `valid: true`），未编造；令牌已从轨迹中脱敏，仓库与包内不出现令牌。
- 脚本零模型请求；正式输入上先写 `result.json`，退出码 0（含 partial）。

## 提交记录

提交命令：`playground submit --challenge-id agent-6aefb2fd --bundle <清洗后的 zip> --raw-messages build-msda/native_trace.jsonl --model deepseek-v4.1-flash-1017 --harness dsh`（本会话只执行一次，未重跑、未打 `/score`）。

- Attempt ID：149786（`/Users/austin/Desktop/玻尔竞赛/07科研数据分析/build-msda/submit.log`）
- bundle：`build-msda/final.zip`，sha256 `b9a849a93f000bf5d3560a8bee42afd451c2773581a924a19b77ee2bd4e6e23e`，22 个条目 / 技能载荷 11 个文件 / 196,682 字节
- 轨迹：`build-msda/native_trace.jsonl`（本会话真实导出，`playground trace validate` = `valid: true`，298 可用事件），包内 `native_trace/native_trace.jsonl` 与之逐字节相同
- createdAt：2026-12-07T09:10:19+00:00；`harness=dsh`、`modelTag=deepseek-v4.1-flash-1017`、`rawMessagesAvailable=true`、`scoringQueue.queuePosition=1425`
- 本会话只执行这一次 submit，未重跑、未打 `/score`

<!-- platform-verbatim attempt=149786 -->
```json
{
  "attempt_id": 149786,
  "status": "scored",
  "outcome": "partial",
  "execStatus": "completed",
  "execLog": null,
  "resultsJson": {
    "harbor_errors": 0,
    "harbor_reward": 0.58,
    "harbor_score": 57.99999999999999,
    "harbor_status": "scored",
    "score_percent": 58,
    "scored_by": "playground-worker/harbor-lbg",
    "trace_score": null,
    "trace_score_engine": null
  },
  "scoringState": {
    "state": "final",
    "scoreIsFinal": true,
    "displayScore": 58,
    "scoreMax": 100,
    "zeroReason": null,
    "zeroEvidence": {}
  },
  "scoringDetails": {
    "gradable": true,
    "harbor_reward": 0.58,
    "playground_score": 58,
    "source": "harbor_worker",
    "summary": "Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution.",
    "total_score": 58,
    "trace_factor": 1
  }
}
```
<!-- /platform-verbatim -->

出分结果（2026-12-07 17:43 北京时间，平台 `updatedAt` 2026-12-07T09:43:34+00:00）：终分 58，`harbor_errors` 0、`outcome=partial`；`execLog` 与 `zeroReason` 均为 null。相对父版本 v1.1.0（60.6667）为 −2.6667，低于父版本，按提示词的止损口径，本版不作为下一次的父版本。
