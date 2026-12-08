# v1.3.0-交付可见

| 项 | 内容 |
| --- | --- |
| 挑战 ID | `agent-6aefb2fd` |
| 题目链接 | https://play.bohrium.com/challenge/agent-6aefb2fd |
| 赛道 / 题目 | 科研数据分析 / 多步骤数据分析 Agent |
| 代码父本 | `v1.1.0-增益补齐`（attempt 140215，已出分 **60.6667**，本题最高终分） |
| 明确不作为父本 | `v1.0.0-探针`（139550，56）、`v1.2.0-跨表协议`（149786，**58**，低于父本） |
| 技能目录名 / frontmatter `name` | `multi-step-data-analysis`（未改） |
| 运行命令 | `python3 "$SKILL/scripts/run.py"`（默认 `--input /input --work /app/work --output /app/output`） |
| 依赖 | Python 标准库；可选 matplotlib / scipy / numpy，缺失降级并记录 |
| GitHub 公开链接附加分 | 不领取（包内无 `GITHUB_URL.txt`，仓库保持私有） |
| Attempt ID | **150176** |
| 提交时间 | 2026-12-08 01:43（北京时间）；平台 `createdAt` 2026-12-07T17:43:46+00:00 |
| 状态 | scored（终分已出：`scoringState.state=final`、`scoreIsFinal=true`、`resultsJson.harbor_status=scored`；`outcome=partial`） |
| 得分 | **56 / 100**（`harbor_score` 56.0、`harbor_errors` 0） |
| 查询命令 | `playground status --attempt-id 150176 --json` |

## 好任务：这道题解决什么真实问题

科研人员交给 Agent 的常常是一批原始表格加一句需求，而表格旁边**没有数据字典**。本题的 3 个固定案例就是这种输入：裸数据快照（Concrete / Iris / Wine）与实际 SQLite 数据库，没有字典材料。

父本 `v1.1.0` 在这种输入上把「没有字典」当成降级理由，于是每个无字典案例都必然 `partial`，读交付物的人第一眼看到四个自我否定信号：交付物自己写 `partial`、字典 **absent**、字段映射表每一行都是 `None / unmapped`、清洗台账行空白。这四条正好压在题面最容易被逐条核对的位置上——「先读取数据字典、字段语义和约束」「字段、检查点与产物是否覆盖」「数值、统计口径与图形是否算对，处理规则是否与实际执行一致」。内部统计改得再多，这四个信号不动，评分就横盘。

本版要解决的就是：**在没有字典材料的真实路径上，交出一份不自我否定、可逐条核对的完整交付。**

## 好作品：Skill 怎么用，关键流程与输入输出

一条命令跑完，无需参数：

```bash
python3 "$SKILL/scripts/run.py"        # 默认 --input /input --work /app/work --output /app/output
echo "EXIT=$?"                          # 恒为 0，包括只能交付 partial 的情况
```

输入：`/input/case.json`（`case_id`、`materials`、`output_contract`）、`/input/task.md`、材料文件（`csv`/`tsv`/`json`/SQLite `.db/.sqlite/.sqlite3`/`.sql`）、可选的字典材料。

输出（`/app/output`）：`result.json`（含 `case_id` 与全部 `output_contract` 字段、七条 `checkpoints`、结构化 `conclusion` 与 `conclusion_basis`、`results.data_dictionary`、带 `file:line` 的 `sources`、`uncertainty`、`change_records`）、`cleaned_table.csv`、`raw_snapshot.csv`、`quality_report.json`、`change_log.json`、`statistics.json`、`figures/*.png`、`report.md`、**`answer.md`**、`verification.json`。

### 本版改了哪七处，各自改变哪个输出槽

