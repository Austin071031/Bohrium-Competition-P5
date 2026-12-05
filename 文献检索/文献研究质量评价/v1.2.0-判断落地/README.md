# literature-study-quality（v1.2.0）

量表驱动的文献研究质量评价 Skill：把本地文献转成「维度—判断—证据—
等级」评价表，每条判断带页码/章节/表号定位与可重放的规则编号，总等级
由偏倚行机械汇总，需要人看的条目进复核队列。

- `SKILL.md`：触发场景、一条命令、两段式调用、异常处置、限制。
- `scripts/run.py`：三段式编排（确定性兜底 → agent 阅读 → --finalize
  合并校验）。入口固定 `python3 /skills/weekly-skill/scripts/run.py`。
- `scripts/extract.py`：PDF/MD/TXT → 页/行/章节/表定位文本。
- `scripts/appraise.py`：local-study-quality-v1 量表、类型识别、判级、
  总等级、复核队列、scale_effects。
- `scripts/checks.py`：算术核对（入组 vs 分析、组内合计、百分比分母、
  CI 与 p、均值差、事件数上限）。
- `scripts/recheck.py`：独立复核——重抽原文、验引文、重放判级、重算
  总等级与队列，写 `/app/output/recheck.json`。
- `docs/SCALE.md`：量表定义、条目表、阈值、适用类型、依赖与限制。
- `docs/RECHECK.md`：第二人 8 步复核流程。
- `docs/failure_notes.md`：三条真实失败与本版修复。
- `examples/minimal/`：合成示例（illustrative），`example_result.json`
  为一次真实运行的示意输出。

只依赖 `pdftotext` 与 Python 3 标准库；无网络访问；不提交预制答案。
