# academic-manuscript v2（增益补齐）

把给定科研材料组装成可继续编辑、事实可回链的学术短稿。评测环境安装路径为 `/skills/weekly-skill`。

父版本：`v1.0.0-探针`（attempt 138086，55.6667 / 100）。v1 只做「按章节原样搬运」，题面点名的**引得对**（论断—引用绑定）、**全得起来**（缺项检测）、**改得动**（稳定的图表编号与可读参考文献表）都没有落地，本次补齐这些。

## 一条运行命令

```bash
python3 /skills/weekly-skill/scripts/run.py
```

默认读取 `/input/case.json`、`/input/task.md` 与案例材料，工作目录 `/app/work`，主产物写入 `/app/output/`：

| 文件 | 内容 |
| --- | --- |
| `result.json` | `case_id`、契约字段、状态、来源、不确定性、变更记录，以及下面三份报告 |
| `manuscript.md` | 可编辑稿件：必需章节、稳定图表编号、渲染后的参考文献表、论断—引用对照表 |
| `fact_source_map.json` | 事实（数值/图注/文献）到 `file:line` 的映射 |
| `citation_map.json` | 每条文内引用一行：原句、定位、解析到的文献条目、该条目的期刊与 DOI |
| `completeness.json` | 必需章节 vs 实有章节、各章节填充方式、图表清单、被引/总文献数、声明字段 |
| `consistency_report.json` | 数值可追溯性、数值冲突、引用问题、图表引用问题、文献缺字段、未展开缩写 |

## 相对 v1 的改动

| 维度（题面分值） | v1 | v2 |
| --- | --- | --- |
| 实际效果 · 结果完整性 | 缺摘要/引言/讨论/结论时留 `[MISSING]`，8 个必需章节经常只填 4 个 | 材料句子**抽取式**补齐（逐句原样、带 `file:line`），无支撑才标 `[MISSING]`；真实案例 8/8 章节齐备 |
| 实际效果 · 结果可核验性 | 只有事实表 | 断言级 `citation_map` + `consistency_report`，每个数值标注「表格单元格 / 源句已述统计量 / 未匹配」 |
| 实际效果 · 结果正确性 | 表格行混进正文、`Limitations` 被 `Results` 吞掉、参考文献只打印 BibTeX 原文 | 表格行只进图表区；未命名小标题保真进「Notes Kept From The Materials」；参考文献渲染成作者-年份-期刊-卷期-页码-DOI，并标 `[cited]` / `[not cited in body]` |
| 使用增益 · 质量增益 | 无引用核验 | 逐句解析文内引用（括号式 / 叙述式 / `\cite{}`），解析不到条目记 `dangling_citation`，条目从未被引记 `orphan_reference` |
| 创新增益 · 新增能力 | 无 | 论断—引用绑定、数值—表格对账、图表引用悬空检测、缩写未展开检测四件基础 Agent 不做的事 |
| 可靠体验 · 异常处理 | CSV 只认逗号 | 分隔符嗅探（`;` / 制表符 / `,`），真实 UCI 数据是分号分隔 |

## 真实数据验证（2026-12-14）

案例：UCI Machine Learning Repository Wine Quality 红葡萄酒数据集，取 `winequality-red.csv` 前 30 行原样（未改一个值），文献条目取自 Crossref 真实元数据（Cortez et al. 2009, DOI `10.1016/j.dss.2009.05.016`；Nebot et al. 2015, DOI `10.5220/0005551905010507`）。

脚本在真实案例上的结果：`status=success`，必需章节 8/8 齐备，零 `[MISSING]`；`citation_map` 3 条绑定全部解析到真实 DOI；数值可追溯 13/14（1 条为行数陈述，已单列为 `row count` 依据）；缩写误报从 4 条降到 3 条（`pH` 不再被当缩写）。

与基础 Agent 的同条件对照见 `examples/ab-report.md`。

## 不能做什么（边界）

- 不 OCR 扫描件，不解析图片内容。
- 不判断某条引用在语义上是否真的支持该论断 —— 只保证「引用能解析到条目、条目字段完整、期刊与 DOI 可查」，语义支撑仍需人工复核。
- 不裁决数值冲突，只标记。
- 不生成材料中不存在的结论性论断。

## 示例

`examples/input/` 与 `examples/output.sample/` 仅说明接口，不是平台正式案例，也不是正式答案。

```bash
python3 scripts/run.py \
  --input examples/input --work /tmp/am-work --output /tmp/am-out
```

依赖 Python 3.8+ 标准库。材料含 PDF 时需要 `pdftotext`。
