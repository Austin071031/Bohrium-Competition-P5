# SUBMISSION — 科研选题与创新性评估 Skill

- 赛道：深度研究与文献综述
- 题目：科研选题与创新性评估（挑战 ID `challenge-041f89c5`）
- 提交版本：`v1.0.0-选题评估`
- 父版本：无（本题首次提交，版本表此前为空）
- 本次覆盖维度：实际效果（40）、使用增益（25）、创新增益（15）、可靠体验（10）、生态贡献（10）
- 作品位置：本目录（提交包根）。入口 `SKILL.md`；运行入口 `scripts/run.py`；自查 `scripts/selftest.py`
- 作品链接：见包根 `GITHUB_URL.txt`

## 好任务

科研人员在立项、投稿和项目申报之前，要先回答四个连在一起的问题：这个问题该怎么表述才可检验、别人已经做到哪一步、自己的增量究竟在哪里、以现有数据和条件能不能做成。这四件事在真实工作里是同一份判断的四个侧面，任何一面含糊，后面的实验设计、经费申请和论文写作都会返工。现成 Agent 在这件事上的典型失败是：给一段四平八稳的综述式答复，把「检索不到」说成「尚无人研究」，把方法上的旧方案当成新方法，把应用场景迁移说成理论创新，可行性只给一句「技术路线可行」。

题面把判据写得很硬：研究问题要拆成可检验的表述，创新点要与最近工作**逐条**划清边界，可行性结论的每个前提**要么有来源、要么被明确标为假设**，并且每条判断都要能回到具体文献位置。这道题的价值在于：把「看起来像结论、其实取决于口径与证据」的选题判断，做成每条都带原文定位、可被独立复算的产物，而不是一段读起来完整、无法支撑决策的文字。

## 好作品

一条命令跑完 `prepare → adjudicate → gate → finalize`，把研究设想与本机材料做成**四项交付**。管线内 **0 次模型调用**、**不联网**，真实 9 篇全文约 5 秒出产物。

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

**四项交付与对应考察内容**

| 交付（题面点名） | 对应考察内容 | 关键字段 |
| --- | --- | --- |
| 问题定义 | 研究问题是否被拆成可检验的表述 | `problem_definition.problem_statement` / `object` / `key_variables` / `comparison_baseline` / `expected_conclusion` / `falsification_condition` / `statements[]` |
| 已有工作比较 | 按任务/方法/数据/评价/结论比较，标出不可直接比较的原因 | `prior_work.comparison_matrix[]`（`task`/`method`/`metric`/`value`/`relation`/`quote`/`page`/`line`） |
| 创新点识别 | 区分方法/数据/场景/结论创新，判定是否已被覆盖 | `novelty.increment_ledger[]`（`innovation_type`/`covered_by_prior_work`/`coverage_basis`/`evidence_ids`） |
| 可行性判断 | 前提是否有来源或标为假设，输出带条件结论与风险 | `feasibility.premises[]`（`supported`/`basis`）、`risk_statements[]`、`conditional_conclusion`（`feasible`/`conditional`/`undetermined`） |

四项同时写在顶层键（`problem_definition` / `prior_work_comparison` / `novelty` / `feasibility`）与 `topic_assessment`，`topic_assessment.all_present` 汇总四项是否都为 `reported`。

**关键流程**

1. **prepare** — schema 无关读入案例信封；PDF 走「阅读顺序 → layout 表格 → pypdf」三路阶梯，每级写工具账；折行重新拼段后切句，产出带页/行定位的片段；研究设想恒拆成**十方面**子问题并标注依赖；内容级检索去重 + 停止条件；候选三层（词面候选 / 来源要点扫描 / 覆盖率回填），过相关性闸门与 junk 过滤。
2. **adjudicate** — 确定性判读先铺底；Agent 按模板写 `judgments/<SQn>.json`（含可选四交付块），并逐来源通读补头条主张。合并只按（来源, 引文, 子问题）去重，Agent 条目不被覆盖。
3. **gate** — fail-closed：引文须逐字存在于命名来源、须落在记录的页上、来源必须可引用；唯一可修复则修复留痕，否则拒绝。
4. **finalize** — 契约透传，装配四项交付与六类要点、`research_verdict`、`screening_decisions`、`uncertainty.undetermined_items`、`run_status.status_breakdown`。

**三处方法要点（每处都能被独立复核）**

