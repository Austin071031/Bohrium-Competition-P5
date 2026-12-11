# SUBMISSION — 深度研究与文献证据综合 Skill

- 赛道：深度研究与文献综述
- 题目：深度研究（挑战 ID `agent-f8fb8bda`）
- 题目链接：https://play.bohrium.com/challenge/agent-f8fb8bda
- 提交版本：`v1.1.0-调用兜底`
- 本次覆盖维度：实际效果（40）、使用增益（25）、可靠体验（10）
- 作品位置：本目录（提交包根）。入口 `SKILL.md`；运行入口 `scripts/run.py`
- 父版本：`v1.0.0-证据回链`（attempt 153835，`evaluation_error`：平台侧 `JudgeUnavailable`，包已入站 20 文件 `copied:true`、`harbor_errors:0`，从未被评测，未扣提交次数）
- 本版性质：**只改一处调用兜底，机制与产物字段冻结**（`scripts/*.py` 与父版逐字节相同）

## 好任务

科研人员交给 Agent 的往往不是一个能一次答完的问题，而是一段需要多步推进的研究任务：先把问题拆成能分别检索的子问题，再安排查什么、按什么顺序查，接着调用检索、解析、计算等工具取回材料，最后把材料组织成有依据、有边界的结论。现成 Agent 在这条链路上的常见毛病是：拆解停在表层、检索计划没有依赖关系、工具调用不留记录、证据表与正文脱节、遇到冲突结论直接取一方或写成"尚存争议"、研究空白写成套话。

这道题要的正是把这条链路做成可运行、可复核、可复跑的最小成果。判断做没做对不看回答多长、调用多少工具，而看三件事：问题被拆成哪些可独立检索的子问题、每条结论能否回链到具体文献段落、整条路径能否被他人按记录复跑。题面明确：文字自述不能替代实际运行证据。

## 好作品

一个可被 Agent 调用的 Skill：一条命令跑完 `prepare -> adjudicate -> gate -> finalize`，把研究问题与本机材料做成结构化研究产物。