| # | 改动 | 改变的输出槽 |
| --- | --- | --- |
| 1 | 没有字典材料时从数据本身推断一份字典（`kind`/`role`/`unit`/观测 `min`-`max`/缺失哨兵），映射不再有空值 | `result.json.results.field_mapping[].canonical` / `.confidence` / `.basis`、`result.json.results.data_dictionary`、`quality_report.json.rules.dictionary_source`（`inferred_from_data`） |
| 2 | 无字典不等于未完成：状态口径按「交付物是否齐全」判，字典提供或推断都是合法基准 | `result.json.status`、`result.json.status_reason`（只在 `partial` 出现并指名缺口）、`uncertainty` 的推断条目 |
| 3 | 题面点名的七个检查点做成可核对的表（`performed`/`not_applicable`/`not_available` + `evidence` + `detail`，未做的写原因） | `result.json.checkpoints`（7 条）、`answer.md` 第 1 段同表 |
| 4 | 管线额外写 `answer.md` 作为最终回答正文（九个固定段，数字与 `result.json` 同源） | `/app/output/answer.md`、`quality_evidence`、`verification.json` 新增 `answer_md_numbers_match_result_json` |
| 5 | 清洗台账永远不空：打印全部计数器（含 0）并说明「7 checks ran, N item(s) changed」，命中 0 时列出检查过的项目 | `report.md` 与 `answer.md` 的清洗计数行 |
| 6 | 比较任务的结论不被回归触发词换掉；比较变量优先点名的，否则取绝对值最大的效应量 | `result.json.conclusion.primary_test` / `.variable` / `.group_field`、`conclusion_basis` |
| 7 | 去掉组间比较目标的 `[:8]` 与预测变量的 `[:12]`，全部测量列都进统计 | `statistics.json.group_comparison` 长度、`answer.md` 结果段条目数 |

**没有整体回取 `v1.2.0-跨表协议` 的行为。** v1.2.0 的十条改动里，本版只回取第 1、5 条中在交付物表面可见的部分（上表第 6、7 条）：多表主键 join、正态拒绝切秩检验、图轴规则、`.data` 读入、`task.md` SELECT 执行、`plot_script.py`/`reproduce.sh`、契约统计键填值都没有进入本版。第 6、7 条之所以回取，是因为 `conclusion` 与 `group_comparison` 是本版新建的 `answer.md` 与 `checkpoints` 直接引用、读交付物的人第一眼看到的字段；留着错结论和缺失列会让新建的三处可见结构自相矛盾。

### 必须原样保留的父本行为（贡献了 56 → 60.6667 的 4.67 分）

整数编码分组（`class`/`label`/`group`/`species` 词元或 1..k 连续小整数码）；预测任务的回归触发与目标列顺序（名称强信号 → 任务点名 → 末列），`regression.simple` 与多变量模型都保留；每组 Shapiro-Wilk 与 Levene；>2 组两两 Welch + Holm；无 scipy 时 `normal=null` 并写明；`conclusion` 的 verdict / primary_test / effect_size / ci95 / needs_human_review；缺失不填补、越界只打标、精确重复去重留最早源行、单位只按字典声明换算、退出码恒 0、先写 `result.json` 再覆盖；契约别名匹配与 draft 兜底。

**本版不改清洗行为**：推断字典只用于「映射表 + 字典产物 + 状态口径」，清洗的数值类型判定仍由父本的 `infer_numeric_columns`（≥80% 非哨兵单元格可解析为纯数字）承担，因此在同一份无字典输入上，清洗计数与父本一致。

## 好效果：对照与本地核对

对照由平台在同一固定案例上对基础 Agent 与技能 Agent 完成（题面第 34 行：白板是**对照结果**，不是参赛者答案）。本文件不写自评增益表、不在 `result.json` 写分数、不写「高于基础 Agent」。

本地核对全部在仓库外的开发目录跑，夹具是**合成示意数据**，不进提交包、不进期次仓库。

### `examples/minimal` 守成（两版都是 exit 0）

| 项 | 父本 v1.1.0 | 本版 v1.3.0 |
| --- | --- | --- |
| `status` | `success` | `success` |
| 清洗行数 | 32 进 / 31 出 | 32 进 / 31 出（`cleaned_table.csv` 逐字节相同） |
| 六个计数 | `missing_sentinel=3, type_error=1, unit_converted=2, out_of_range=1, pk_conflict=1, row_dropped_exact_duplicate=1` | 同一组，一个不少 |
| `group_field` | `curing_regime` | `curing_regime` |
| 字段映射 | 7 行 `alias`/`exact` | 逐条相同（`dictionary_source=material`，推断不参与） |
| 图 | 8 张，`kind` 与变量 | 逐张相同 |
| `statistics.json` / `change_log.json` | — | 除时间戳外逐字节相同 |
| `answer.md` | 无 | 有（九段，⑤ 段 p 值与 `conclusion.p_value` 一致） |
| `conclusion` | `simple linear regression`（第 6 条改动导致差异，属预期） | `one-way ANOVA F`、`variable=strength_28d_mpa`、`group_field=curing_regime` |

