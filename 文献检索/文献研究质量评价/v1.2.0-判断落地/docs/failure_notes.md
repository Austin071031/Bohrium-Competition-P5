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
