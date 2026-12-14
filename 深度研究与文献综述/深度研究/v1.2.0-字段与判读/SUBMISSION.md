# SUBMISSION — 深度研究与文献证据综合 Skill

- 赛道：深度研究与文献综述
- 题目：深度研究（挑战 ID `agent-f8fb8bda`）
- 提交版本：`v1.2.0-字段与判读`
- 父版本：`v1.1.0-调用兜底`（attempt 154733，`evaluation_error`：平台侧 `JudgeUnavailable`，包已入站 20 文件、从未被评测、未扣次数）
- 本次覆盖维度：实际效果（40）、使用增益（25）、可靠体验（10）
- 作品位置：本目录（提交包根）。入口 `SKILL.md`；运行入口 `scripts/run.py`；自查 `scripts/selftest.py`

## 好任务

科研人员交给 Agent 的往往不是一个能一次答完的问题，而是一段需要多步推进的研究任务：先把问题拆成能分别检索的子问题，再安排查什么、按什么顺序查，接着调用检索、解析、计算等工具取回材料，最后把材料组织成有依据、有边界的结论。现成 Agent 在这条链路上的常见毛病是：拆解停在表层、检索计划没有依赖关系、工具调用不留记录、证据表与正文脱节、遇到冲突结论直接取一方、研究空白写成套话。

这道题要的正是把这条链路做成可运行、可复核、可复跑的最小成果。判断做没做对不看回答多长、调用多少工具，而看三件事：问题被拆成哪些可独立检索的子问题、每条结论能否回链到具体文献段落、整条路径能否被他人按记录复跑。题面明确：文字自述不能替代实际运行证据。

## 好作品

