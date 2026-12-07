# v1.1.0-增益补齐 提交记录

| 项目 | 内容 |
| --- | --- |
| 挑战 ID | challenge-c0e1e220 |
| 父版本 | v1.0.0-初版（attempt 139097，已出分 59，rank 28） |
| 本版本 | v1.1.0-增益补齐 |
| Attempt ID | 140123 |
| 状态 | 已出分（status=scored，harbor_status=scored，scoreIsFinal=true，state=final） |
| 得分 | 65 |
| 查询命令 | `playground status --attempt-id 140123 --json` |
| 查询时间 | 2026-12-07 12:06（北京时间） |
| 方向 | 四条主产物检查：整数编码分组识别、预测/回归目标识别、`output_contract` 统计字段填计算值、结构化结论绑定效应量与区间 |
| 父版本归因 | 59 = partial，评语「push your agent for a more complete, genuinely-derived solution」；本版不据评语推导，只用父版本在固定案例类型上的可证伪失败 |

## 覆盖表（使用增益 + 创新增益，按题面原句）

| 维度 | 分值 | 原句要点 | 判断 |
| --- | --- | --- | --- |
| 使用增益·质量增益 | 15 | 相同数据/问题/工具权限下，统计正确性、假设检验规范性、解释质量稳定提升 | 部分落地：假设检验规范性（正态性/方差齐性先行+按规则选检验）父版本已有；统计正确性在「整数编码分组」与「预测目标识别」两处有可证伪缺口，本版补齐 |
| 使用增益·效率增益 | 5 | 减少清洗/重算/核对/解释撰写的人工修改量 | 父版本已落地：确定性管线自动完成清洗+统计；本版进一步免去「手动翻 p 值/效应量填契约」「手动改写成结论」两步 |
| 使用增益·增益可验证性 | 5 | 公平对照证明改善（加载与不加载两组原始输出并存） | 不做：由平台对固定案例做对照，技能内不写自述对照表（本维度无失败/守成夹具，不选） |
| 创新增益·新增能力 | 5 | 按数据分布与设计自动选检验、把效应量与区间绑定到具体结论、字段口径不明时主动追问 | 部分落地：「自动选检验」父版本已有；「绑定结论」与「主动追问（needs_human_review）」父版本未落地，本版补齐（检查 3、4） |
| 创新增益·方法改进 | 5 | 清洗规则、检验流程、效应量选择、结果解释有实质改进 | 父版本已落地：rank-biserial r / ε² / Holm 等匹配非参数检验的效应量 |
| 创新增益·创新证据 | 5 | 用真实数据与对照说明创新点相对现有方案的位置与价值 | 不做：对照由平台完成，不写自述表（无失败/守成夹具，不选） |

## 归因表（全部评分点，单终分版本下判断均为推断）

| 评分点 | 分值 | 判断（推断） |
| --- | --- | --- |
| 任务完成度 | 15 | 还没碰过：父版本在 Wine（整数分组）与 Concrete（预测）上退回描述统计，漏掉题目要求的推断统计环节，本版首次针对 |
| 结果正确性 | 15 | 还没碰过：同上，漏跑导致对应统计量/p/效应量/区间整体缺失 |
| 结果完整性 | 5 | 还没碰过：父版本对统计类契约字段一律填 null，本版首次补计算值 |
| 结果可核验性 | 5 | 父版本已落地：change_records/日志/复现证据齐全 |
| 质量增益 | 15 | 部分落地：见覆盖表 |
| 效率增益 | 5 | 父版本已落地 |
| 增益可验证性 | 5 | 不做（平台对照） |
| 新增能力 | 5 | 部分落地：本版补「绑定结论」与「主动追问」 |
| 方法改进 | 5 | 父版本已落地 |
| 创新证据 | 5 | 不做（平台对照） |
| 调用与易用性 | 3 | 父版本已落地：一条命令运行 |
| 运行稳定性 | 4 | 父版本已落地：partial-first 落盘、异常兜底 |
| 异常处理 | 3 | 父版本已落地：样本不足/零方差/无数据/单位不明均有处置 |
| 文档完整性 | 3 | 父版本已落地，本版同步更新 SKILL.md/README/CHANGELOG/references |
| 资源可复用性 | 4 | 父版本已落地 |
| 分享推广价值 | 3 | 不做（不领 GitHub 附加分，仓库保持私有） |

