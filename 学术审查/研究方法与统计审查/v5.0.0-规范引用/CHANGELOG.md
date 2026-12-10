# 变更记录

## v5.0.0-规范引用（本版）

父版 `v3.0.0-推断对账`（attempt 151524，**82 分**，账号本题最高分）。v3 之后曾提交 `v4.0.0-引证论证`（attempt 152956，73.3333 分，负增益 -8.67），原因是被平台判为负增益：v4 用批量候选注入稀释了精度。本版**严格回退到 v3 的判定逻辑**，只做两处「结构性解阻」，并补一个真实 A/B 才能暴露的确定性缺口。

平台评分维度里，v3 有两个**结构性不可达**的考察面：六类审查面中的「学术规范」（norms）与「引用支持」（citation_support）。v3 的闸门 `check_evidence.py` 的 `FACET_CATEGORY` 把这两个类从所有 facet 的允许集合里漏掉了，任何归到这两类的 finding 都触发 `facet_category_mismatch` 硬失败——即 v3 在结构上**永远无法产出**规范缺项与引用支持结论，直接压住「结果完整性」的「六类审查面覆盖」。

### 新增

- **跨切类别解阻**（`check_evidence.py`）：`norms` 与 `citation_support` 是跨切面类别（任一 facet 都可能出现规范缺项或引用支持缺陷），把它们并入每个 facet 的允许集合，其余 facet 专属映射保持不变。同一份真实产物：v3 闸门 4 个 `facet_category_mismatch` → exit 1；本版闸门 → exit 0。
- **序列级跨节对账**（`prepare_case.py` 的 `sequence_conflicts`）：v3 只对同一句内的单个数配对，表格数值从不进入对账。新增把「结果句里按类别成组的 k 个点估计」与「表格同一行的 k 个点估计」逐位对账，只在≥2 位不同且每对都接近时成对，每个序列只保留最近的一行，避免误报。真实稿件上精确命中摘要 `[1.09,1.18,1.28,1.38]` vs 表1 `[1.09,1.19,1.30,1.42]`。
- **章节判定去重**（`prepare_case.py` 的 `find_sections`）：真实转化的稿件常出现 `### Methods` 紧跟 `#### Methods` 的重复标题。v3 用「下一个已识别标题」当章节结尾，会把方法段截成两行，导致 229 条 claim 里 222 条 `section=None`，所有按 `section` 取料的 facet 池全空。改为「下一个**不同名**标题」后，方法段 68 条、结果段 45 条、引言段 30 条正确归位。
- **facet 锚点覆盖**（`prepare_case.py` 的 `build_queue`）：v3 每个 facet 只取 1 条代表项，tier-1 随即被泛化 claim 灌满，`design/variables/statistics` 被饿死。改为按小预算、沿方法段按行号均匀取点，覆盖到测量、定义、协变量句。

### 不变

`finalize_result.py`、其余闸门规则、判定逻辑与 v3 逐字节一致；S1–S10、A1–A15、C1–C5 未改。自检 `scripts/selftest.py` 全过。

### 真实 A/B（评分维度口径）

两个真实 `codex` sub-agent，逐字节相同输入（SHA256 校验），真实开放获取论文。按题目评分维度原文核验：五面交付、每条五要素、引文逐字、严重度合法、缺陷类合法、定位可解析，技能臂均达标；`status=success`，重跑 finalize 逐字节相同。详见根目录 `SUBMISSION.md`。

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
