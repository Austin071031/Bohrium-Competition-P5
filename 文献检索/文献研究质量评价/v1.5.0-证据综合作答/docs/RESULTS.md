# 结果抽取与证据综合规则（v1.5.0）

本版在 v1.4.0 的评价表之上新增两块产物，判级行为、输入路径与契约键一律未动：
`证据记录.appraisal[].key_results[]`（每篇文献发现了什么）与
`output_contract.证据综合`（这些发现合起来支持什么）。两份规则都由脚本机械执行，
`recheck.py` 用自己的一份模式表逐条重放。

## 1. 读取层：为什么另读一遍

评价层用 `pdftotext -layout`（保留页面几何），所以双栏论文会把右栏文字拼进左栏的行，
章节标题也常常消失——`results` 段因此几乎不可用。结果块另读一遍同一份文件：
`pdftotext -enc UTF-8`（默认阅读顺序，**不加** `-layout`），逐页建行、按同一套
章节规则索引。结果条目的 locator 带 `text_layer: "reading_order"`，明确指向这一层；
评价行的 locator 不含该键，仍指 `-layout` 层。判级永远看不到这一层。
非 PDF 文件（`.md`/`.txt`）本来就是阅读顺序，直接复用。

## 2. 候选句的取舍

一行文字先切成句子：缩写不切（`vs.`、`e.g.`、`Fig.` 等），句首小写或右括号的续行片段
不取，句尾是裸数字 / 逗号 / 悬空括号 / 未完成的 `95%` 不取，括号不配平不取，超过 320
字符不取。跨栏拼接造成的噪声行（参考文献、`doi.org`、`et al.`）与效能/样本量计算句
（`power calculation`、`to detect a difference`、`were required`、`assuming`）整行排除。

## 3. 抽取模式表（`scripts/results.py`，`recheck.py` 逐字镜像）

| 优先级 | 规则名 | 触发形状 | 产出 |
| --- | --- | --- | --- |
| 1 | `primary.named_endpoint` | `primary outcome/endpoint`、`主要结局/终点` 命名句 | `primary_outcome`，`value.outcome` |
| 2a | `effect.measure_ci_p` | `MD/SMD/RR/OR/HR/RD/beta` + 数值（**大小写敏感**，避免英文 `or` 被当成 OR），且句内有唯一 `95% CI` 或同一数值自带区间 | `effect_estimate`，`value_kind=point` |
| 2b | `effect.measure_p_fallback` | 同上但句内没有完整区间 | 同上，`confidence=inferred` |
| 2c | `effect.value_with_ci` | `数值 (95% CI a–b)` 或 `数值% [a–b]`，每个匹配自带区间，允许一句多条 | `value_kind=point` / `proportion` |
| 2d | `effect.proportion_with_ci` | `结局名 (p%, 95% CI: a–b%)` | `value_kind=proportion`，带 `outcome_label` |
| 2e | `effect.fold_change` | `数值-fold` | `value_kind=fold`，`unit=fold` |
| 2f | `effect.within_group_change_p` | `a–b 单位, p = x`，且句内有结果语境词 | `value_kind=within_group_change`，`range_low/range_high` |
| 2g | `effect.null_result_p` | `did not differ / no significant difference / did not change / remained stable` 且句内有唯一 p | `value_kind=null_result`，`estimate=null` |
| 3 | `harm.adverse_event_sentence` | `adverse events/harms/side effects` 且带计数或否定词 | `harm` |
| 4 | `sample.n_enrolled_or_analysed` | `n = N` 或 `N participants were enrolled/randomised/analyzed` | `sample_size`，最多 3 条 |
| 5 | `followup.duration_sentence` | 显式 `follow-up/随访` + 时长（`followed by` 不算） | `follow_up`，最多 2 条 |

- 每个效应候选在句内必须**唯一**；候选多于一个就整句弃权，写入
  `ambiguous_extractions`，不猜。
- 数值校验：`value.estimate/ci_low/ci_high/p_value/n/range_low/range_high/amount`
  的**原始字面量**（`value.raws`）必须逐字符出现在引文中，否则整条降级不取。
  `2-fold` 不会被写成 `2.0` 再校验。
- 引文只做空白折叠（连续空白折成单空格），词序与每个字符保持原文；定位仍指向原文行。
- 每篇上限 8 条；`sample_size` 最多 3 条、`harm` 最多 2 条、`follow_up` 最多 2 条、
  效应量最多 6 条。
- 一条都抽不到时 `key_results=[]`，并在 `not_extractable` 写明原因（无文本层 /
  没有 results、abstract、body 段 / 结果句解析不唯一）。
- 明确不做：定量合并、合并效应量、异质性统计量、把图表里的数字猜出来。

## 4. 证据综合（案例级一块）

| 字段 | 机械规则 |
| --- | --- |
| `research_question` | `case.json` 的研究问题类键（含 `研究问题/科研问题`），否则 `task.md` 第一个有效行；带 locator |
| `included[]` | 有可提取文本且定位到 ≥1 条 `key_results` 的文献；列 `doc_id`、`overall_level`、`key_results_refs`（序号 + kind + locator） |
| `unsure_count` | 可评但一条结果都没定位到的文献数（需人工开原文） |
| `excluded_count` | 无文本层或总等级 `不可评价` 的文献数 |
| `quality_distribution` | 全部文献按 `overall.level` 计数（低风险/中等风险/高风险/证据不足/不可评价） |
| `answer[]` | 每篇纳入文献一条（优先效应量，其次样本量、不良事件、随访、主要结局），`claim` 直接引用该条 `key_results` 的原文；再加一条总体声明。每条 claim 至少挂一条 support，support 指向 `key_results` 的 locator 或评价行（`row_id`） |
| `certainty` | 纳入 ≥1 且全部 `低风险`→高；任一 `高风险`→低；无纳入或全部 `不可评价`→极低；其余→中。`inputs` 列出用到的 overall，`rule` 存规则原文，可由 inputs 机械重算 |
| `conflicts[]` | 同一 measure 在两篇文献间显著性不一致（一方区间排除 0、另一方包含 0）或点估计反号；`positions` 双引文；`quality_explains`：两篇 overall 同级→`false`，较差结果出现在风险更高的一篇→`true`，无法比较→`null` |
| `not_poolable` | 固定声明不做定量合并及原因；`pooled_effect` 恒为 `null` |
| `human_review_refs[]` | 各篇复核队列的 row_id 索引 |
| `assembly` / `inclusion_rule` | 装配说明与纳入口径 |

第二阶段（Agent）只允许改写 `answer[].claim` 的措辞：`fill/synthesis.json` 按
`index` 提交新句子，句子里的数字集合必须与原 claim 完全一致，support、计数、等级
一律不可改。改数字的改写被拒绝并在 `claim_rewrites_rejected` 中记录。

## 5. 本机验证（不进包、不进仓库正文）

- 夹具 F1–F13（`F11` 效应量可抽、`F12` 双文档矛盾、`F13` 只有图表）全过；
  F1–F13 上 v1.5.0 的评价记录与 v1.4.0 逐行一致；每例 `recheck` FAIL=0。
- 4 篇真实开放获取全文（Farjo 2006、Cureus 2026 病例报告、Andrology RCT、
  Int J Infect Dis 系统综述与 meta 分析）跑通，两跑一致，第一阶段 <1.5 秒；
  `recheck` 53/53 PASS。
- 抽取审计：15 条 `key_results` 逐条回到原文核对数字与归类，零错误；综合审计逐条
  核对 support 与 certainty 可重算。记录见 `failure_notes.md` §5。
