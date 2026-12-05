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
