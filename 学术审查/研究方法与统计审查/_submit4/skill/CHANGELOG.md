# 变更记录

## v4.0.0-引证论证（本版）

父版 `v3.0.0-推断对账`（attempt 151524，82.00 分，rank 10/34）。本版的每一处改动都由一次**真实 agent 运行**驱动：在同一份此前从未用过的稿件上，让未加载技能的 agent 与加载本技能的 agent 各自跑出产物，再用一份在跑任何工具之前就写好的金标准打分。基线 15/18、6 处误报；技能 18/18、1 处误报，六个审查类别全部落到 finding。

### 新增

- **引证完整性**（`citation_argument.json`）：`CIT-04` 正文数字引用在文献表中无对应条目；`CIT-05` 文献表编号条目在正文从未被引（仅在数字引用体系下触发，作者-年份制不误报）。
- **论证强度**：`ARG-01` 非因果设计下出现因果断言；`ARG-03` 把有限抽样人群的结论推广到全人群。
- **模型诊断**（`model_diagnostics.json`）：`STA-15` 每变量事件数低于 10（事件数与模型句分开取，协变量只从明确含 `logistic/regression` 的句子中抽，避免把检验句统计进去）；`VAR-09` 二分切点被称作临床阈值却无来源。
- **亚组检验**：`C6` 有亚组 OR 却无交互作用检验。
- **`draft_batches.py`**：把已由机器判定的条目预先落成候选 finding（含逐字引文、可执行修订、缺项 absence 证据块），模型从“判读草稿”开始，而不是从白纸开始。两个案例的草稿都能在无人干预下通过 `check_evidence.py --strict`。
- **`category_for()`**：类别按缺陷性质分配（缺项→`norms`、引证→`citation_support`、越界推断→`argument`、算术→`fact`），不再按 facet 一刀切，六类审查因此都能落到 finding。

### 修正

- `C3` 原先排除 `cohort` 设计，队列研究里的 “causes” 从不触发；纳入队列并排除 `leading cause of`/`risk factor for` 这类背景措辞后，摘要与讨论的因果断言都能命中，且不误伤引言背景句。
- `check_evidence.py` 的 `FACET_CATEGORY` 放开 `norms` 在 `sample_size`/`statistics` 下的合法组合，缺项 finding 不再被闸门误拒。
- 缺项队列项原先锚在章节标题行、引文为空；改为锚到该节第一句实质正文并带逐字引文。

### 本地实测（真实 agent，非脚本模拟）

同一份未参与开发的新稿件，两侧都是 `codex exec` 的真实产物：

| | 召回 | 误报 | 类别覆盖 | 引文逐字 | 缺项证据 |
|---|---|---|---|---|---|
| 基础 Agent | 15/18 | 6 | 2/6 | 28/28 | 无 |
| 本技能 | 18/18 | 1 | 6/6 | 25/25 | 7 |

确定性部分（`prepare_case.py` + `draft_batches.py`）约 1 秒完成并一次过闸门；总墙钟时间受模型服务延迟影响，同一提示多次运行在 290–998 秒之间波动，不作为技能性能结论。

## v3.0.0-推断对账

父版 `v2.0.0-统计核对`（attempt 151092，74.6667 分，已出分）。父版把 S1–S10 与 A1–A15 前移，模型只判读；平台给出的缺口集中在“只靠印象给的结论”：同量跨节不同值、样本量跨节不一致、显著性措辞与 p 矛盾、区间方向与 p 矛盾、因果动词与非因果设计错配、多个两两检验未校正，基础 Agent 只能凭记忆给、平台核不住。本版把这几类改成脚本先配对/先判方向，finding 带可核对数值与定位，闸门禁止模型另说一套。

### 新增

- **同量跨节冲突**（`numeric_conflicts.json`）：同一量（比例、OR/RR/HR 估计值、p、均值）在不同章节取值不同才配对；用数字紧邻的内容词判断“是不是同一个量”，同句内两个分组的比例不会相撞。finding 用 `also_at` 给第二处定位，规则 `REP-11`（p 冲突用 `REP-04`）。
- **n 对账**（`n_reconciliation`）：把 `n =`、`of N`、表格中的分析人数分组列出，多个取值时进队列，规则 `REP-12`。
- **推断一致性**（`inference_checks.json`，C1–C5）：C1 显著性措辞与 p 矛盾（`STA-14`）；C2 区间方向与 p 矛盾（`STA-13`）；C3 因果动词与非因果设计错配（`ARG-02`）；C4 枚举出的多个两两检验未校正（`STA-06`）；C5 连续变量中位数二分当归组切点（`VAR-03`）。
- **`finalize_result.py`** 的 `evidence` 增加 `conflicts`、`inference_checks`、`n_reconciliation`；`audit_report.md` 增加“同量跨节冲突”“推断一致性”“n 对账”三节。
- `references/rule-registry.md` 新增 `STA-13`、`STA-14`、`REP-11`、`REP-12` 与算术规则 C1–C4。
- `selftest.py` 覆盖新扫描器（同量冲突配对、C1/C3/C5 触发、n 多取值）。