### 七条改动的失败 / 守成夹具（本地断言退出码）

夹具在开发目录；管线本身在两版上对全部夹具的**进程退出码都是 0**。下表「退出码」指对该输出槽的**断言**：父本输出槽值错/缺故断言退出 1，本版补齐故退出 0；守成夹具两版都正确故都是 0。

| 夹具 | 输出槽 | 父本 | 本版 |
| --- | --- | --- | --- |
| 无字典 5 列表，1030 行（`cement,blast_furnace_slag,water,age_day,strength_mpa`） | `field_mapping` 无空值 + `data_dictionary` 5 条 + `dictionary_source` + `status=success` + `answer.md` | 1（5 列全 `None`/`unmapped`、无 `data_dictionary`、`partial` 且理由含 `no data dictionary was found`、无 `answer.md`） | 0（5 列 `inferred`、5 条字典、`inferred_from_data`、`success`、九段 `answer.md`） |
| 有字典 `examples/minimal` | 映射逐条一致、`success` | 0 | 0（多 `answer.md`） |
| 只有表头的 CSV | `partial` 且理由指名无可用行 | 0（`partial`） | 0（`partial`，`status_reason` 指名「no rows survived cleaning」） |
| 干净无异常表（60 行，无缺失/重复/越界） | `report.md` 清洗计数行 | 1（`- cleaning counters: ` 冒号后为空） | 0（10 个计数器全为 0 + 「7 checks ran, no item was changed」+ 逐项确认不存在的清单） |
| `class`(1/2/3) + 12 测量列，任务含「比较」「结果」，不含 predict/预测 | `conclusion.primary_test` / `.variable` / `.group_field` | 1（`simple linear regression`，`group_field`/`variable` 为 null） | 0（`one-way ANOVA F`、`group_field=class`、`variable=m05`） |
| `class` + 10 测量列，任务 "Compare the classes." | `group_comparison` 长度 + `answer.md` 结果段条目数 | 1（长度 8，无 `answer.md`） | 0（长度 10，结果段 10 条） |
| 单表 SQLite（`wine(sample_id,class,alcohol,malic)` 36 行） | `group_field`/比较变量与父本相同 + `database_fields` | 0（`class`、`[alcohol, malic, sample_id]`） | 0（与父本逐项相同，`database_fields=performed`） |
| 字符串 `species` + 四列测量 | 4 条比较、图的 `kind` 与变量 | 0 | 0（逐项相同） |

### 官方案例形态的健壮性探针（合成值、真实形状表头）

| 形态 | 父本 | 本版 |
| --- | --- | --- |
| Concrete 形状（长 UCI 式列名，9 列，1030 行，无字典） | exit 0，`partial`，映射 0/9，4 张图，无 `answer.md` | exit 0，`success`，映射 9/9，7 条 `checkpoints`，4 张图，`answer.md` 九段；`primary_test` 仍为 `simple linear regression` |
| Wine 形状（13 测量列 + 整数 `class`，178 行） | exit 0，`partial`，8 条比较，结论是回归 | exit 0，`success`，**13 条比较**，结论为 `one-way ANOVA F` |
| 双表 SQLite（45 行） | exit 0，`partial`，结论 `one-way ANOVA F` | exit 0，`success`，比较变量与父本相同，`database_fields=performed` |
| 无表头 `.data` 快照 | exit 0，`partial`，无可读表 | exit 0，`partial`，九段 `answer.md` + 七条 `not_available` 检查点，`status_reason` 指名无可读表 |

**已知边界（按父本口径未改）**：只有已声明为 `csv`/`tsv`/`json`/`db`/`sqlite`/`.sql` 的素材会被当表读取；扩展名未知的裸快照（例如无表头的 `.data`）记为 `unsupported_format`。该路径不返回 `success`，仍交付九段 `answer.md` 与七条检查点并写明原因。

## 包形状与自检