1. **十方面恒全量实例化**。`proposal`/`screening` 固定为前置（SQ1/SQ2），排序只决定编号，不决定取舍——被判分的可检验性、已有工作、创新点、可行性、冲突、边界、空白分支不会被线索词数量丢掉。
2. **四交付只从过闸门证据装配，缺来源就留空**。`problem_definition` 的对照基线、`comparison_matrix` 的 task/method/metric/value、`feasibility` 的前提，材料该句没写就写 `null` 或 `assumption_unverified`，不为了让格子好看去编。`conditional_conclusion.verdict=conditional` 时点名未证实的前提。
3. **创新点逐条判定覆盖**。每条增量按方法/数据/场景/结论归类并给 `covered_by_prior_work` 与 `coverage_basis`（据材料自述的 prior-work 句），「我们是第一个」被已有工作逐条校对。

**适用与限制**：只处理本机材料；不做单篇逐句精读、不做全文翻译、不重跑论文实验。材料缺失、无法判断、运行失败在 `run_status.status_breakdown` 里分三类陈述；任何情况都仍写出 `result.json`。依赖：核心管线仅标准库；PDF 首选外部 `pdftotext`（poppler-utils），缺失时回退可选 `pypdf`。

## 好效果

### 自查与复现（真实退出码）

| 检查 | 命令 | 结果 |
| --- | --- | --- |
| 技能自查 | `python3 "$SKILL/scripts/selftest.py"` | **PASS 61/61**，退出码 **0**（正常 / 比较字段 / 两条离题·空检索 / 损坏 PDF / 损坏判读 / 伪造引文 / metadata-only / 确定性重跑） |
| 真实 9 篇全文 + 1 份元数据 | `python3 "$SKILL/scripts/run.py" --input … --work … --output …` | 退出码 **0**，约 5 秒，`status=success`，六类要点 6/6，引文/定位真实性 **1.0**，四项交付 `all_present=true` |
| 最小示例 | `python3 "$SKILL/scripts/run.py" --input examples/minimal …` | 退出码 **0**，`status=success`，四项交付齐全；`examples/minimal/expected_output.md` 明确标注为示例 |
| 全 PDF 不可读 / 离题材料 | 同上 | 退出码 **0**，`status=partial`，证据矩阵为空、逐子问题写证据缺口，无 metadata 片段进入证据 |
| 包体 | — | 全部 UTF-8 文本、无符号链接、无二进制、不夹带预制 `result.json`；从包目录直接运行不产生 `__pycache__` |

### 与基础 Agent 的真实 A/B（本机真实材料，**不进提交包**）

9 篇真实公开全文（Informer / Autoformer / FEDformer / DLinear / PatchTST / TimesNet / N-BEATS / N-HiTS / ETSformer）+ 真实元数据，两条臂输入 12 文件**逐字节相同**（sha256 校验，`_ab-topic/base/input.sha256` 与 `skill/input.sha256`）。基础臂只给输入、明确禁止查找任何 skill；技能臂按 Skill 全流程跑并把 `/input`、`/app/work`、`/app/output` 映射到本机。金标准由独立构建、只读真实材料与平台评分维度考察内容（`_ab-topic/gold/rubric_gold_all5.json`、`gold_standard.json`）。

| 指标 | 基础臂 | 技能臂 | 判据 |
| --- | --- | --- | --- |
| 报出条目数 | 31 | 139 | — |
| 五维度考察内容行为覆盖（recall） | 0.3125 | **1.0000** | 不低于基础臂，且覆盖各维度全部考察项 |
| 材料级金标准召回 | 0.1333 | **0.3333** | 不低于基础臂 |
| precision（引文逐字核验为真） | 0.8387 | **1.0000** | 不低于基础臂 |
| quote veracity | 0.8387 | **1.0000** | 必须为 1.0 |
| locator veracity | 0.8387 | **1.0000** | 必须为 1.0 |

| 维度 | 分值 | 行为覆盖 基础 → 技能 |
| --- | --- | --- |
| 实际效果 | 40 | 0.50 → **1.00** |
| 使用增益 | 25 | 0.00 → **1.00** |
| 创新增益 | 15 | 0.33 → **1.00** |
| 可靠体验 | 10 | 0.00 → **1.00** |
| 生态贡献 | 10 | 0.67 → **1.00** |

打分脚本 `_ab-topic/score_topic_ab.py` 只读两条臂真实写出的产物 + 独立金标准 + 真实材料，退出码 **0**，全部闸门通过；完整 verdict 见 `_ab-topic/out/verdict.json`。

**说明**：题面写明白板/对照由平台生成、文字自述不能替代实际运行证据，因此上表是**本地对照记录**，不作为包内证明，也不作为平台得分。本地 A/B 通过是必要不充分：它证明机制生效，不证明平台会给分。本包不声称已完成包内对照。

### 仍未纳入本版（如实记录，不当作已完成）

