# CHANGELOG

## v1.2.0-判断落地（本版）

父版本：v1.1.0-增益补齐（attempt 141155，因 `.pyc` 进包未进入沙箱评测，
不扣次数）→ v1.0.0-探针（attempt 137664，终分 66）。

新增：

- 页码级定位：`extract.py` 按页拆分 PDF（`pdftotext` 分页符），locator
  为 {file, page, line, section, table}，表格行标 Table N。
- 引文校验：合并阶段逐条校验 agent 引文是否存在于所标页，通不过进
  `rejected_rows` 并回落到规则行；`verification` 记
  quotes_checked/verified/rejected。
- 算术核对 `checks.py`：入组 vs 分析、组内合计、百分比分母、CI 与 p、
  均值差、事件数上限；每条 calc 行带双数字原文片段与
  {a, b, op, tolerance, verdict}，解析不唯一只记 ambiguous 不猜。
- `scale_effects`：abstract_downgrade 与 absence_not_risk 各含前后等级
  与双引文。
- 独立复核 `recheck.py`：重抽原文、验引文、用自带重放表复核判级一致性、
  重算总等级与队列，写 `/app/output/recheck.json`，不导入判级聚合代码。
- 三段式架构：第一段确定性兜底 <20s 写完整 result.json；第二段 agent 读
  span_pack.md 写 fill；第三段 `--finalize` 幂等合并。
- 量表扩到 15 种研究类型与 9 组类型检查点；固定偏倚条目与类型检查点
  按构念去重。
- 文档：docs/SCALE.md、docs/RECHECK.md、docs/failure_notes.md。

修复（对应 failure_notes）：

1. `.pyc` 进包：测试一律在 /tmp 副本上带 `-B` 跑，打包白名单审计最终 zip。
2. 正则判级退化：类型识别只取方法/结果/正文命名句；标题行单独成节只作
   摘要级证据；两篇真实论文本地复跑验证。
3. human_review_item_count=0 过度声明：队列由等级机械生成，计数恒等于
   队列长度，每条带 why 与唯一 opens。

## v1.1.0-增益补齐

在 v1.0.0 骨架上加 appraise.py：四族评价表、弃权、分级阈值、复核队列
写入主产物。未进入沙箱评测（包内 `__pycache__/*.pyc` 属不支持文件类型）。

## v1.0.0-探针

最小探针骨架：一条命令写 result.json，三契约字段 + 候选 + file:line
摘句，不加方向检查。终分 66。
