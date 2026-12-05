# CHANGELOG

## v1.4.0-锚定判准（本版）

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

1. 保护句规则族 `EXTRA_PROTECT`/`EXTRA_PRESENT`（随机化、分配隐藏、
   盲法、失访、注册、双人筛选、动物三件、利益冲突、数据可得、主结局、
   样本量论证），recheck.py 镜像同一份；保护模式命中后紧跟 60 字符内
   的执行否定（could not be performed 等）判为风险信号而非保护句。
2. 适用性裁剪 `SKIP_FIXED_BIAS` 扩展到观察性/横断面/诊断/病例报告：
   不适用偏倚构念不出行（Cureus 病例报告 19→15 行、队列 5→1）。
3. 判级—引文极性自检 `_polarity_selfcheck`：决定性等级与引文极性矛盾
   一律降为 证据不足，只减错判；recheck 独立重放（grade_quote 行）。
4. 算术核对扩至 8 项：新增 baseline_imbalance、timepoint_missing，
   沿用「解析不唯一只记 ambiguous_calcs 不猜」。
5. 类型二次读数 `study_type_check`：method/results 与 title/abstract
   各判一次，不一致保留双引文进 conflicts（F10 夹具验证）。

修复（对应 failure_notes §4）：

4. 否定保护句误读：v1.2.0 把 "Blinded outcome assessment could not be
   performed" 的 protect 命中误判为保护；本版限定模式命中点之后的 60
   字符内检测执行否定，并在 F1–F7 与四篇真实材料上确认无连带回归
   （f1 selective_reporting 的 "registered (NCT…)" 保护句保持 未见迹象）。

## v1.3.0-检索闭环

attempt 145603，终分 66.6667。本版不复用其产物设计（检索闭环、bounds、
adjudication、metadata_check、contrast、REVIEWER_MAP 等一律不引入）；
仅从中移植上述五段判准增量并重新验证。

## v1.2.0-判断落地

- 页码级定位：`extract.py` 按页拆分 PDF（`pdftotext` 分页符），locator
  为 {file, page, line, section, table}，标题行单独成节只作摘要级证据。
- 引文校验：`--finalize` 合并 agent 行时逐条校验引文存在性，通不过进
  `rejected_rows` 并回落规则行；`verification` 记 quotes_checked/verified/
  rejected。
- 算术核对 `checks.py`：入组 vs 分析、组内合计、百分比分母、CI 与 p、
  均值差、事件数上限；每条 calc 行带双数字原文片段与
  {a, b, op, tolerance, verdict}。
- `scale_effects`：abstract_downgrade 与 absence_not_risk 各含前后等级
  与双引文。
- 独立复核 `recheck.py`：重抽原文、验引文、重放判级一致性、重算总等级
  与队列，不够入判级聚合代码。
- 三段式架构：第一段确定性兜底 <20s；第二段 agent 写 fill；第三段
  `--finalize` 幂等合并。
- 量表扩到 15 种研究类型与 9 组类型检查点。终分 75.3333。

## v1.1.0-增益补齐

在 v1.0.0 骨架上加 appraise.py：四族评价表、弃权、分级阈值、复核队列
写入主产物。未进入沙箱评测（包内 `__pycache__/*.pyc` 属不支持文件类型）。

## v1.0.0-探针

最小探针骨架：一条命令写 result.json，三契约字段 + 候选 + file:line
摘句，不加方向检查。终分 66。