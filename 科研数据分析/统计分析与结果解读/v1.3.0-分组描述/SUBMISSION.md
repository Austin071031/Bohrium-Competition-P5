# v1.3.0-分组描述 提交记录

| 项目 | 内容 |
| --- | --- |
| 挑战 ID | challenge-c0e1e220 |
| 父版本 | v1.1.0-增益补齐（attempt 140123，已出分 65，harbor_errors=0，outcome=partial） |
| 本版本 | v1.3.0-分组描述 |
| Attempt ID | 141333 |
| 状态 | 已出分（status=scored，harbor_status=scored，scoreIsFinal=true，state=final，harbor_errors=0，outcome=partial） |
| 得分 | 57.67（低于父本 65，本版不作为后续父本） |
| 查询命令 | `playground status --attempt-id 141333 --json` |
| 查询时间 | 2026-12-07 12:06（北京时间） |
| 方向 | 只追加一块：组间任务的分组描述统计 `analysis.descriptive_by_group` |

## 父本与丢弃项

- 父本是 v1.1.0（attempt 140123，终分 65），**不是** v1.2.0（attempt 140739，
  57.3333）。v1.2.0 相对父本降分，整份丢弃，不从它复制任何代码。
- v1.2.0 的四件改动**没有并入**本版：多重回归当主结果、按效应量换图（残差图
  替换散点）、单位只按列绑定、SQLite 按行数选表；同一份里的家族 Holm、填写
  `p_value_raw`、相关/回归的成对删除重算也一并丢弃。本版 `scripts/` 从 v1.1.0
  整份复制，`stat_engine.py` 与 v1.1.0 逐字节相同。

## 本版唯一新增

只改 `scripts/reproduce.py` 的 `analyze()` 与报告写入：

1. 组间任务（`two_group` 或 `multi_group`，且有 `group_col`）在现有检验写完
   之后，对每个组水平 × 每个 `measure_cols` 调用现成的
   `stat_engine.describe()`，写入新键
   `analysis.descriptive_by_group[组水平][测量列]`；组水平用字符串。回归、
   相关、纯描述统计任务不写这个键。
2. `analysis_report.md` 在原有段落之后追加各组的 `n_valid`、`mean`、
   `ci95_mean`（原有段落一字未改），并追加一句：「The 95% CI is the
   uncertainty of the estimate, not the range of individual observations.」
   该句只进报告，不进 `conclusion`。
3. 使用者少做的一步（写在本目录 README，不写进 `result.json`）：组间比较时
   不用再按组手算样本量、均值和均值的 95% 区间。

不新增检验，不改检验矩阵，不改 α=0.05，不改缺失/异常/重复策略，不改
`analysis.descriptive`、`analysis.tests`、`conclusion` 里已有的键。

## 守成核对（examples，两版各跑一次，退出码均 0）

以下字段 v1.3.0 与 v1.1.0 逐值相同：

- `analysis.tests.biomarker`：`test`=Mann-Whitney U，`p_value`=0.004329，
  效应量 `rank_biserial_r`=1.0；
- `conclusion.verdict`=`significant_difference`；
- `data_dictionary.age.unit`=μg/mL；
- 第一张图文件名 `biomarker_by_group_boxplot.png`；
- `analysis.tests` 每条的 `test`/`p_value`/`statistic`/`df`/`effect_size`/
  `significant`、`conclusion` 的 `verdict`/`primary_test`/`p_value`/
  `effect_size`/`ci95`、`data_dictionary` 每个 `unit`、契约顶层值——全相同。

差异只有一处：v1.3.0 多出 `analysis.descriptive_by_group`（v1.1.0 无此键），
且 treatment 与 control 的 biomarker 均值分别等于该组有限值的算术平均
（treatment=27.02，control=8.15）。

## 夹具退出码（dev 目录，不进包、不进仓库）

| 夹具 | 内容 | v1.1.0 退出码 | v1.3.0 退出码 | 结论 |
| --- | --- | --- | --- | --- |
| examples（失败夹具=守成一体） | 两组 biomarker；v1.1.0 无 `descriptive_by_group`，本版有且均值为组内有限值算术平均 | 0 | 0 | 通过 |
| reg-single（预测守成） | 只有 `x`、`y`，任务写「用 x 预测 y」；无 `descriptive_by_group`，`r_squared`=0.989372、斜率=1.960395、p=0.0 两版相同 | 0 | 0 | 通过 |
| wine-shape（Wine 形状） | 整数 `class` 1/2/3 + 4 个数值列，任务写比较；每列 `test` 两版相同，`descriptive_by_group` 有 3 个组水平 | 0 | 0 | 通过 |

检查器 `dev-v13-stat/checks/check.py` 输出 `ALL CHECKS PASS`。

## 本地检查前后退出码

- 前：`python3 -m py_compile scripts/reproduce.py scripts/stat_engine.py` 退出码 0。
- 后：`python3 scripts/reproduce.py --input examples --work /tmp/work --output /tmp/output` 退出码 0（v1.1.0 同样 0）。

## 包自检

- `outputs/` 根有且只有 1 份 SKILL.md（frontmatter `name` 仍是
  `statistical-analysis-interpretation`）；运行命令仍是
  `python3 scripts/reproduce.py --input /input --work /app/work --output /app/output`。
- 依赖仍只有 numpy/scipy/pandas/matplotlib，无网络、无第二入口、零模型请求。
- dry-run 解包后删除 `results/` 与 `logs/`，替换占位 `src/reproduce.py`。
- 无 PLACEHOLDER / `independent_characterization_pending`、无 `__pycache__`/
  `*.pyc`、无符号链接；全部 UTF-8；JSON 可解析；py_compile 通过；
  `native_trace/native_trace.jsonl` 恰好一份且为本会话真实轨迹；无
  GITHUB_URL.txt。
- 领取 GitHub 附加分：否（仓库保持私有）。

<!-- platform-verbatim attempt=141333 -->
status: scored
score: 57.6667
outcome: partial
non_scored_subtype: null
resultsJson: {"harbor_errors": 0, "harbor_reward": 0.57666667, "harbor_score": 57.666667000000004, "harbor_status": "scored", "score_percent": 57.666667, "scored_by": "playground-worker/harbor-lbg", "trace_score": null, "trace_score_engine": null}
scoringState: {"actionNeeded": false, "displayScore": 57.6667, "overrideInEffect": false, "provisionalScore": null, "scoreIsFinal": true, "scoreMax": 100, "state": "final", "workerStatus": null, "zeroEvidence": {}, "zeroReason": null}
zeroReason: null
scoringDetails.summary: Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution.
scoringDetails: {"gradable": true, "harbor_reward": 0.57666667, "playground_score": 57.666667, "source": "harbor_worker", "summary": "Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution.", "total_score": 57.666667, "trace_factor": 1}
execStatus: completed
countsTowardQuota: false
execLog: （空，平台未返回执行日志文本）
harness: dsh
modelTag: kimi-k3
createdAt: 2026-12-04T15:56:53+08:00（北京时间）
updatedAt: 2026-12-04T16:26:44+08:00（北京时间）
bundle_sha256: 5c7c2173a4fb99797d5858dc8d2f51e331bac2bd4d212d9f9e9ef973037ab38b
查询命令: playground status --attempt-id 141333 --json
<!-- platform-verbatim-end attempt=141333 -->
