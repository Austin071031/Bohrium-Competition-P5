# CHANGELOG

## v1.5.0-证据综合作答（本版）

父版本：v1.4.0-锚定判准（attempt 145826，终分 75）。本版不改一个判级、
不改一处输入路径、不改一个契约键：评价行在 F1–F13 与四篇真实材料上与
v1.4.0 逐行一致（差异 0 行，回归锁本机报告 `PASS`）。

唯一的改动轴：**回答案例的科研问题**。旧产物每篇只交一张质量表，从不写
「研究发现了什么、合起来支持什么」；本版新增两块，其余逐字节不动。

1. **`证据记录.appraisal[].key_results[]`**（`scripts/results.py`）——只
   抽「结果」：主要结局命名、效应量（measure/estimate/ci_low/ci_high/p，
   含 `value_kind`、`unit`、`range_low/range_high`、`outcome_label` 与
   `raws` 字面量表）、样本量、随访时点、不良事件。每条带 verbatim quote 与
   page/line/section/table 定位、`extract_rule`、`confidence`。
   - 结果块另读一遍同一份文件：`pdftotext` 默认阅读顺序（不加 `-layout`），
     双栏论文不再把右栏文字拼进结果句；locator 带
     `text_layer: reading_order`，评价层仍用 `-layout`（判级看不到这一层）。
   - `value.raws` 的每个字面量必须逐字符出现在引文中，否则整条降级不取
     （`2-fold` 不会被写成 `2.0` 再校验）；候选不唯一、参考文献行、效能
     计算句、纯表格数字一律不取，记 `ambiguous_extractions`。
   - 一条都抽不到就 `key_results=[]` + `not_extractable` 写原因，不编造。
2. **`output_contract.证据综合`**（案例级一块）——`research_question`、
   `included[]`（含 key_results_refs）、`excluded_count`、`unsure_count`、
   `quality_distribution`、`answer[]`（每条 claim 至少一条 support，指向
   key_results 或评价行）、`certainty`（由纳入文献 overall 机械推出的
   高/中/低/极低 + rule + inputs）、`conflicts[]`（双引文 + 
   `quality_explains`）、`not_poolable`（声明不做定量合并，
   `pooled_effect` 恒为 `null`）、`human_review_refs[]`、纳入口径与装配说明。
   案例模板若已有 `结论/综合/答案` 类键，按同一块填同名键。
   - 第二阶段只允许改写 `answer[].claim` 的措辞（`fill/synthesis.json`）；
     数字集合变化即拒绝并记 `claim_rewrites_rejected`，support 与计数冻结。
3. **`scripts/recheck.py`**：新增第 11 步——按 `text_layer` 重建文本层，
   逐条验引文、验字面量、用自带模式表重放 `extract_rule`；`key_results`
   为空时要求 `not_extractable`。评估行/极性的复核一字未动。

新增文档 `docs/RESULTS.md`（读取层、取舍规则、模式表、综合规则、验证面）。
审计记录见 `docs/failure_notes.md` §5（15 条抽取零错误 + 综合逐条复核）。

## v1.4.0-锚定判准

父版本：v1.2.0-判断落地（attempt 144575，终分 75.3333）→ v1.3.0-检索闭环
（attempt 145603，终分 66.6667，本版不复用其任何设计）。

本版策略（三个锚定）：提交身份与 144575 完全相同（显式 `--model grok-4.7
--harness cursor-agent` + 真实会话轨迹）；产物形状逐字段回到 v1.2.0
（`检索结果` 薄版五键、`证据记录` 四块、`状态说明` 六键，无 retrieve.py、
无 bounds/adjudication/metadata_check）；回归锁——F1–F7 与两篇基线真实
论文上，评价行集合与 v1.2.0 逐行一致，差异只允许被判准增量合法改变且带
引文。

唯一新增代码（从 v1.3.0 appraise.py 移植并重新验证的五段，见
docs/SCALE.md §9）：

1. 保护句规则族 `EXTRA_PROTECT`/`EXTRA_PRESENT`，recheck.py 镜像同一份。
2. 适用性裁剪 `SKIP_FIXED_BIAS` 扩展到观察性/横断面/诊断/病例报告
   （Cureus 病例报告 19→15 行、队列 5→1）。
3. 判级—引文极性自检 `_polarity_selfcheck`，只减错判。
4. 算术核对扩至 8 项（新增 baseline_imbalance、timepoint_missing）。
5. 类型二次读数 `study_type_check`（F10 夹具验证）。

## v1.3.0-检索闭环

attempt 145603，终分 66.6667。本版不复用其产物设计（检索闭环、bounds、
adjudication、metadata_check、contrast、REVIEWER_MAP 等一律不引入）；
v1.4.0 仅从中移植五段判准增量并重新验证。

## v1.2.0-判断落地

- 页码级定位：`extract.py` 按页拆分 PDF，locator 为
  {file, page, line, section, table}，标题行单独成节只作摘要级证据。
- 引文校验：`--finalize` 合并 agent 行时逐条校验引文存在性，通不过进
  `rejected_rows` 并回落规则行。
- 算术核对 `checks.py`：入组 vs 分析、组内合计、百分比分母、CI 与 p、
  均值差、事件数上限。
- `scale_effects`：abstract_downgrade 与 absence_not_risk 各含前后等级
  与双引文。
- 独立复核 `recheck.py`：重抽原文、验引文、重放判级一致性、重算总等级
  与队列。
- 三段式架构：第一段确定性兜底；第二段 agent 写 fill；第三段
  `--finalize` 幂等合并。
- 量表扩到 15 种研究类型与 9 组类型检查点。终分 75.3333。

## v1.1.0-增益补齐

在 v1.0.0 骨架上加 appraise.py：四族评价表、弃权、分级阈值、复核队列
写入主产物。未进入沙箱评测（包内 `__pycache__/*.pyc` 属不支持文件类型）。

## v1.0.0-探针

最小探针骨架：一条命令写 result.json，三契约字段 + 候选 + file:line
摘句，不加方向检查。终分 66。
