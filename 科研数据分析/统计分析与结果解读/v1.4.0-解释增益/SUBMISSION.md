# v1.4.0-解释增益 提交记录

| 项目 | 内容 |
| --- | --- |
| 挑战 ID | challenge-c0e1e220 |
| 赛道 / 题目 | 科研数据分析 / 统计分析与结果解读 |
| 父版本 | v1.1.0-增益补齐（attempt 140123，终分 65，harbor_errors=0，outcome=partial） |
| 本版本 | v1.4.0-解释增益 |
| Attempt ID | 149751 |
| 状态 | 已出分（`status=scored`，`harbor_status=scored`，`scoreIsFinal=true`，`state=final`，`harbor_errors=0`，`outcome=partial`） |
| 得分 | 57（低于父本 65，本版不作为后续父本） |
| 查询命令 | `playground status --attempt-id 149751 --json` |
| 查询时间 | 2026-12-07 23:27（北京时间） |
| 提交时间 | 2026-12-07 15:11（北京时间，创建于 2026-12-07T07:11:22Z） |
| 提交命令 | `playground submit --challenge-id challenge-c0e1e220 --bundle build/final.zip --raw-messages build/native_trace.jsonl` |
| bundle_sha256 | `775999bee62c27ae84e494dd81ef78b83f7f8509ecff6e2df90699d48ce47983`（573802 字节，25 个包条目、14 个技能文件） |
| native_trace_sha256 | `d1632ec48669d6c3bdf2a7ceeec7a934bdafe13fbae4cdeab3cf16cae4d2ad75` |
| 额度 | limit=5 used=5 refused=false |
| 方向 | 冻结计算层，只升级「评委读到、agent 执行」的文档与协议层 |
| 运行命令 | `python3 scripts/reproduce.py --input /input --work /app/work --output /app/output` |

## 父本与丢弃项

- 父本只取 **v1.1.0（attempt 140123，终分 65）**。v1.2.0（140739，57.3333）与
  v1.3.0（141333，57.6667）均低于父本，整份不作为代码来源。
- v1.2.0 的四件改动**没有并入**：多重回归当主结果、按效应量换图（残差图替换散点）、
  单位只按列绑定、SQLite 按行数选表；同一份里的家族 Holm、填写 `p_value_raw`、
  相关/回归的成对删除重算也一并丢弃。
- v1.3.0 的唯一新增 `descriptive_by_group` **没有并入**。
- `scripts/reproduce.py` 与 `scripts/stat_engine.py` 从 v1.1.0 整份复制，**逐字节相同**
  （提交前 `diff` 为空）。

## 冻结计算层的决定与证据

1. **改主结果必降分**：v1.2.0 换主检验/换图/改单位绑定/改 SQLite 选表，65 → 57.33。
2. **纯追加也救不回**：v1.3.0 的计算输出是 65 分版的严格超集（只多一个
   `descriptive_by_group` 与报告末尾一句），仍只得 57.67；评语在 Solid 与
   Partial credit 两档间跳，存在 run 级波动，零碎新 JSON 键不兑换成分。
3. 因此本版**不动任何已出分数的计算行为**：检验矩阵、α=0.05、缺失/异常/重复策略、
   效应量与 CI、`data_dictionary` 单位、第一张图文件名、SQLite 选表、契约顶层值全部
   保持 v1.1.0 原样。

## 本版只改文档与 Agent 协议层（五件事与评分点对应）

| # | 改动文件 | 内容 | 目标评分点 |
| --- | --- | --- | --- |
| 1 | `SKILL.md` | 新增 **Final answer protocol**：跑完管线后按固定 7 步成文，只引用 `result.json` / `stats_results.json` 的实测数字（不重跑统计、不额外调脚本），并附 never 清单；修订 frontmatter `description`，写清触发（表格两组/多组/配对/相关/回归/分类关联/描述统计，含缺失/异常/重复/SQLite）与不触发（实验设计、样本量估算、论文写作） | 使用增益·质量增益 15、效率增益 5；可靠体验·调用与易用性 3；题面「结果解释」方向 |
| 2 | `references/decision_matrix.md`（新增） | 设计→前置假设→检验→效应量→校正的可读矩阵，每行注明实现函数名（`stat_engine.two_group_test` / `multi_group_test` / `correlation_test` / `regression_test` / `categorical_test` / `holm` 等） | 创新增益·方法改进 5；生态贡献 |
| 3 | `references/interpretation_playbook.md`（新增） | 四类设计（two_group / multi_group / regression / correlation）的结论模板、`result.json` 占位符路径与禁用写法反例 | 使用增益·解释质量；生态贡献 |
| 4 | `examples/README.md` | 补「期望输出 + 一条复算命令 + 逐项核对清单」，全部标注为示例（example） | 创新增益·创新证据 5；实际效果·结果可核验性 5 |
| 5 | `README.md`、`CHANGELOG.md` | 补用途与适用边界、快速开始、决策矩阵摘要、失败模式表（含退出码 0/1/2）、依赖与版本、如何复算验证、已知局限、题面输出要求逐行映射 | 生态贡献·文档完整性 3、资源可复用性 4；可靠体验·异常处理 3 |