- **包内对照臂产物**：包内只有本技能自身的产物，增益的「可验证性」依赖平台对照与提交说明里的记录。
- **三个固定案例**：平台隐藏案例拿不到，也未拉取；本地只用真实公开材料，未放进包。
- **创新边界量化**：四交付、十方面拆解、覆盖判定在代码与产物里可观察，但没有相对商业工具或已有综述的边界定量。
- **材料级召回**：技能臂在 15 条材料级金标准里逐字命中 5 条，仍有提升空间（严格派生只填句子明确给出的值）。

## 版本与提交记录

| Attempt ID | 状态 | 得分 | 覆盖维度 | 一句话方向 |
| --- | --- | --- | --- | --- |
| 161976 | evaluation_error（`harbor_status: evaluation_error`，`JudgeUnavailable`；不算已出分） | 无（外层 `score: 0` 不是 0 分） | 实际效果 40 / 使用增益 25 / 创新增益 15 / 可靠体验 10 / 生态贡献 10 | v1.0.0 四项选题交付：可检验问题定义 + 任务/方法/数据/评价/结论比较矩阵 + 创新点增量台账（逐条覆盖判定）+ 带条件可行性判断（前提有来源或标假设）；十方面恒全量拆解；fail-closed 闸门；selftest PASS 61/61 |

### 提交记录（北京时间 2026-12-14 17:39 提交，2026-12-15 00:43 更新）

- 命令：`playground submit --challenge-id challenge-041f89c5 --bundle playground-arm-v1.0.0.zip --raw-messages native_trace.jsonl --model deepseek-v4.1-flash-1017 --harness "DeepSeek Harness"`
- 查分命令：`playground status --attempt-id 161976 --json`（北京时间 2026-12-17 15:25 复核，只查一次；`status: pending_review`、`harbor_status: evaluation_error`、`non_scored_subtype: evaluation_error`、`scoreIsFinal: false`、`state: failed`，分类与得分不变：evaluation_error，得分无，外层 `score: 0` 不是 0 分）
- attempt_id：`161976`；attempt_url：https://play.bohrium.com/#challenge/challenge-041f89c5
- 包：`bundle_sha256 d29b43ae700fe4f721df92b6e91821b39daf33998d2ee448e113831f9f461b59`，`bytes 1355045`，`entries 35`
- 轨迹：`native_trace_sha256 26967e08f2b30ce70a7359574bec2205a420a0855ae97fecf3e845541c35513b`，`bytes 1200153`，380 个可用事件
- 额度：`contest_upload_quota used=1 / limit=5`（本账号本题第一次提交）
- 提交分支：`cursor/research-topic-novelty-5db4`（`main` 为保护分支，按仓库约定走特性分支）

<!-- platform-verbatim attempt=161976 -->
```json
{
  "execLog": "[Harbor Verifier Failure]\n[verifier test-stdout]\nSTANDALONE_INGRESS {\"kind\": \"standalone_submission_ingress\", \"candidate_roots\": [\"[internal-path]\", \"[internal-path]\", \"/app/outputs\", \"/workspace/outputs\"], \"valid_roots\": [\"/app/submission\", \"[internal-path]\", \"/app/outputs\", \"/workspace/outputs\"], \"canonical_path\": \"/app/submission\", \"copied\": false, \"credential_values_omitted\": [redacted]], \"submission_sha256\": \"ed7b49ed3744187d2855ae9ecbea75ac509a20fea42a54deb171fa12cc5019d1\", \"files\": 21}\nStandalone evaluation failed: JudgeUnavailable\n\n[verifier test-stderr]\n[harbor] verifier return_code=1\n[harbor] verifier timed_out=False",
  "execStatus": "failed",
  "id": 161976,
  "resultsJson": {
    "final_score": null,
    "harbor_errors": 0,
    "harbor_reward": null,
    "harbor_score": null,
    "harbor_status": "evaluation_error",
    "non_scored_subtype": "evaluation_error",
    "score_is_final": false,
    "score_percent": null,
    "scored_by": "playground-worker/harbor-lbg"
  },
  "score": 0,
  "scoringState": {
    "actionNeeded": null,
    "displayScore": null,
    "overrideInEffect": false,
    "provisionalScore": null,
    "scoreIsFinal": false,
    "scoreMax": 100,
    "state": "failed",
    "workerStatus": null,
    "zeroEvidence": {},
    "zeroReason": null
  },
  "status": "pending_review",
  "createdAt": "2026-12-14T09:39:15+00:00",
  "updatedAt": "2026-12-14T16:43:20+00:00"
}
```
<!-- /platform-verbatim attempt=161976 -->

注：入站 `copied: false`，但 `files: 21` 与包内 `outputs/` 文件数一致；失败发生在判官启动阶段（`JudgeUnavailable`），不是包结构被拒。本题此前同类失败也记录为平台侧判官不可用，不改包内容重交。