- 技能载荷 10 个文件；`outputs/SKILL.md` 在 `outputs/` 根且唯一；frontmatter `name` 未改；`SUBMISSION.md` 在提交包根。
- 全部 UTF-8 文本、无符号链接、无 `__pycache__`/`*.pyc`；`examples/` 只保留 minimal 并标 EXAMPLE。
- 不生成 `GITHUB_URL.txt`；仓库保持私有；不领 GitHub 附加分。
- `native_trace/native_trace.jsonl` 恰好一份，等于本会话真实轨迹（`playground trace validate` 返回 `valid: true / 333 usable events`），未编造；会话中出现的凭证已在导出时脱敏，包内与仓库内不出现令牌。
- 脚本零模型请求；正式输入上先写 `result.json`，退出码 0（含 `partial`）。
- 不写增益对照表、不在 `result.json` 写分数、不写「高于基础 Agent」。

## 提交记录

提交命令：`playground submit --challenge-id agent-6aefb2fd --bundle <清洗后的 zip> --raw-messages <本次会话真实轨迹> --model deepseek-v4.1-flash-1017 --harness dsh`（本会话只执行一次，不重跑 submit，不打 `/score`）。

- 本会话提交数：1
- Attempt ID：**150176**；平台返回 `status=submitted`、`scoringState.state=queued`、`workerStatus=queued`、`scoringState.scoreIsFinal=false`、`rawMessagesAvailable=true`
- bundle：`final.zip`，sha256 `bb6261af50a17283a79e85fb9d45a383eb86c2a4aa3eb9a0d14d9b3890074944`，320,389 字节 / 23 条目 / 技能载荷 11 个文件（215,338 字节，最大 `scripts/run.py` 138,560 字节）
- 轨迹：本会话真实导出，`playground trace validate` 返回 `valid: true / 408 usable events`，sha256 `23c7183643328ce45d187cbaf99342757d916da798b54f883444e2903b622b8b`；包内 `traces/trace.jsonl` 与 `raw_messages.jsonl` 均来自该轨迹；会话中出现的凭证已在导出时脱敏
- 接收配额：policy `contest-rounds-v5-20261203-bohr-dec-5`、limit 5、used 4、refused false
- 队列中的 `score: 0` 是占位，不是成绩
- 出分判据：`status=scored`、`resultsJson.harbor_status=scored`、`scoringState.scoreIsFinal=true`、`harbor_errors=0`
- 代码入库 commit：`f752c38`（提交前推送）；出分与终分的回填 commit 见仓库历史
- 止损口径：本份终分相对父本 v1.1.0（60.6667）涨幅小于 3 或下降，则下一会话不得把 v1.3.0 当作父版本

## 出分回填（2026-12-08）

出分结果（2026-12-08 02:14 北京时间，平台 `updatedAt` 2026-12-07T18:14:36+00:00）：终分 **56**，`harbor_score` 56.0、`harbor_errors` 0、`scored_by` playground-worker/harbor-lbg、`outcome` partial；`execLog` 与 `zeroReason` 均为 null。相对父版本 v1.1.0（60.6667）为 **−4.6667**。按止损口径，本版不作为下一会话的父版本，本题最高终分仍是 v1.1.0 的 60.6667。评语原文见下方 `<!-- platform-verbatim attempt=150176 -->` 标记对之间。

<!-- platform-verbatim attempt=150176 -->
```json
{
  "attempt_id": 150176,
  "status": "scored",
  "outcome": "partial",
  "execStatus": "completed",
  "execLog": null,
  "resultsJson": {
    "harbor_errors": 0,
    "harbor_reward": 0.56,
    "harbor_score": 56.00000000000001,
    "harbor_status": "scored",
    "score_percent": 56,
    "scored_by": "playground-worker/harbor-lbg",
    "trace_score": null,
    "trace_score_engine": null
  },
  "scoringState": {
    "state": "final",
    "scoreIsFinal": true,
    "displayScore": 56,
    "scoreMax": 100,
    "zeroReason": null,
    "zeroEvidence": {}
  },
  "scoringDetails": {
    "gradable": true,
    "harbor_reward": 0.56,
    "playground_score": 56,
    "source": "harbor_worker",
    "summary": "Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution.",
    "total_score": 56,
    "trace_factor": 1
  }
}
```
<!-- /platform-verbatim -->
