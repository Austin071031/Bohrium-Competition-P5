# CHANGELOG

## v1.2.0 — 比较字段与判读收敛（第三次提交）

父版本 `v1.1.0-调用兜底`（attempt 154733，`evaluation_error`：平台侧 `JudgeUnavailable`，包已入站、从未被评测、未扣次数）。本版修三处，全部由「加载 v1.1.0 跑真实案例、逐条对评分维度考察内容」的独立审计定位。

### 1. 证据矩阵补比较字段与纳排理由（对应 O2、A2）

- 案例声明 `comparison_fields`（顶层或 `constraints`）时，每一行证据都带这些字段，并有 `comparison_fields_status` / `_missing` / `_declared`。
- Agent 在 `judgments/*.json` 给的值优先，**显式 `null` 也保留**（表示「这句没写该字段」），不被派生覆盖。
- 派生器**宁可留空也不猜**：`input-96-predict-336` 只取 336；`lower triangular`、`higher requirement` 不算方向；裸数字不算数据集；`than baselines` 不算基线。改前审计实测 118 行里 29 行带错误非空值，改后真实语料 108 行 **0 个错误非空值**（自测断言：每个非空值必须逐字出现在自己那条引文里）。
- `finalize.py` 改为逐字段透传，不再用固定键表重建证据行——之前 agent 写的比较字段会被静默丢弃。
- 新增 `screening_decisions`：逐来源 `include`/`exclude` + 所依据规则 + 理由 + 是否贡献了过闸门引文；`inclusion_reason` 改为逐行具体（来源、页、子问题、片段类型），不再是同一句常量。

### 2. 修掉立场判定的词面污染与离题兜底（对应 A2、C3）

- 线索词改为**词边界匹配**（`common.term_hits`）。根因：`NEG` 里的 `cast`（来自 *cast doubt*）命中了 `forecast`，时间序列语料里几乎每句都被判为有负向线索——改前自动证据 116 行里 78 行含 `forecast`，其中 37 条被误判 `challenges`。
- 删除「该子问题零命中就兜底塞一条中性证据」的旧逻辑；自动判读只保留有立场或有具体数值的句子。
- 要点扫描加**相关性闸门**，另加 junk 过滤（表行/公式行/页眉不进证据）。
- 结果：离题材料现在得到**空证据矩阵** + 每子问题证据缺口 + `undetermined_items` 单列，不再产出 `stance=challenges`、`confidence=medium` 的伪证据。

### 3. 汇总判断与三类失败分述（对应 O1、S2）

- 新增 `research_verdict`（`kind=overall_verdict`）：方向、来源数、证据数与四类立场计数、最强引文、适用范围与边界；方向为「不一致」时**两侧各引一条**，不只引支持侧。
- 子问题计数行标为 `kind=sub_question_summary`，不冒充结论。
- `uncertainty.undetermined_items`：`[{kind,item,reason}]`，四类（无证据子问题/来源不可读/引文被拒/字段不可得）。
- `run_status.status_breakdown`：`material_missing` / `undetermined` / `run_failure` 三类分开陈述。
- `quality_metrics` 增 `unique_quotes`（同一引文服务多个子问题时不虚增）。

### 审计后追加修复（同一版本内）

- **Agent 给的比较值也要过同一道诚实闸门**：Agent 在 `judgments` 里写的比较字段，若其值（方向标签按其依据短语）没有逐字出现在该行引文里，一律置回 `null` 并记入 `comparison_fields_rejected`。改前一份真实产物有 30 个这类无依据值，改后 **0**。
- **方向标签可审计**：每个非空的派生值都记 `comparison_fields_basis`（它来自引文里的哪个短语）；方向是归一化标签（`reduced`→`lower`），依据短语必须逐字存在。自测断言改为「每个非空值或其依据短语必须逐字出现在本行引文里」。
- **确定性层不再被 Agent 的条数压掉**：合并只按 (来源, 引文, 子问题) 去重，不再因为 Agent 某子问题写了 ≥5 条就丢弃全部自动条目——上一版这条规则让一次真实产物的证据从 172 条掉到 63 条、材料级召回从 15/18 掉到 4/18。
- **运行期不写字节码**：`run.py`/`selftest.py` 设 `sys.dont_write_bytecode=True`，从包目录直接跑也不会生成 `scripts/__pycache__`，包体保持纯文本（审计曾因此把 6 个 `.pyc` 计入包体）。
- **被拒条目也写明排除理由**：`rejected_evidence[].exclusion_reason` = 闸门拒绝原因；证据矩阵内的 `exclusion_reason` 对已接纳行为 `null`（正确语义：它只在被排除时才有值）。
- **三类失败互斥**：`run_failure` 只在主产物未写出时非空。证据集为空是「材料/无法判断」的结果，不再记成运行失败（管线本身已成功并写出产物），改记入 `undetermined`。默认路径与 Harbor 约定逐字一致：`/input`、`/app/work`、`/app/output`（可用 `--input/--work/--output` 或环境变量覆盖）。
- **文档校正**：`SKILL.md` 对自测夹具的描述改为与代码一致的「六组夹具 + 一次确定性复跑」。
- **独立示例输出**：新增 `examples/minimal/expected_output.md`，用一次真实运行的真实节选说明接口形状，首行即写明「示例，不是正式案例结果」，不冒充正式结果。
- **依赖表述修正**：核心管线仅标准库；PDF 首选外部 `pdftotext`，缺失时回退可选 `pypdf`——README 不再写「仅标准库」而回避 pypdf。

### 自测与包体

- `selftest.py`：**PASS 61/61**，新增「比较字段」夹具（含非空值必须逐字出现在引文里的断言）与两条离题/空检索夹具（无词面重叠、词面重叠但语义空洞），并把一处恒真的空断言换成真断言。
- 包体：20 个 UTF-8 文本文件、约 207KB、无符号链接、无二进制、不夹带预制 `result.json`；从包目录直接运行也不产生 `__pycache__`。

### 未纳入本版（如实记录）

- B1/B3（包内对照臂）、D3（创新边界与价值）、S6（`GITHUB_URL.txt`）：前两项按题面「白板是对照结果，不是参赛者答案」由平台生成对照，包内只有可用于对照的指标；S6 因不领 GitHub 附加分而有意留空。比较字段的空缺率仍高（严格派生只填句子明确给出的值），提升依赖 Agent 判读时补全。

## v1.1.0 — 调用兜底（第二次提交）

父版 `v1.0.0-证据回链`（153835 `evaluation_error`）。只改 `SKILL.md`/`README.md` 第一条命令的兜底链：`/skills/weekly-skill` → `/app/submission` → 脚本自身目录，三者都缺即显式退出 2。父版在 `/skills` 缺失且交互执行时 `$(dirname "$0")` 解析成 cwd，导致 `scripts/run.py` 找不到、一条 `result.json` 都不写。`scripts/*.py` 与父版逐字节相同。

## v1.0.0 — 证据回链骨架（第一次提交）

首次提交，把实际效果（40）、使用增益（25）、可靠体验（10）的考察内容做成主产物字段：一条命令 `prepare → adjudicate → gate → finalize`；十个方面子问题恒全量实例化；逐来源检索式与停止条件；工具调用账；逐字引文 + 页/行定位的证据矩阵；冲突两侧并列；每条结论带 `evidence_ids`；四类依据的研究空缺；fail-closed 引文/定位闸门；契约透传；任何情况都仍写出 `result.json`。详见 `SUBMISSION.md` 与 `references/`。
