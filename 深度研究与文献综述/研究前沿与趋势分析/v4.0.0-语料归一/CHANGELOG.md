# CHANGELOG

## v4.0.0 — 语料归一（父版本 v1.0.0-四类产物，attempt 161952，60.3333）

只改一件事：**在计数之前先解析语料身份（文件数 ≠ 工作数）**。v1 的四类产物、
三口径年份、fail-closed 闸门、降级体系全部冻结。

新增：

- `scripts/identity.py`：工作指纹（标题实词集 / 首作者 / 行首 arXiv 戳记 / DOI）、
  同一工作归一（同 DOI、同 arXiv 号、标题词 Jaccard ≥ 0.75）、carrier 选择
  （published > unknown > preprint）、元数据幽灵记录对账、`reconciliation`
  declared-vs-recomputed 对账表。
- `time_trend` 主序列改为按工作计数；新增 `counts_by_file`、
  `double_count_correction`、`unit_changes_conclusion`；`result.json` 新增
  `corpus_identity` 与 `reconciliation` 两个顶层键。
- selftest 从 36 项扩到 **58 项**：预印本+见刊版归一（失败夹具）、幽灵记录、
  摘要长句引用会议防误读、包内示例守成。

修复（v1 真实缺陷）：

- v1 在自己的最小示例里把文档文件 `expected_output.md` 计为 2021 年一篇文献；
  本版把 `expected_output.md/txt` 排除在语料外。
- 摘要里以会议名开头的长句（>20 词）不再被当成见刊年份横幅（v3 同款防线移入）。

实测（真实退出码）：selftest PASS 58/58；真实 9 篇语料 counts 与 v1 逐项一致
（守成）；复制一篇真实 PDF 后 11 文件 = 9 工作，2023 年计数 3 → 2（失败夹具）；
同输入两次运行 `result.json` 逐字节相同。
