# CHANGELOG

## v1.0.0 — 四项选题交付（第一次提交，本题首次）

本题 `challenge-041f89c5`（科研选题与创新性评估）的首次提交。核心确定性管线（材料提取 + 页/行定位、十方面拆解、内容级检索去重、fail-closed 引文/定位闸门、契约透传、任何情况都写出 `result.json`）复用同一赛道已验证的实现；本版把评分维度摘要逐条落成题目四个交付并接上主产物字段。

### 1. 四项交付接上主产物（对应实际效果 40：任务完成度）

题面要求「四项交付（问题定义、已有工作比较、创新点识别、可行性判断）齐全且相互一致」。新增 `finalize.build_topic_assessment`，从**过闸门的证据**装配四个交付，并同时写入顶层键（`problem_definition` / `prior_work_comparison` / `novelty` / `feasibility`）与 `topic_assessment`：

- `problem_definition`：研究对象、关键变量、比较基线、预期结论、可证伪条件 + 逐条 `statements`（带 `evidence_ids`）；无证据时 `status=no_evidence`，不填占位。
- `prior_work`：`comparison_matrix` 每行 task / method / metric / value / relation（`prior_work_reference` / `reported_comparison` / `context`）。
- `novelty`：`increment_ledger` 每条 `innovation_type`（method / data / scenario / conclusion / unclassified）+ `covered_by_prior_work` + `coverage_basis`。
- `feasibility`：`premises` 逐条 `supported` + `basis`（`material_stated` / `assumption_unverified`）、`risk_statements`、`conditional_conclusion`（`feasible` / `conditional` / `undetermined`）。
- `topic_assessment.all_present` 汇总四项是否都为 `reported`。

### 2. 拆解面向选题评估重写（对应创新增益 15：方法改进）

`plan.ASPECTS` 从时序/趋势题改成选题评估十方面（`proposal` / `screening` / `testability` / `prior_work` / `comparability` / `novelty` / `feasibility` / `conflict` / `boundary` / `gap`），`proposal`/`screening` 固定为前置（SQ1/SQ2）。十个方面恒全部实例化，排序只决定编号，不决定取舍，所以被判分的新颖性、可行性、冲突、空白分支不会被排序丢掉。

### 3. 判读模板与合并补四个选题块（对应可靠体验 10：异常处理）

`templates/judgment_template.json` 与 `run.py` 内生成模板都加入四个可选块；`adjudicate.load_agent_judgments` 解析后经 `agent.topic` 传入 `finalize`，Agent 给的值优先、自动装配补空缺。判读文件缺失或损坏时四交付退化为 `no_evidence` 并如实写明，而不是缺键。

### 4. 契约别名覆盖四项交付名（对应实际效果 40：完整性）

`finalize.CONTRACT_ALIASES` 增加 `problem_definition` / `prior_work(_comparison)` / `novelty` / `feasibility` / `topic_assessment` 的多种写法，使案例只要在 `output_contract` 里点了这些名字都能映射到对应 section；映射不到仍写 `{"draft": true, "status": "unavailable", ...}`，不编造、不留 FILL。

### 自测与 A/B

- `selftest.py`：**PASS 61/61**（正常 / 比较字段 / 两条离题·空检索 / 损坏 PDF / 损坏判读 / 伪造引文 / metadata-only / 确定性）。
- 真实 A/B（本机 9 篇公开全文，两条臂输入逐字节相同）：技能臂 quote/locator veracity **1.0**、五维度考察内容行为覆盖 **1.0**、recall 与 precision 均不低于基础臂；见 `SUBMISSION.md` 与 `_ab-topic/out/verdict.json`。

### 未纳入本版（如实记录）

- 平台 3 个隐藏案例拿不到，未拉取、未放进包；本地 A/B 只用真实公开材料，不进提交包。
- 比较字段的空缺率仍偏高（严格派生只填句子明确给出的值），提升依赖 Agent 判读时补全。