**调用**（Agent 只需第一条命令）：

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" && pwd)"
python3 "$SKILL/scripts/run.py"
```

本地复跑可显式映射路径：`--input <输入> --work <工作> --output <输出>`；`--stage prepare` / `--stage finalize` 可分步。

**输入**：`/input/case.json`（案例信封，字段名不固定）与 `/input/task.md`，材料为 `/input` 下的 PDF 全文、文本或元数据记录。
**输出**：`/app/output/result.json`（含题面 `output_contract` 的每个键与 `case_id`）、`evidence_matrix.csv`、`run_report.md`。

**关键流程**：

1. **prepare** — schema 无关读取案例信封；逐材料提取（PDF 走「阅读顺序 → layout 表格 → pypdf」三路阶梯，每级写工具账）；把折行重新拼段后切句，产出带页/行定位的片段；把研究问题恒拆成十个方面的子问题并标注依赖；做内容级检索去重与停止条件；候选集三层——逐子问题词面候选、**来源要点扫描**（每来源首页正文 + 全部表/图题 + 按其余句子要点显著性取前 8）、**覆盖率回填**。
2. **adjudicate** — 确定性自动判读先铺底（单调补全，Agent 条目只增不改）；Agent 按模板写 `/app/work/judgments/<SQn>.json`，并执行**逐来源通读**：亲自打开每篇来源，把比较结论、基准数值（数据集/预测长度/指标/数值）、作者自述局限与适用范围逐条带逐字引文 + 页/行入表。
3. **gate** — fail-closed 两道检查：引文必须逐字存在于命名来源（NFKC + 连字符断行合并 + 空白折叠后判定），且必须落在记录的页上。定位唯一可修复则修复并留痕，否则拒绝并写原因。被拒条目不进入证据矩阵、不为任何结论提供支撑。
4. **finalize** — 写出契约透传的 `result.json`，含六类要点段与可重算质量指标。

**六类要点的字段落点**：`decomposition`（问题拆解）、`retrieval_plan`（检索覆盖，含 `skip-duplicate` 决定与停止条件）、`evidence_matrix`（证据回链，每行带 locator、逐字引文与两道闸门布尔值）、`conflicts`（冲突证据，两侧逐字引文 + 强弱 + 适用范围）、`synthesis`（综合结论，每条带 `evidence_ids`）、`research_gaps`（研究空白，每条写明依据：材料自述缺口/检索缺口/复现缺口/材料缺口）。另有 `tool_calls`（多步工具调用账）、`uncertainty`、`run_status`、`quality_metrics`、`reproducibility`、`contract_map`。

**适用与限制**：只处理本机材料，不联网、不调用在线数据库，管线内模型请求数为 0；不做单篇逐句精读、全文翻译、写作润色与重跑论文实验。材料缺失、无法判断、运行失败三者分开记录，任何情况都仍写出 `result.json`。

## 好效果

### 自查与复现（真实退出码）

| 检查 | 命令 | 结果 |
| --- | --- | --- |
| 技能自查 | `python3 "$SKILL/scripts/selftest.py"` | **PASS 29/29**，退出码 **0**（1 个正常夹具 + 6 个退级夹具） |
| 提交包复现入口 | `python3 src/reproduce.py` | `REPRODUCE OK (selftest=0, example=0)`，退出码 **0** |
| 最小示例 | `python3 "$SKILL/scripts/run.py" --input examples/minimal --work … --output …` | 退出码 **0**，六类要点 6/6，引文/定位真实性 1.0 |
| 调用兜底（本版新增） | 布局 A 有 `/skills/weekly-skill`；布局 B 无该目录、只有 `/app/submission`；`cwd=/` | 三种情况均解析到正确目录，`status=success`、29 条证据、退出码 **0**；三者都缺失时显式退出 **2**，不再静默落在错误目录 |

### 与基础 Agent 的真实 A/B（本机真实材料，示例，不进提交包）

- **材料**：9 篇真实公开全文（Informer / Autoformer / FEDformer / DLinear·Zeng / PatchTST / TimesNet / N-BEATS / N-HiTS / ETSformer），加一份真实元数据记录，共 12 个文件、约 33 MB。两条臂的输入逐字节相同（12/12 sha256 一致）。
- **两条臂是两个真实 sub-agent**：基础臂只给输入目录与通用 prompt，明确禁止查找任何 skill / 脚本 / 工具链；技能臂给同一输入加本 Skill，按 `prepare → adjudicate → gate → finalize` 跑完，并把 Skill 的 `/input`、`/app/work`、`/app/output` 映射到本机路径。两条臂各自写出 `base_result.json` / `skill_result.json`，互不读取。
- **金标准**：与两条臂独立的 sub-agent 只读 9 篇真实 PDF 构建，18 条发现全部经校验逐字存在于材料且落在记录的页上（18/18，0 失败）。评分维度金标准另有 `rubric_gold.json`，逐条抄自题面 content 的「评分维度概要」考察内容。
- **打分**：脚本 `_ab-real/score_ab.py` 只读两条臂真实写出的产物 + 独立金标准 + 真实材料，退出码 **0**；材料级发现召回另由**盲判**独立 sub-agent 完成（两份产物匿名重标为 A/B，映射单独保存，判读方只读 packet）。

| 指标 | 基础臂 | 技能臂 | 判据 |
| --- | --- | --- | --- |
| recall（按题面考察内容，实际效果/使用增益/可靠体验） | 0.25 / 0.00 / 0.00 | **1.00 / 1.00 / 1.00** | 技能臂不低于基础臂且三维度全项覆盖 |
| precision（报出条目中引文可逐字核实占比） | 0.9661 | **1.0000** | 不低于基础臂 |
| quote veracity | 0.9661 | **1.0000** | 必须 1.0 |
| locator veracity | 0.9661 | **1.0000** | 必须 1.0 |
| facet coverage（该维度考察内容涉及的字段/行为） | 0.6154 / 0.1111 / 0.2727 | **1.00 / 1.00 / 1.00** | 三维度全项覆盖 |
| 材料级发现召回（盲判，18 条） | 8/18 | **15/18** | 不低于基础臂 |
| run_status | `complete_with_declared_partial_coverage` | `success` | — |

技能臂产物：`reported_items=153`、`evidence accepted/rejected=175/0`、`conflicts=11`、`research_gaps=16`、`source_coverage=1.0`、`sub_question_coverage=1.0`、`back_link_rate=1.0`、`synthesis=55`、9/9 论文进入证据矩阵。

**这次 A/B 直接改过什么（不是自述，是失败样本驱动）**：
1. 第一轮技能臂 47 条证据、材料级召回 4/18，低于基础臂 8/18。归因：候选集只做词面检索，来源的表格与结果段没有被摆上桌面。
2. 加「来源要点扫描 + 覆盖率回填」后证据 128 条，材料级召回仍 4/18 —— 证明瓶颈不在候选层。
3. 加「候选是地板不是天花板」的逐来源通读要求后，证据 175 条、材料级召回 **15/18**，同时 fail-closed 闸门保证引文与定位真实性仍为 1.0。每一步都是同一套 A/B、同一份输入重跑。

**边界**：本地 A/B 通过是必要不充分，它证明机制生效，不代表平台给分。平台 3 个隐藏案例拿不到，金标准是本机真实材料上的，不是平台案例。未覆盖到的 3 条材料级发现（DLinear 自述模型容量限制、时间序列可预测性边界、ARIMA 的短长程反转）已在 `research_gaps`/`uncertainty` 中如实记录，不做补写。

## 版本与提交记录

| Attempt ID | 状态 | 得分 | 覆盖维度 | A/B verdict | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| 154733 | evaluation_error | evaluation_error | 实际效果 40 / 使用增益 25 / 可靠体验 10 | `_ab-real/out/verdict.json`：`pass=true`（机制冻结，沿用父版同一份 verdict）；盲判材料级召回 技能 15/18 vs 基础 8/18 | 只改调用兜底：`/skills/weekly-skill` → `/app/submission` → 脚本自身目录，三者都没有则显式退出 2；机制与产物字段冻结 |

<!-- platform-verbatim attempt=154733 -->
查询命令: playground status --attempt-id 154733 --json
查询时间: 2026-12-11 10:30:59（北京时间）
status=pending_review
score=0
scoringState={"actionNeeded": null, "displayScore": null, "overrideInEffect": false, "provisionalScore": null, "scoreIsFinal": false, "scoreMax": 100, "state": "failed", "workerStatus": null, "zeroEvidence": {}, "zeroReason": null}
resultsJson={"final_score": null, "harbor_errors": 0, "harbor_reward": null, "harbor_score": null, "harbor_status": "evaluation_error", "non_scored_subtype": "evaluation_error", "score_is_final": false, "score_percent": null, "scored_by": "playground-worker/harbor-lbg"}
countsTowardQuota=False
createdAt=2026-12-11T01:38:00+00:00 -> 北京时间 2026-12-11 09:38:00
updatedAt=2026-12-11T02:13:44+00:00 -> 北京时间 2026-12-11 10:13:44
分类依据: harbor_status=evaluation_error, non_scored_subtype=evaluation_error, scoreIsFinal=False -> evaluation_error（外层 score=0 但 scoreIsFinal=false，不记为 0 分）
execLog:
[Harbor Verifier Failure]
[verifier test-stdout]
STANDALONE_INGRESS {"kind": "standalone_submission_ingress", "candidate_roots": ["[internal-path]", "[internal-path]", "/app/outputs", "/workspace/outputs"], "valid_roots": ["[internal-path]", "[internal-path]", "/app/outputs", "/workspace/outputs"], "canonical_path": "/app/submission", "copied": true, "credential_values_omitted": [redacted]], "source_path": "[internal-path]", "submission_sha256": "ade5079aa3dd92073c57d010717b254ae2f1612d35ec35a9d28e2daa028e20ca", "files": 20}
Standalone evaluation failed: JudgeUnavailable

[verifier test-stderr]
[harbor] verifier return_code=1
[harbor] verifier timed_out=False
<!-- platform-verbatim-end -->
