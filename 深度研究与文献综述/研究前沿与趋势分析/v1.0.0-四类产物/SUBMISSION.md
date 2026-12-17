# SUBMISSION — 研究前沿与趋势分析 Skill

- 赛道：深度研究与文献综述
- 题目：研究前沿与趋势分析（挑战 ID `challenge-073af7d3`）
- 提交版本：`v1.0.0-四类产物`
- 父版本：无（本题首次提交，版本表此前为空）
- 本次覆盖维度：实际效果（40）、使用增益（25）、创新增益（15）、可靠体验（10）、生态贡献（10）
- 作品位置：本目录（提交包根）。入口 `SKILL.md`；运行入口 `scripts/run.py`；自查 `scripts/selftest.py`
- 作品链接：见包根 `GITHUB_URL.txt`

## 好任务

科研人员判断一个方向“现在做到哪、往哪走、哪里还空着”，靠的不是一次检索，而是把同一主题下跨年份、跨子领域的文献放到一起看：产出量在哪些年份抬升或回落，主题如何出现、合并、分裂和衰退，各阶段的代表性工作是谁，哪些问题被反复提出却始终没有可靠答案。现成 Agent 在这件事上的典型失败是：把检索结果前若干条当“前沿”、把关键词热度当“趋势”、把术语换了说法当“新兴主题”、把引用数最高的一批当“代表作”、把“没检索到”当“研究空白”。

题面把判据写得很硬：趋势要由可核对的年度分布支撑，演化要说清“什么时候、因为什么变化”，代表作要覆盖各阶段且口径可说明，空白要有排除证据而不是检索遗漏。而论文产出量与主题词在不同年份的口径并不一致——见刊年、arXiv 首发年、版本日期常常差一到两年，同一年份口径换一下，峰值年份就变了。这道题的价值在于：把这种“看起来像结论、其实取决于口径”的判断，做成每条都带原文定位、可被独立复算的产物。

## 好作品

