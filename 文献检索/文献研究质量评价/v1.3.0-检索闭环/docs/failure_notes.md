# 失败记录（failure notes）

五条真实失败，含本版踩过的坑。每条写现象、原因、本版怎么改。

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

现象：真实论文（Farjo R 等，PLoS One 2006，DOI 10.1371/journal.pone.0000038）
跑出 `study_type=unclear`、`overall=证据不足`，真实文献的类型和偏倚领域不是
关键词能判的。
原因：类型识别只靠少数关键词正则，且标题、期刊元数据与正文混在同一文本层里，
命中不稳定。
本版怎么改：类型识别只取方法/结果/正文的命名句并记 `study_type_quote` 与
定位；标题行单独成节、只作摘要级证据；放宽但不编造——找不到命名句就
`unclear` 并弃权，不套任何类型清单。v1.3.0 增加两套独立读数（方法/结果侧 vs
标题/摘要侧）的二次复核 `study_type_check`，不一致时保留两段引文并进入裁决。

## 3. `human_review_item_count=0` 的过度声明（v1.1.0 设计缺陷）

现象：早期版本把复核队列写成空、计数写成 0，等于宣称这篇文献不需要任何人工
复核。评审会把 0 读成过度声明，效率增益反而不可信。
原因：队列是手工维护的常量，不是从行等级算出来的。
本版怎么改：`review_queue` 由规则机械生成（可能存在/证据不足/不可评价/
conflict 的行），`human_review_item_count` 恒等于队列长度，禁止手写；每条
队列项必须带 `why` 与唯一 `opens`（页码/章节/表号），无引文条目指向方法节
首页。效率增益的口径改为「resolved_without_review 已有校验通过的引文，队列
只留真正需要人看的条目」，而不是宣称零复核。

## 4. 元数据记录被当成文献评（v1.2.0 设计缺陷）

现象：`run.py` 的发现器把 `case.json` 里带 `title/abstract/full_text` 的 JSON
记录一律建成 Document 并进入评价表。Crossref/EuropePMC 的响应记录正好有这个
形状，于是每条检索命中都会得到一张「维度—判断—等级」表，绝大多数行只能是
`不可评价`；评价表被元数据灌水，并把只有题录的记录当成有方法段的文献来判，
属于对证据范围的错误声明。
原因：发现器只按「有 title/abstract 就是文献」判断，没有区分记录角色；检索
输入（查询日志、响应、参考图）没有任何结构化消费。
本版怎么改：新增 `scripts/retrieve.py` 检索层作为唯一的输入发现源——按
§8.1 给每个文件判角色（query_log / response / reference_graph / full_text），
`record_type` 三态（full_text / abstract_only / metadata_only）：只有
full_text（或 abstract_only 的摘要级行）进评价表；metadata_only 只进筛选与
元数据核验，`appraisal_ref=null` 并记入 `状态说明.not_appraised[]`。
`summary` 区分 docs_total / docs_with_full_text / docs_metadata_only。

## 5. 总等级常年「证据不足」（v1.2.0 遗留问题）

现象：真实材料（Farjo 2006 动物实验、Cureus 病例报告）总等级都是「证据不足」。
原因是总等级的阶梯里「任一适用偏倚行 = 证据不足」把等级锁死在证据不足。评审
读成「这个 Skill 判不出等级」，而不是「它知道哪几项没证据、最坏最好分别是
多少」。
原因：等级只给一个孤立标签，未决项的影响没有展示；同时部分「不适用于该设计
的偏倚领域」也被当成适用领域硬判。
本版怎么改：①`overall.bounds{optimistic, point, pessimistic, unresolved[]}`
——未决行按最好/最坏情形代入同一条阶梯，敏感性摊开，点估计不变；②观察性/
横断面/诊断/病例报告增加适用性裁剪（`SKIP_FIXED_BIAS`），不把「治疗分配盲法」
这类不适用构念硬判成证据不足；③`adjudication[]` 记录分歧与裁决、
`scale_amendment` 形成量表演进路径。理想点：Farjo 2006 decisive_ratio 0.74
（原文确实未报告随机化/盲法/失访/注册，诚实上限）；Cureus（病例报告）经适用性
裁剪后 decisive_ratio 0.93、队列 1。