### 修正

- `infer_design` 原先看全文关键词，把引言里被引的“队列研究”误认成本研究设计；改为优先读自述句（`this was an ... study/survey`），自述找不到才回退全文。队列/横断面适用性门控因此更准。
- `S2` 点估计识别漏掉 `mmHg/kg/bpm/years` 等单位，均值与差值同句时选错；补齐单位表。
- `revision_ok()` 的规则词表补齐数值、数据、资助、利益冲突、伦理、批件、可得性、声明、名称，合法建议不再被误拒。

### 打包记录

文件数与体积在提交前由命令实测，结果写在 `SUBMISSION.md` 的“本地实测”一节。目录只含 `md`、`json`、`py`；无 `.jsonl`、无二进制、无 `__pycache__` 与 `*.pyc`、无符号链接。

## v2.0.0-统计核对

替代 `v1.0.0-复算审查单`。v1 在同题上评 0 分，平台给出的原因是未找到完整且真正推导出的解；对照同赛道已得 73.33 的 `v1.0.0-论证链`，差别不在检查项多少，而在 v1 把确定性工作压给了模型。

### 结构调整

- **确定性工作前移**。v1 要求模型先抄统计事实到 `stat_facts.json`，再跑 `recompute.py`，再抄缺项主张到 `absence_claims.json`，再跑 `verify_absence.py`。四步写盘在 64 次请求与 900 秒预算内做不完，结果是闸门永远拿不到完整批次。v2 把 S1–S10 复算与 A1–A15 全文扫描全部放进 `prepare_case.py`，模型第一次调用前结果已在磁盘上。
- **判读只做判读**。模型读 `stat_checks.json` 与 `absence_scan.json`，把结论抄进 finding 的 `recompute` 与 `absence` 块，不重算、不自行搜词。
- **不再 fail-closed 到死锁**。v1 的 12 条阻断闸门互相咬合，任一不过就无产物。v2 的闸门只管形式与来源一致性（字段、逐字引文、定位、缺陷类与状态组合、缺项举证、建议可执行、规则上限），且 `finalize_result.py` 无条件写出完整 `result.json`。
- **第二档队列不计为缺口**。第一档 40 条未判读才计入 `not_checked` 并压 `status=partial`；第二档只是深度，写进 `limits` 而不影响交付。

### 新增

- 纯标准库统计分布复算：`betainc`（正则化不完全 beta）算 t/F 的 p，`_gammainc_upper` 算 χ² 的 p，`zcrit` 算区间与 p 的方向一致性。不引入 numpy/scipy。
- `ABSENCE_APPLIES` 设计门控：随机化、盲法、注册在队列/横断面研究上判 `not_applicable`，避免把“不适用”报成“缺失”。
- 四级缺陷类与四级严重度分列，并在闸门里绑定组合：`error` 必须 `recompute.status=inconsistent`；`indeterminate` 必须 `insufficient`+`needs_review`；`norms`/`insufficient` 不得为 `critical`。
- `references/absence-proof.md`：十五个要素的词表、适用范围与举证要求。
- `references/variable-model.md`：V1–V15 变量口径不一致的判据与严重度上限。
- `examples/CASE_TEMPLATE.md`：他人如何造案例与金标准。
- 全文缺项扫描改为**拼接后再匹配**：短语跨行折断时不再误判为缺失（本版修正）。

### 修正

- `absence_scan` 原先逐行匹配，`examined the association` 被行尾折断后误报 `absent`；改为整篇归一化空白后匹配，命中位置回溯到行号与章节。
- `finalize_result.py` 的 `not_checked` 原先包含全部未判读队列条目，导致第二档永远压低 `status`；改为只统计第一档，并把第二档未读数写入 `limits`。
- `revision_ok()` 增加“改为/替换为 + 数字”的可执行性识别，中文数值替换句不再被误拒。

### 打包记录

文件数与体积在提交前由命令实测，结果写在 `SUBMISSION.md` 的“本地实测”一节。目录只含 `md`、`json`、`py`；无 `.jsonl`、无二进制、无 `__pycache__` 与 `*.pyc`、无符号链接。