## 新进的四条检查（每条写齐四行）

### 检查 1：整数编码分组列识别（推断统计 / 任务完成度·结果正确性）

1. 输入槽：`/input/case.json`（含 `output_contract`）＋ `/input/task.md` ＋ 数据文件（CSV/JSON/SQLite）。夹具用 Wine 同款：整数编码分组列 `class`（1/2/3）＋ 13 个数值测量列。
2. 输出槽：`result.json` 的 `analysis.plan.group_col` 与 `analysis.tests`（题面点名的「统计结果」主产物）。
3. 失败夹具：Wine 型夹具（`class`=1/2/3 整数）。父版本把 `class` 判成 numeric，`group_col=None`、`task_type=descriptive`、`tests` 为空，漏跑组间比较；检查命令退出码 1。本版 `group_col=class`、`task_type=multi_group`、12 条组间检验，退出码 0。
4. 守成夹具：Iris 型夹具（`species` 为字符串分组）。父版本与本版都识别 `group_col=species`、`task_type=multi_group`，退出码均为 0。
   - 使用者少做的一步：不再手工指定「哪一列是分组」——脚本按整数编码与列名信号自动识别分组因子。

### 检查 2：预测/回归目标列识别（推断统计 / 任务完成度·结果正确性）

1. 输入槽：`/input/case.json`＋`/input/task.md`＋数据文件。夹具用 Concrete 同款：8 个成分列 + 1 个强度目标列，`task.md` 写「预测混凝土抗压强度」。
2. 输出槽：`result.json` 的 `analysis.plan.task_type` / `y_col` 与 `analysis.tests` 中的 `regression(...)` 条目（题面点名的「统计结果」主产物）。
3. 失败夹具：Concrete 型夹具（任务用「预测/强度」，列名是英文，目标列未在 case.json 显式声明）。父版本 `task_type=descriptive`、无回归条目，检查退出码 1。本版 `task_type=regression`、`y_col=强度列`、8 条 `regression(...)`，退出码 0。
4. 守成夹具：显式命名预测夹具（任务写「用 x 预测 y」，列名就是 `x`/`y`）。父版本与本版都 `task_type=regression`、`y_col=y`，退出码均为 0。
   - 使用者少做的一步：不再手工指出哪一列是预测目标——脚本按显式字段→列名语义→末列约定自动定位，并对每个预测变量跑回归。

### 检查 3：`output_contract` 统计字段填计算值（结果完整性）

1. 输入槽：`/input/case.json` 的 `output_contract`（dict，字段如 `primary_p_value`/`primary_effect_size`/`primary_ci95`）。
2. 输出槽：`result.json` 顶层的每个 `output_contract` 字段。
3. 失败夹具：两组比较夹具，契约含 `primary_p_value`/`primary_effect_size`/`primary_ci95`/`conclusion`。父版本四格全填 `null`（只按文件名映射，无文件名匹配即 null），检查退出码 1。本版分别填 0.0 / 效应量 dict / CI dict / 结论 dict，退出码 0。
4. 守成夹具：路径类契约夹具（`cleaned_table`/`statistical_results`/`figures`/`analysis_report`）。父版本与本版都映射到 `cleaned_data.csv`/`stats_results.json` 等相对路径，退出码均为 0。
   - 使用者少做的一步：不再从 `stats_results.json` 手动翻 p 值、效应量与区间去填契约字段。

### 检查 4：结构化结论绑定效应量与区间（结果解释 / 创新增益·新增能力）

