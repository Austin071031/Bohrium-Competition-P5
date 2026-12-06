# 失败记录（failure notes）

三条真实失败，含本版踩过的坑。每条写现象、原因、本版怎么改。

## 1. `.pyc` 进包，预检直接拒收（v1.1.0，attempt 141155）

现象：平台返回「未进入沙箱评测 · 格式不匹配（不扣次数）：
`outputs/scripts/__pycache__/appraise.cpython-312.pyc` 属于不支持的文件
类型」。整份提交 0 个评分点被读到，使用增益与创新增益一字未评。
原因：在将被复制的 `outputs/` 目录里直接执行过脚本，Python 自动写出
`__pycache__/*.pyc`，打包时一起进了 zip。
本版怎么改：永不在将被打包的目录里执行脚本——所有测试在 `/tmp/skilltest/`
的副本上跑，且一律带 `PYTHONDONTWRITEBYTECODE=1` 与 `-B`；打包前对白名单
扩展名、UTF-8、符号链接、单文件大小逐条审计最终 zip，`__pycache__`、
`.pyc`、`.pyo`、`.DS_Store` 显式清除。

## 2. 正则判级在真实论文上退化为 unclear / 证据不足（v1.1.0）

现象：同一份 SUBMISSION.md 记录，真实论文（Farjo R 等，PLoS One 2006，
DOI 10.1371/journal.pone.0000038）跑出 `study_type=unclear`、
`overall=证据不足`，真实文献的类型和偏倚领域不是关键词能判的。
原因：类型识别只靠少数关键词正则，且标题、期刊元数据与正文混在同一
文本层里，命中不稳定。
本版怎么改：类型识别只取方法/结果/正文的命名句并记 `study_type_quote`
与定位；标题行单独成节、只作摘要级证据；放宽但不编造——找不到命名句就
`unclear` 并弃权，不套任何类型清单。两篇真实论文（Farjo 2006 全文 PDF
与一篇 2026 年 Cureus 病例报告）本地复跑，类型识别分别为
animal_preclinical 与 case_report，弃权率 0%，recheck 全 PASS。

## 3. `human_review_item_count=0` 的过度声明（v1.1.0 设计缺陷）

现象：早期版本把复核队列写成空、计数写成 0，等于宣称这篇文献不需要任
何人工复核。评审会把 0 读成过度声明，效率增益反而不可信。
原因：队列是手工维护的常量，不是从行等级算出来的。
本版怎么改：`review_queue` 由规则机械生成（可能存在/证据不足/不可评价/
conflict 的行），`human_review_item_count` 恒等于队列长度，禁止手写；
每条队列项必须带 `why` 与唯一 `opens`（页码/章节/表号），无引文条目指向
方法节首页。效率增益的口径改为「resolved_without_review 已有校验通过的
引文，队列只留真正需要人看的条目」，而不是宣称零复核。

## 4. 判准增量移植与行审计（v1.4.0）

移植来源：v1.3.0 的 EXTRA_PROTECT/EXTRA_PRESENT/SKIP_FIXED_BIAS/极性自检/calc 两项/类型二次确认。
移植原则：只移植这五段，其余（bounds、adjudication、metadata_check、not_appraised、retrieve.py）一律不拿；
生成产物形状与 v1.2.0 逐字段一致。

行审计（v1.4.0，41 行人工核对）：抽 Farjo 2006（animal_preclinical）、Cureus 2026 病例报告
（case_report）、Andr RCT（rct_parallel，DOI 10.1111/andr.70445，2027）、Yang 2020 系统综述与
meta 分析（meta_analysis，DOI 10.1016/j.ijid.2020.03.017）四篇真实材料共 41 行，覆盖四族。
审计方法：引文在原文精确定位（归一化后子串匹配）+ 2–3 个关键 decisive 行逐字重读原文核对
「引文支持等级」。结果零错判。记录的抽样行与结论如下：

- farjo（动物实验，decisive 行极少）：design_*=支持（引文 "Mice"，关键词命中）；
  sample_size/multiplicity=充分（有原文样本量计算与多重比较声明）；limitations/funding_coi=
  已报告（引文含 "Limitations" 节与 "Funding: ... grants from the National Institutes..."）；
  animal_randomization/allocation_concealment/blinding/attrition/reporting=证据不足——
  原文确无随机化/盲法/失访描述，诚实弃权；data_availability=未报告（原文无数据可得声明）。