一条命令跑完 `prepare → adjudicate → gate → finalize`，把研究问题与本机材料做成结构化研究产物。管线内 **0 次模型调用**、**不联网**，真实 9 篇全文约 4 秒出产物。

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL=/app/submission
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" 2>/dev/null && pwd)"
[ -f "$SKILL/scripts/run.py" ] || { echo "skill not found" >&2; exit 2; }
python3 "$SKILL/scripts/run.py"
```

路径可显式映射：`--input <输入> --work <工作> --output <输出>`；`--stage prepare|finalize` 可分步。

**输入**：`/input/case.json`（字段名不固定，支持别名/camelCase/嵌套）、`/input/task.md`、`/input/**` 材料（PDF 全文、文本、元数据 JSON）。
**输出**：`/app/output/result.json`（题面 `output_contract` 的每个键 + `case_id`）、`evidence_matrix.csv`、`run_report.md`。

**关键流程**

1. **prepare** — schema 无关读入；PDF 走「阅读顺序 → layout 表格 → pypdf」三路阶梯，每级写工具账；折行重新拼段后切句，产出带页/行定位的片段；问题恒拆成十个方面子问题并标注依赖；内容级检索去重 + 停止条件；候选三层（词面候选 / 来源要点扫描 / 覆盖率回填），并过相关性闸门与 junk 过滤。
2. **adjudicate** — 确定性判读先铺底；Agent 按模板写 `judgments/<SQn>.json`，并逐来源通读补头条主张与基准数值。合并**只按（来源, 引文, 子问题）去重**，不会因为 Agent 写得少或多而丢掉确定性覆盖。
3. **gate** — fail-closed：引文须逐字存在于命名来源，且须落在记录的页上；唯一可修复则修复留痕，否则拒绝。
4. **finalize** — 契约透传，并写六类要点、`research_verdict`、`screening_decisions`、`comparison_fields`、`uncertainty.undetermined_items`、`run_status.status_breakdown`。

**证据矩阵（交付要求 O2）**：每行给出文献来源、定位（页+行）、逐字引文、逐行 `inclusion_reason`（来源/页/子问题/片段类型/来源方）、`exclusion_reason`（已接纳行为 null；被拒条目在 `rejected_evidence` 里带原因），以及案例声明的 `comparison_fields`（dataset/horizon/metric/reported_value/baseline/direction）。比较字段的取值规则：Agent 给的值优先（含显式 `null`）；否则从句子**保守**派生，宁可留空也不猜；Agent 给的值若其值或依据短语不在该行引文里，一律置回 `null` 并记 `comparison_fields_rejected`。`screening_decisions` 逐来源给 include/exclude + 规则 + 理由。

**适用与限制**：只处理本机材料；不做单篇逐句精读、全文翻译、写作润色、重跑论文实验。材料缺失、无法判断、运行失败在 `run_status.status_breakdown` 里分三类陈述；任何情况都仍写出 `result.json`。依赖：核心管线仅标准库；PDF 首选外部 `pdftotext`（poppler-utils），缺失时回退可选 `pypdf`。

## 好效果

### 自查与复现（真实退出码）

| 检查 | 命令 | 结果 |
| --- | --- | --- |
| 技能自查 | `python3 "$SKILL/scripts/selftest.py"` | **PASS 61/61**，退出码 **0**（正常 / 比较字段 / 两条离题·空检索 / 损坏 PDF / 损坏判读 / 伪造引文 / 确定性） |
| 真实 9 篇全文 | `python3 "$SKILL/scripts/run.py" --input … --work … --output …` | 退出码 **0**，约 4 秒，`status=success`，六类要点 6/6，引文/定位真实性 1.0 |
| 离题材料 | 同上，材料换为离题文本 + 损坏 PDF | 退出码 **0**，`status=partial`，**证据矩阵为空**，10/10 子问题写证据缺口，`undetermined_items` 11 条 |
| 调用兜底 | `/skills` 缺失、只有 `/app/submission`、`cwd=/` | 三种情况均解析正确并写出 `result.json`；三者都缺则显式退出 2 |
| 包体 | — | 20 个 UTF-8 文本文件、无符号链接、无二进制、不夹带预制 `result.json`；从包目录直接运行也不产生 `__pycache__` |

### 与基础 Agent 的真实 A/B（本机真实材料，示例，不进提交包）

9 篇真实公开全文 + 真实元数据，两条臂输入 12/12 sha256 逐字节相同；基础臂只给输入、禁止查找任何 skill；技能臂按 Skill 全流程跑（含逐来源通读）。金标准由独立 sub-agent 只读真实 PDF 构建（18 条，18/18 逐字通过），材料级召回另由**盲判**独立 sub-agent 完成。`score_ab.py` 退出码 **0**，`verdict.json` `pass=true`。

| 指标 | 基础臂 | 技能臂 |
| --- | --- | --- |
| recall（按题面三维度考察内容） | 0.25 / 0.00 / 0.00 | **1.00 / 1.00 / 1.00** |
| precision（报出条目引文可逐字核实） | 0.9661 | **1.0000** |
| quote / locator veracity | 0.9661 | **1.0000** |
| facet coverage（三维度字段/行为） | 0.6154 / 0.1111 / 0.2727 | **1.00 / 1.00 / 1.00** |
| 材料级发现召回（盲判，18 条） | 8/18 | **9/18** |
| 证据行 / 去重引文 | 59 / — | 172 / 136 |
| run_status | `complete_with_declared_partial_coverage` | `success` |

技能臂：`evidence accepted/rejected=172/0`、`conflicts=12`、`research_gaps=12`、`source_coverage=1.0`、`sub_question_coverage=1.0`、`back_link_rate=1.0`、9/9 论文进证据矩阵、`unique_quotes=136`；**0 个无依据的比较字段值**（每个非空值或其依据短语都逐字出现在本行引文里）。

### 这一版由审计驱动改了什么（失败样本，不是自述）

1. v1.1.0 的 108 行证据里，比较字段 `dataset/horizon/metric/reported_value/baseline/direction` **0 行**有值；`finalize.py` 还用固定键表重建证据行，Agent 写了的字段会被静默丢弃。→ 改为逐字段透传 + 保守派生 + Agent 值校验。
2. 自动判读的立场标签被 `NEG` 里的 `cast` 污染——它命中了 `forecast`。改前自动证据 116 行中 78 行含 `forecast`、37 条被误判 `challenges`。→ 线索词改词边界匹配。
3. 离题材料会产出 `stance=challenges`、`confidence=medium` 的伪证据（3 条）。→ 删掉零命中兜底、加相关性闸门与 junk 过滤，现在证据矩阵为空。
4. Agent 某子问题写满 ≥5 条就丢弃全部自动条目，使一次真实产物从 172 条掉到 63 条、材料级召回从 15/18 掉到 4/18。→ 改为只按（来源, 引文, 子问题）去重。
5. 汇总判断缺失、`无法判断` 未单列。→ 新增 `research_verdict`（方向不一致时两侧各引一条）与 `sub_question_summary` 标签、`undetermined_items`、`status_breakdown`。

### 仍未纳入本版（如实记录，不当作已完成）

- **B1/B3（包内对照臂）**：包内只有可用于对照的指标，没有对照产物。题面写明「白板是对照结果，不是参赛者答案」，对照由平台生成，但考察内容要求「证明」，本包给不出包内证明。
- **D3（创新边界与价值）**：闸门与编排能力在代码里可观察，但没有相对已有方案的边界量化。
- **S6 `GITHUB_URL.txt`**：本包未放（不领 GitHub 附加分，仓库保持私有）。
- **比较字段fill 率**：严格派生只填句子明确给出的值，真实产物 172 行中 dataset 0–14 行、horizon 9、metric 38、reported_value 30、baseline 14、direction 11；其余为显式 `null`。提升依赖 Agent 判读时按句补全，不靠猜。

## 版本与提交记录

| Attempt ID | 状态 | 得分 | 覆盖维度 | A/B verdict | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| 155061 | evaluation_error | evaluation_error | 实际效果 40 / 使用增益 25 / 可靠体验 10 | `_ab-real/out/verdict.json`：`pass=true`，`score_ab.py` 退出码 0；题面考察内容 recall 1.00 vs 0.10、盲判材料级召回 9/18 vs 8/18 | 比较字段与判读收敛：透传 + 保守派生 + Agent 值校验、词边界立场判定、删离题兜底、汇总判断与三类失败分述 |

<!-- platform-verbatim attempt=155061 -->
[Harbor Verifier Failure]
[verifier test-stdout]
STANDALONE_INGRESS {"kind": "standalone_submission_ingress", "candidate_roots": ["[internal-path]", "[internal-path]", "/app/outputs", "/workspace/outputs"], "valid_roots": ["[internal-path]", "[internal-path]", "/app/outputs", "/workspace/outputs"], "canonical_path": "/app/submission", "copied": true, "credential_values_omitted": [redacted]], "source_path": "[internal-path]", "submission_sha256": "c008bf9b5b5763c8c6ab77ea4b28e9e66e9df1e36fc465a937e9dd58b107554f", "files": 21}
Standalone evaluation failed: JudgeUnavailable

[verifier test-stderr]
[harbor] verifier return_code=1
[harbor] verifier timed_out=False
<!-- platform-verbatim-end -->