一条命令跑完 `prepare → analyse → gate → finalize`，把研究问题与本机材料做成四类趋势产物。管线内 **0 次模型调用**、**不联网**，真实 10 个来源约 5 秒出产物。

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL=/app/submission
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" 2>/dev/null && pwd)"
[ -f "$SKILL/scripts/run.py" ] || { echo "skill not found" >&2; exit 2; }
python3 "$SKILL/scripts/run.py"
```

路径可显式映射：`--input <输入> --work <工作> --output <输出>`；`--stage prepare|finalize` 可分步。

**输入**：`/input/case.json`（字段名不固定，支持别名/camelCase）、`/input/task.md`、`/input/**` 材料（PDF 全文、文本、元数据 JSON）。
**输出**：`/app/output/result.json`（题面 `output_contract` 每个键 + `case_id`）、`evidence_matrix.csv`、`run_report.md`。

**四个产物与它们对应的考察内容**

| 产物 | 对应考察内容 | 关键字段 |
| --- | --- | --- |
| 时间趋势 | 趋势由可核对的年度分布支撑 | `time_trend.year_basis` / `year_basis_definition` / `counts` / `changes[].classification` / `turning_points` / `fluctuations` / `basis_sensitivity` / `basis_changes_conclusion` |
| 主题演化 | 演化说清什么时候因为什么变化 | `theme_evolution.themes[].years` / `status` / `trajectory` / `sub_theme_first_year` / `merge_events` / `term_drift[].same_name_different_meaning` |
| 代表性工作 | 代表作覆盖各阶段且口径可说明 | `representative_works.selection_rule` / `stages[].representatives` / `stages[].coverage` / `coverage_ratio` |
| 研究空白 | 空白有排除证据而非检索遗漏 | `research_gaps.quoted_gaps[].retrieval_range` / `exclusion` / `repeatedly_raised` / `coverage_gaps` / `gap_rule` |

**五处方法要点（每处都能被独立复核）**

1. **年份三口径取证 + 逐来源解析年**。见刊行、arXiv 编号 `YYMM`、元数据三处分别取年，各自带页码行号。见刊行只在**首页**读（第 9 页的年份是被引文献的年份），arXiv 也只在首页读（页 14 参考文献里的 `arXiv:1904.10509` 不是本文首发年）。产物用逐来源解析年（见刊 → arXiv → 元数据），单口径序列仍计算并放进 `basis_sensitivity`；峰值年份随口径变化时 `basis_changes_conclusion=true`，总体判断里重述。
2. **转折点判据显式**。`|delta| >= 2` 且当年至少 2 个来源才算 `turning_point`，否则 `single_year_fluctuation`；判据写进每一行 `rule`。
3. **主题只在有可引用片段时报告**。`references/theme_lexicon.json` 只决定查什么词，不是“主题存在”的断言。无匹配记 `not_evidenced_in_material`；只在无年份来源出现的记 `present_but_undatable`。
4. **代表作不用被引排序**。本机材料没有引用数，规则明示且不依赖引用数：主题在全语料首次出现的来源（方法首创，含长尾）权重 2 倍，再看阶段内主题广度。
5. **空白三件套**。原文未决陈述 + 检索范围 + 排除条件，缺一不可；表注、表格行、指标说明永不算空白；同一强线索且至少 3 个共享实词才算跨来源重复提出。

**证据闸门**：每条判断的引文须逐字存在于命名来源，且须落在记录的页上；唯一可修复则修复留痕，否则拒收。产物只能引用闸门接受过的 `evidence_id`。

**适用与限制**：只处理本机材料；不做联网检索、不做单篇逐句精读、不重跑论文实验。语料是本机便利样本，某阶段来源数是材料覆盖而非领域产出，`uncertainty.bias_notes` 明写。材料没有引用数，代表作不假装使用总被引口径。材料缺失、无法判断、运行失败在 `run_status.status_breakdown` 分三类陈述；任何情况都仍写出 `result.json`。依赖：核心管线仅标准库；PDF 首选外部 `pdftotext`（poppler-utils），缺失时回退可选 `pypdf`。

## 好效果

### 自查与复现（真实退出码）

| 检查 | 命令 | 结果 |
| --- | --- | --- |
| 技能自查 | `python3 "$SKILL/scripts/selftest.py"` | **PASS 36/36**，退出码 **0**（正常 / 确定性重跑 / 无年份来源 / 离题材料 / 伪造引文 / 错页定位 / 元数据不可引 / 缺 case.json / 参考文献年份防误读 / 转折点阈值） |
| 真实 10 来源 | `python3 "$SKILL/scripts/run.py" --input … --work … --output …` | 退出码 **0**，约 6 秒，656/656 条证据通过闸门，引文/定位真实性 **1.0**，`status=partial`（1 个纯元数据来源无可引年份） |
| 最小示例 | `python3 "$SKILL/scripts/run.py" --input examples/minimal …` | 退出码 **0**，`status=success`，两篇虚构短文出全四类产物；`examples/minimal/expected_output.md` 明确标注为示例 |
| 包体 | — | 全部 UTF-8 文本、无符号链接、无二进制、不夹带预制 `result.json`；从包目录直接运行不产生 `__pycache__` |

### 与基础 Agent 的真实 A/B（本机真实材料，示例，**不进提交包**）

9 篇真实公开全文 + 真实元数据，两条臂输入 12 文件逐字节相同（sha256 校验）。基础臂只给输入、明确禁止查找任何 skill；技能臂按 Skill 全流程跑并把 `/input`、`/app/work`、`/app/output` 映射到本机。金标准由独立 sub-agent 只读真实 PDF 构建（39 条，5 个维度）。

<!-- AB-RESULT -->
| 指标 | 基础臂 | 技能臂 | 判据 |
| --- | --- | --- | --- |
| 报出条目 | 45 | 656 | — |
| recall（金标准 24 条，5 维） | 0.2500 | **1.0000** | 不低于基础臂 ✅ |
| recall 逐维 | D1 0.00 / D2 0.00 / D3 0.00 / D4 0.25 / D5 0.00 | D1 1.00 / D2 1.00 / D3 1.00 / D4 1.00 / D5 1.00 | 每维 > 0 ✅ |
| precision（引文真实性） | 0.9111 | **1.0000** | 不低于基础臂 ✅ |
| quote veracity | 0.9111 | **1.0000** | = 1.0 ✅ |
| locator veracity | 0.9111 | **1.0000** | = 1.0 ✅ |
| facet coverage | — | D1 1.0 / D2 0.89 / D3 0.83 / D4 0.80 / D5 0.83 | 每维 ≥ 0.5 ✅ |
| 四类产物齐全 | 是 | 是 | ✅ |
| `run_status` / `uncertainty` | 是 / 是 | 是 / 是 | ✅ |

打分命令 `python3 _ab-real2/score_ab.py`：**退出码 0（PASS）**，`_ab-real2/out/verdict.json` 的 `pass` 为 `true`，9 项检查全 `true`。输入隔离：两臂 `base/input` 与 `skill/input` 12 个文件 sha256 逐一相同（34,408,212 字节）。

金标准 24 条由独立 sub-agent 只读 9 篇真实 PDF 建成，未查看技能实现。基础臂被明确告知不得查找仓库内任何 skill 或脚本。

**说明**：题面写明白板/对照由平台生成、文字自述不能替代实际运行证据，因此上表是本地对照记录，不作为包内证明。本包不声称已完成包内对照。

### 仍未纳入本版（如实记录，不当作已完成）

- **包内对照臂产物**：包内只有本技能自身的产物，增益的「可验证性」依赖平台对照。
- **三个固定案例**：平台隐藏案例拿不到，也未拉取；本地只用真实公开材料，未放进包。
- **创新边界量化**：三口径年份、转折点判据、空白三件套在代码与产物里可观察，但没有相对商业工具或已有综述的边界定量。
- **引用数据**：材料无引用数字段，故不作任何被引排序；这不是省略，是材料限制。

## 版本与提交记录

| Attempt ID | 状态 | 得分 | 覆盖维度 | 一句话方向 |
| --- | --- | --- | --- | --- |
| `161952` | 已出分 | **60.3333** | 实际效果 40 / 使用增益 25 / 创新增益 15 / 可靠体验 10 / 生态贡献 10 | v1.0.0 四类产物：三口径年份 + 逐来源解析年、转折点判据、主题轨迹与术语漂移、方法首创加权代表作、空白三件套；fail-closed 闸门；selftest PASS 36/36 |

查询命令与时间（北京时间 2026-12-17 15:16）：

```bash
playground status --attempt-id 161952 --json
```

平台字段：`status=scored`、`resultsJson.harbor_status=scored`、`scoringState.scoreIsFinal=true`、`scoringState.state=final`、`score=60.3333`、`scoringDetails.total_score=60.333333`、`outcome=partial`、`parentAttemptId=null`。

<!-- platform-verbatim attempt=161952 -->
```
scoringDetails.summary: Received and graded in full. Solid — refine for a more complete and rigorous solution.
resultsJson: harbor_errors=0, harbor_reward=0.60333333, harbor_score=60.333333, harbor_status=scored, scored_by=playground-worker/harbor-lbg
scorecard: harbor_replay_executed=1, harbor_reward=0.60333333, harbor_score=60.333333
scoringState: scoreIsFinal=true, state=final, scoreMax=100, actionNeeded=false, overrideInEffect=false
status=scored, outcome=partial, execStatus=completed, countsTowardQuota=false, authorId=a0516
createdAt=2026-12-14T09:30:33+00:00, updatedAt=2026-12-14T16:19:43+00:00
execLog: 无「未进入沙箱评测」「不扣次数」「unsupported Skill resource」「未收到提交包」「已被后续提交取代」任一记录；本题无 github_reason。
```