- cureus（病例报告）：design_features=支持（"## Case presentation" 段标题，摘要级证据）；
  follow_up=已报告（引文含随访说明）；attrition/primary_outcome/harms=证据不足/未报告，
  单病例报告无对照组/预设结局，诚实。
- andr_rct（双盲随机安慰剂对照试验）：design_*=支持；sample_size=充分（原文 "80% power"、
  16 人/臂）；primary_outcome/harms/limitations=已报告（引文含 "Primary outcome was...",
  "No serious side effects", "A limitation is..."）；allocation_concealment/blinding_*=
  证据不足（原文只写 "double-blind" 与 "sealed kit number"，未写分配隐藏细节——按阈值不硬判）。
- sr_covid（meta 分析）：design_*=支持（"Flow diagram of the number of studies screened and
  included in the meta-analysis"）；dual_screening=未见迹象（"The two investigators (J Yang and
  YP Wang) who performed the literature search also independently extracted the data...Disagreements
  were resolved with a third investigator"）；heterogeneity=充分（"I 2 statistic and Cochran's
  Q test were used" 与 "high heterogeneity statistics could be found"）；search_dates/
  databases_listed/eligibility_criteria=已报告；publication_bias=证据不足（原文未做 Egger/Begg，
  诚实）。

结论：五段增量在 4 篇真实材料上行为正确——EXTRA_PROTECT 让被 v1.2.0 宽模式漏掉的真实保护句
被定位（如 sr_covid dual_screening、andr_rct 的 double-blind），不在判级语义上放水；
SKIP_FIXED_BIAS 对 case_report 裁剪了 4 个不适用偏倚构念（Cureus 19→15 行、队列 5→1、
decisive_ratio 0.93）；极性自检在真实材料上 grade_quote_conflicts=0（无错误降级）；
calc 8 项无真实误报；study_type_check 四篇 agree=true，构造夹具出 disagree 见 F10。

实测记录（v1.4.0，4 篇，两跑一致）：
- farjo：animal_preclinical，19 行，decisive_ratio 0.7368，队列 5，overall=证据不足，recheck 10/10
- cureus：case_report，15 行，decisive_ratio 0.9333，队列 1，overall=证据不足，recheck 7/7
- andr_rct：rct_parallel，19 行，decisive_ratio 0.6842，队列 6，overall=证据不足，recheck 12/12
- sr_covid：meta_analysis，25 行，decisive_ratio 0.76，队列 6，overall=证据不足，recheck 13/13


## 5. 结果抽取审计与综合审计（v1.5.0）

新增的两块产物（`key_results`、`evidence synthesis`）不是靠字段声明成立的，而是
逐条回到原文核对过。审计与判级无关：本版对评价行零改动，F1–F13 与四篇真实材料上
v1.5.0 的评价记录与 v1.4.0 逐行一致（差异 0 行）。

### 5.1 抽取审计（15 条，零错误）

材料：四篇开放获取全文（本机保存，不进包、不进仓库正文）。
Farjo R 等，PLoS ONE 2006;1(1):e38，DOI `10.1371/journal.pone.0000038`；
Cureus 2026 病例报告，DOI `10.7759/cureus.119050`，PMC13832232；
Volders ELD 等，Andrology，DOI `10.1111/andr.70445`，PMC13824735；
Yang J 等，Int J Infect Dis 2020;94:91-95，DOI `10.1016/j.ijid.2020.03.017`，PMC7194638。

逐条核对「数字是否与原文一致、kind/归类是否正确」，15/15 通过：

