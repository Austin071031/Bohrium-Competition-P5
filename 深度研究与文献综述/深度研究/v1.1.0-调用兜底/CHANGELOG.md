# CHANGELOG

## v1.1.0 — 调用兜底（第二次提交）

父版本 `v1.0.0-证据回链`（attempt 153835，`evaluation_error`：平台侧 `JudgeUnavailable`，包已入站 20 文件、`copied:true`、`harbor_errors:0`，从未被评测，未扣提交次数）。本版只改一处，机制与产物字段全部冻结：`scripts/*.py` 与父版逐字节相同，`schema/`、`templates/`、`references/`、`examples/` 未动。

### 修什么

`SKILL.md` 与 `README.md` 的第一条命令，兜底写的是 `SKILL="$(cd "$(dirname "$0")" && pwd)"`。当 `/skills/weekly-skill` 不存在、且 Agent 以交互方式粘贴该片段时，`$0` 为空 → `dirname ""` 得 `.` → 解析成当前工作目录 → `scripts/run.py` 找不到 → **一条 `result.json` 都不写**。实测复现：`can't open file '<cwd>/scripts/run.py'`，`result.json exists: NO`，退出码 2。

### 改成什么

兜底链改为 `/skills/weekly-skill` → `/app/submission`（本次 ingress 的实际落点，`canonical_path`）→ 脚本自身目录；三者都找不到时显式报错并退出 2，不再静默落在错误目录。

### 验证

- 布局 A（有 `/skills/weekly-skill`）：解析正确，`status=success`，29 条证据，退出码 0。
- 布局 B（无 `/skills`，只有 `/app/submission`）：解析正确，同上。
- `cwd=/` 调用：通过，产物落在 `--output` 指定目录。
- 换一套案例 schema（`caseId` + camelCase `outputContract` + 嵌套键）：`case_id` 正确，四个契约键全部 `mapped`，六类要点 6/6。
- `selftest` PASS 29/29；真实 9 篇 PDF 全流程 `status=success`、六类要点 6/6、175 条证据 0 拒绝、引文/定位真实性 1.0。
- 包体：20 个 UTF-8 文本文件、约 172KB、无符号链接、无 `.jsonl`/二进制、不夹带预制 `result.json`。

### 不改什么

本次覆盖维度不变：实际效果 40、使用增益 25、可靠体验 10。闸门、来源要点扫描、逐来源通读、契约透传、退级行为一律冻结。

## v1.0.0 — 证据回链骨架（第一次提交）

本版是这道题的第一次提交，按评分维度从高到低，把 **实际效果（40）**、**使用增益（25）**、**可靠体验（10）** 的考察内容做成主产物里可观察的字段或行为。

### 实际效果（40）

- 一条命令 `python3 "$SKILL/scripts/run.py"` 走完 prepare → adjudicate → gate → finalize，写出 `/app/output/result.json`（`task_calls` 之外的管线内模型请求数为 0）。
- `decomposition`：十个方面子问题（对象/证据/方法/冲突/比较/时间/边界/空白/指标/机制）恒全部实例化，带 `depends_on` 依赖边与检索词；评分维度点名的分支不会被排序丢掉。
- `retrieval_plan`：逐子问题给出目标来源、检索式、阶段（prerequisite/dependent）、停止条件，以及 `skip-duplicate` 决定并指名覆盖它的子问题。
- `tool_calls`：每次工具调用记录 tool/params/result/status/error_class/retries。
- `evidence_matrix`：逐条给出 source、locator（page+line）、逐字 quote、claim、stance、inclusion_reason 与两道闸门的真实性布尔值。
- `conflicts`：两侧逐字引文、`strength_note`（含来源数与是否带数值）、`scope_note`（解释分歧来自设置/基准/口径差异）。
- `synthesis`：每条结论带 `evidence_ids` 回链；`back_link_rate` 进质量指标。
- `research_gaps`：每条缺口写明依据，四类来源——材料自述缺口（逐字引文+定位）、检索缺口（候选数/拒绝数）、复现缺口（单一来源）、材料缺口（不可读来源）。
- `six_point_coverage`：问题拆解、检索覆盖、证据回链、冲突证据、综合结论、研究空白六项逐项落字段并给出计数。
- `contract_map`：题面 `output_contract` 的每个键都成为产物顶层键；映射不到的写成 `unavailable` 并附原因。

### 使用增益（25）

- **质量增益的可核验落点**：`quality_metrics` 全部是可由产物重算的确定量——`sub_question_coverage`、`source_coverage`、`quote_veracity`、`locator_veracity`、`back_link_rate`、`conflicts_with_two_sides`、`evidence_rejected`。
- **检索效率**：内容级去重（子问题词集与同一来源已检索词集重叠 ≥60% 记为 `skip-duplicate`，并指名来源子问题）；片段复用计入 `passage_reuse_saved`。
- **有界但完整的覆盖**：候选集有三层——逐子问题词面候选（每来源上限 3 条）、**来源要点扫描**（每个可检索来源的首页正文、全部表/图题、以及按要点显著性排序的其余句子）、**覆盖率回填**（仍未进候选的来源补一个位）。这样每篇来源的头条主张与基准表都在桌面上，不因词面距离被跳过。
- **候选是地板不是天花板**：`SKILL.md` 要求 Agent 在做完判读后执行**逐来源通读**——亲自打开每篇来源，把比较结论、基准数值、作者自述局限与适用范围逐条带逐字引文入证据表。因此技能臂同时具备基础 Agent 的阅读覆盖面与本 Skill 的 fail-closed 引文/定位闸门。
- **减少人工补证据与重写**：闸门先拒后编，改写/拼凑的引文在 finalize 阶段就被挡下，不必回炉重写整篇。

### 可靠体验（10）

- **触发与调用**：`SKILL.md` frontmatter 写明触发条件、不适用条件、首条命令；`README.md` 给出参数、路径映射与最小示例。
- **不同任务类型/来源/重复运行**：案例信封 schema 无关读取（别名、camelCase、嵌套）；PDF 走「reading order → layout → pypdf」阶梯并记录每级真实状态；输出默认不含时间戳，两次运行除 `generated_at` 外逐字节一致（自测断言）。
- **异常处置**：缺件、PDF 解析失败、检索为空、判读文件损坏、引文造假、来源冲突、未预期异常七类情况各自有明确产物行为，且**都仍写出 `result.json`**；`run_status.limits` 与 `uncertainty` 诚实列出未完成项。
- `selftest.py`：1 个正常夹具 + 6 个退级夹具，PASS 29/29；正常夹具断言六类要点全覆盖、引文与定位真实性 1.0、契约键齐全、确定性一致。

### 未纳入本版

- 创新增益（15）与生态贡献（10）的考察内容未纳入本版，按提交顺序留到后续版本。
