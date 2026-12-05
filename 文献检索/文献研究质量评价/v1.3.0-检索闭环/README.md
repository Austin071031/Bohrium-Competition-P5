# literature-study-quality（v1.3.0-检索闭环）

量表驱动的文献研究质量评价 Skill：检索本地语料（查询日志 / Crossref 风格
响应 / 引用图 / 全文），输出可追溯的候选集、排序/筛选依据与遗漏说明，并把
全文文献转成「维度—判断—证据—等级」评价表——每条判断带页码/章节/表号定位
与可重放的规则编号，总等级含 `bounds` 敏感性区间，需要人看的条目进复核队列，
分歧进裁决记录。

- `SKILL.md`：触发场景、三条快速开始、检索契约、区间分级、裁决、自检与限制。
- `scripts/run.py`：三段式编排（确定性检索+判级兜底 → agent 阅读 → --finalize
  合并校验），`--self-check` 跑包内断言，`--policy generic` 供本地对照。
  入口固定 `python3 /skills/weekly-skill/scripts/run.py`。
- `scripts/retrieve.py`：检索层——研究问题/范围/查询/候选/筛选（include/
  exclude/unsure）/排序/迭代/遗漏六类 gap + 元数据核验 + missing/access。
- `scripts/extract.py`：PDF/MD/TXT → 页/行/章节/表定位文本。
- `scripts/appraise.py`：量表、类型二次复核、判级、区间分级（bounds）、
  极性自检、复核队列、scale_effects。
- `scripts/checks.py`：算术核对 8 项（入组 vs 分析、组内合计、百分比分母、
  CI 与 p、均值差、事件数上限、基线失衡、时点缺失）。
- `scripts/recheck.py`：独立复核——重抽原文、验引文、重放判级与极性、重算
  总等级/bounds/队列/decisive_ratio，写 `/app/output/recheck.json`。
- `scripts/contrast.py` + `scripts/generic.py`：同批输入 full vs 泛化摘要
  的本地对照（`docs/GAIN.md`）。
- `docs/`：SCALE、RECHECK、GAIN、BOUNDARY、REVIEWER_MAP、CASES、
  failure_notes 共七份。
- `examples/`：三个合成案例 case_a（检索日志+响应+引用图+全文）、case_b
  （仅全文，语料筛选降级）、case_c（元数据冲突+缺标识符）；全部标
  illustrative。
- `tests/selftest.py`：进包自检，对三案例断言检索块/裁剪/决定性比例/区间/
  裁决/recheck/两跑一致性。

只依赖 `pdftotext` 与 Python 3 标准库；无网络访问；不提交预制答案；包内无
`.pyc`/`__pycache__`/符号链接。