不写增益对照表，不写自评分：质量与增益以平台固定案例、基础 Agent / Skill Agent
对照结果和可核验记录为依据（题面原话）。

## examples 守成值（与 v1.1.0 逐值相同）

两版各在随包 `examples/` 上跑一次，退出码均 0，`result.json` 逐字段相同
（本版不多键、不少键），`analysis_report.md` 与 `cleaned_data.csv` 逐字节相同，
图文件名相同。守成值：

- 主检验 `Mann-Whitney U`，`p_value=0.004329`，`effect_size.rank_biserial_r=1.0`；
- `conclusion.verdict=significant_difference`；
- `data_dictionary.age.unit=μg/mL`；
- 第一张图文件名 `biomarker_by_group_boxplot.png`；
- `analysis.tests` 每条的 `test`/`p_value`/`statistic`/`df`/`effect_size`/`significant`、
  `conclusion` 的 `verdict`/`primary_test`/`p_value`/`effect_size`/`ci95`、
  `data_dictionary` 每个 `unit`、契约顶层值——全部相同。

唯一差异是 `change_records` 的时间戳（运行时刻不同，属预期）。

## 验证（提交前全过）

1. `diff v1.1.0-增益补齐/scripts/{reproduce,stat_engine}.py v1.4.0-解释增益/scripts/`：为空。
2. 两版各跑一次 `examples/`：退出码均 0；`result.json` 逐字段相同（无多键无少键）；
   `analysis_report.md`、`cleaned_data.csv`、`cleaning_report.json` 相同；图文件名相同。
3. `python3 -m py_compile scripts/reproduce.py scripts/stat_engine.py` 通过；`SKILL.md`
   为英文，frontmatter `name` 仍是 `statistical-analysis-interpretation`。
4. `examples/README.md` 的期望数值与第 2 步实际输出的 57 项逐项核对一致，且整节明确
   标注为示例。
5. 两个新 references 文件里引用的函数名在 `scripts/` 中真实存在。
6. 交付要求四行逐行自查通过（Skill 本体→`SKILL.md`；脚本与资源→`README.md`；
   使用与方法说明→`README.md` + `references/`；最小调用示例→`examples/`）。
7. 文件总数：本版 14 个文件（新增两个 references 后），140129 字节，最大单文件
   49998 字节；均在自约束 25 个 / 200KB 以内，也满足题面硬上限 50 个、单文件 500KB、
   总计 2MB。

## 包自检

- `outputs/SKILL.md` 有且只有一份，位于 `outputs/` 根。
- 依赖只有 numpy/scipy/pandas/matplotlib，无网络、无第二入口、零模型请求。
- dry-run 后删除 `results/`、`logs/`、`execution/`；替换占位 `src/reproduce.py` 与
  `characterization.json`。
- 无 PLACEHOLDER / `independent_characterization_pending`、无 `__pycache__`/`*.pyc`、
  无符号链接；全部 UTF-8；JSON 可解析。
- `native_trace/native_trace.jsonl` 恰好一份，为本次会话真实轨迹（`DSH_SESSION_ID`
  指向的会话）。
- `--model` = `deepseek-v4.1-flash-1017`，`--harness` = `dsh`（本次会话真实值）。
- 领取 GitHub 附加分：否（仓库保持私有）；无 `GITHUB_URL.txt`。

<!-- platform-verbatim attempt=149751 -->
status: scored
score: 57
outcome: partial
non_scored_subtype: null
resultsJson: {"harbor_errors": 0, "harbor_reward": 0.57, "harbor_score": 56.99999999999999, "harbor_status": "scored", "score_percent": 57, "scored_by": "playground-worker/harbor-lbg", "trace_score": null, "trace_score_engine": null}
scoringState: {"actionNeeded": false, "displayScore": 57, "overrideInEffect": false, "provisionalScore": null, "scoreIsFinal": true, "scoreMax": 100, "state": "final", "workerStatus": null, "zeroEvidence": {}, "zeroReason": null}
zeroReason: null
scoringDetails.summary: Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution.
scoringDetails: {"gradable": true, "harbor_reward": 0.57, "playground_score": 57, "source": "harbor_worker", "summary": "Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution.", "total_score": 57, "trace_factor": 1}
execStatus: completed
countsTowardQuota: false
execLog: （空，平台未返回执行日志文本）
harness: harbor-lbg
modelTag: unknown
createdAt: 2026-12-07T15:11:22+08:00（北京时间）
updatedAt: 2026-12-07T15:35:23+08:00（北京时间）
bundle_sha256: 775999bee62c27ae84e494dd81ef78b83f7f8509ecff6e2df90699d48ce47983
查询命令: playground status --attempt-id 149751 --json
<!-- platform-verbatim-end attempt=149751 -->

<!-- 终分回填：平台出分后在此追加 status/outcome/resultsJson/scoringState/scoringDetails 原文 -->