1. 输入槽：`/input/case.json`＋`/input/task.md`＋数据文件。
2. 输出槽：`result.json` 的 `conclusion` 字段（题面点名的「结果解释」主产物）。
3. 失败夹具：两组比较夹具。父版本顶层无 `conclusion` 字段（结论只散落在 `analysis_report.md` 自由文本里，机器无法核对），检查退出码 1。本版 `conclusion` 含 `verdict`/`primary_test`/`p_value`/`effect_size`/`ci95`/`practical_significance`/`caveats`/`needs_human_review`，退出码 0。
4. 守成夹具：现有两组示例（父版本 `analysis.interpretation` 已有正确解读）。本版保留 `analysis.interpretation` 且条目数不变，`conclusion.verdict` 与父版本解读的显著性判断一致，退出码均为 0。
   - 使用者少做的一步：不再把 p 值、效应量与区间手动改写成报告结论——脚本直接给出「显著 + 大效应 + 区间 + 待确认项」的结构化结论。

## 检查前后退出码（本地校验脚本 `/tmp/fixtures/check*.py`）

| 检查 | 失败夹具·父版本 | 失败夹具·本版 | 守成夹具·父版本 | 守成夹具·本版 |
| --- | --- | --- | --- | --- |
| 1 整数分组识别 | 1 | 0 | 0 | 0 |
| 2 预测目标识别 | 1 | 0 | 0 | 0 |
| 3 契约统计字段填值 | 1 | 0 | 0 | 0 |
| 4 结构化结论 | 1 | 0 | 0 | 0 |

## 主产物字段变化（真实材料 UCI Wine / Concrete / 两组夹具，父版本 → 本版）

| 夹具 | 输出槽 | 父版本 | 本版 |
| --- | --- | --- | --- |
| Wine（整数 class） | `analysis.tests` | 空（无检验） | 12 条（one-way ANOVA + post-hoc） |
| Concrete（预测强度） | `analysis.tests` | 空（无检验） | 16 条（8 回归 + 8 相关） |
| 两组契约夹具 | `primary_p_value` | null | 0.0 |
| 两组契约夹具 | `primary_effect_size` | null | `{"d":-2.546, ...}` |
| 两组契约夹具 | `conclusion` | 无此字段 | `{"verdict":"significant_difference", ...}` |

## 出分卡

- 评分点原文和分值：见上文覆盖表与归因表（题面分值表：实际效果 40、使用增益 25、创新增益 15、可靠体验 10、生态贡献 10）。
- 检查前后退出码：见上表。
- 包自检：outputs 根只有 1 份 SKILL.md；23 个文件、133128 字节；无 PLACEHOLDER/independent_characterization_pending；无符号链接；全部 UTF-8；JSON 可解析；py_compile 通过；native_trace 恰好一份且与 --raw-messages 轨迹一致（sha256 4bc111ee…）；无 GITHUB_URL.txt。
- 真实轨迹路径：`traces/统计分析与结果解读-v1.1.0.jsonl`
- 本次 model 与 harness：harness=`dsh`（`DSH_SHELL=1`，`DSH_SESSION_ID` 存在）；model=`dspro-high`（本会话 assistant 模型，沙箱未暴露 LLM id，按会话上下文记录）。
- auth 邮箱：austin0710@163.com
- 已推送到私有仓库的 commit：6fcc240（提交前代码入库）；attempt 回填 commit 见后。

<!-- platform-verbatim attempt=140123 -->
status: scored
score: 65
outcome: partial
non_scored_subtype: null
resultsJson: {"harbor_errors": 0, "harbor_reward": 0.65, "harbor_score": 65, "harbor_status": "scored", "score_percent": 65, "scored_by": "playground-worker/harbor-lbg", "trace_score": null, "trace_score_engine": null}
scoringState: {"actionNeeded": false, "displayScore": 65, "overrideInEffect": false, "provisionalScore": null, "scoreIsFinal": true, "scoreMax": 100, "state": "final", "workerStatus": null, "zeroEvidence": {}, "zeroReason": null}
zeroReason: null
scoringDetails.summary: Received and graded in full. Solid — refine for a more complete and rigorous solution.
scoringDetails: {"gradable": true, "harbor_reward": 0.65, "playground_score": 65, "source": "harbor_worker", "summary": "Received and graded in full. Solid — refine for a more complete and rigorous solution.", "total_score": 65, "trace_factor": 1}
execStatus: completed
countsTowardQuota: false
execLog: （空，平台未返回执行日志文本）
<!-- platform-verbatim-end attempt=140123 -->
