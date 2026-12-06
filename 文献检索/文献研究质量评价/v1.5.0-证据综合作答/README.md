# literature-study-quality（v1.5.0）

量表驱动的文献研究质量评价 Skill：把本地文献转成「维度—判断—证据—
等级」评价表（每条判断带页码/章节/表号定位与可重放规则编号，总等级由
偏倚行机械汇总，需要人看的条目进复核队列），并在其上抽出每篇研究报告了
什么结果、把这些结果装配成对科研问题的可核验回答。

- `SKILL.md`：触发场景、一条命令、两段式调用、异常处置、限制。
- `scripts/run.py`：三段式编排（确定性兜底 → agent 阅读 → --finalize
  合并校验）。入口固定 `python3 /skills/weekly-skill/scripts/run.py`。
- `scripts/extract.py`：PDF/MD/TXT → 页/行/章节/表定位文本。
- `scripts/appraise.py`：local-study-quality-v1 量表、类型识别（含
  title/abstract 二次读数）、判级、总等级、复核队列、scale_effects、
  极性自检与保护句规则族。
- `scripts/results.py`（v1.5.0）：阅读顺序文本层；`key_results` 抽取
  （效应量/区间/p、比例、倍数、前后变化、阴性结果、样本量、随访、危害）；
  案例级 `证据综合` 装配（纳入/计数/质量分布/answer/certainty/conflicts/
  not_poolable）与第二阶段措辞合并。
- `scripts/checks.py`：算术核对 8 项（入组 vs 分析、组内合计、百分比
  分母、CI 与 p、均值差、事件数、基线均衡、随访时点）。
- `scripts/recheck.py`：独立复核——重抽原文、验引文、重放判级与极性、
  重放每条 key_result、重算总等级与队列，写 `/app/output/recheck.json`。
- `docs/SCALE.md`：量表定义、条目表、阈值、适用类型、限制与 v1.4.0
  五段增量定义。
- `docs/RESULTS.md`（v1.5.0）：结果抽取模式表、字面量校验、综合规则、
  纳入口径与第二阶段改写边界。
- `docs/RECHECK.md`：第二人 11 步复核流程（含极性、类型与 key_results 重放）。
- `docs/failure_notes.md`：真实失败与修复，§5 为 v1.5.0 抽取/综合审计。
- `examples/minimal/`：合成示例（illustrative），`example_result.json`
  为一次真实运行的示意输出。

v1.5.0 = v1.4.0 全部（评价行逐行一致）+ `key_results` + `证据综合`。
只依赖 `pdftotext` 与 Python 3 标准库；无网络访问；不提交预制答案；
不做定量合并、不给合并效应量。