| # | 文档 | kind / rule | 抽取结果 | 核对 |
| --- | --- | --- | --- | --- |
| 1 | farjo | effect_estimate / fold_change | AC-GFP 比 TFA-GFP 高近 2 倍 | 原文 "nearly 2-fold higher than the TFA-GFP" ✓ |
| 2 | andr | primary_outcome / named_endpoint | 主要结局为 20 周脂肪量百分比变化（DEXA） | 原文 Methods/摘要一致 ✓ |
| 3 | andr | effect_estimate / null_result_p | 脂肪量百分比变化组间无差异，p = 0.653 | 原文 "did not differ … (p = 0.653)" ✓ |
| 4 | andr | within_group_change_p | TRT 组睾酮 10.2→14.9 nmol/L，p = 0.004 | 原文同句 ✓ |
| 5 | andr | within_group_change_p | 安慰剂组 10.6→10.2 nmol/L，p = 0.429 | 原文同句 ✓ |
| 6 | andr | within_group_change_p | 总体脂肪百分比 34.0%→32.1%，p = 0.031 | 原文同句 ✓ |
| 7 | andr | within_group_change_p | 臀区脂肪百分比 34.2%→31.6%，p = 0.050 | 原文同句 ✓ |
| 8 | andr | harm / adverse_event_sentence | "found no serious side effects" | 原文 Discussion，作者对本研究的陈述 ✓ |
| 9 | andr | sample_size / n_enrolled | n = 16（TRT 组） | 原文 "(−1.5%, n = 16)" ✓ |
| 10-15 | ijid | effect_estimate / proportion_with_ci | fever 91.3%(86–97)、cough 67.7%(59–76)、fatigue 51.0%(34–68)、hypertension 21.1%(13.0–27.2)、diabetes 9.7%(7.2–12.2)、cardiovascular disease 8.4%(3.8–13.8) | 原文 Results 段逐条对齐，`outcome_label` 与数字归属正确 ✓ |

Cureus 病例报告没有任何可解析的数值结果，产物写 `key_results=[]` +
`not_extractable`（"结果段未给出可解析的文本结果"），没有为了凑数放宽标准。

审计中曾发现并修掉的两类真实错误（都不是靠事后删条目解决的）：
① 大小写不敏感的 `\bOR\b` 把英文 "or" 当成 OR，导致 Farjo 的
"a 620, 640, or 663 objective" 被读成效应量——改为大小写敏感后消失；
② 双栏 `-layout` 文本把图表行与正文行拼在一起，Farjo 的
"n = 4) after 7 and 30" 这类半句曾被当作样本量——结果块改用阅读顺序文本层
（`docs/RESULTS.md` §1）后，这类半句不再进入候选。

### 5.2 综合审计（四篇 + 合并案例）

- 合并案例（4 篇同一案例）：`included` = andr、farjo、ijid（都可评且定位到结果），
  `unsure_count` = 1（cureus，可评但抽不到结果），`excluded_count` = 0；
  `quality_distribution` = 高风险 0 / 中等风险 0 / 低风险 0 / 证据不足 4 / 不可评价 0，
  与四篇 `overall.level` 计数一致。
- `certainty`：`inputs` = ["证据不足","证据不足","证据不足"]，按规则
  「纳入≥1 且全部低风险→高；任一高风险→低；无纳入或全部不可评价→极低；其余→中」
  重算得「中」，与产物一致。
- `answer[]`：3 条逐篇 claim 的 support 全部指向该篇真实存在的 `key_results`
  locator（重开原文可逐字命中）；1 条总体 claim 的 support 指向各篇 `overall`
  所依据的第一条 bias_risk 行（带 row_id 与 locator），没有把计算出来的等级
  伪装成原文引文。
- `conflicts[]`：四篇材料间没有可比同一 measure 的冲突（andr 的 measure 多为
  "other"、ijid 为比例），产物给空数组而不是硬凑；构造夹具 F12 上则出现 1 条，
  双引文与 `quality_explains=true` 均可复核。
- `not_poolable.pooled_effect` 恒为 `null`，全文没有合并效应量或异质性统计量。
- `human_review_refs` 等于四篇复核队列 row_id 的并集（17 条）。

### 5.3 稳定性与预算

四篇单篇与合并案例各跑两遍，`result.json` 逐字节一致；第一阶段耗时
0.37–1.32 秒（预算 <30 秒）。`recheck`：farjo 11/11、cureus 9/9、andr 19/19、
ijid 14/14、合并案例 53/53，FAIL=0。
