# 评审导览（REVIEWER_MAP）

本表只写「评分点 → 产物位置 → 复跑/复核命令」，不写自评分、不写「本项应得 X 分」。
产物默认位于 `/app/output/result.json`（JSON 路径按 `output_contract` 键展开）。

| 评分点 | 产物位置（文件 + JSON 路径） | 复跑/复核命令 |
| --- | --- | --- |
| 任务完成度 | `SKILL.md`；`result.json → 检索结果{research_question, scope, queries, candidates, ranking_or_filter, iterations, gap_notes, counts}` | `python3 scripts/run.py --case /input/case.json --input-root /input --work /app/work --output /app/output/result.json` |
| 结果正确性 | `result.json → 证据记录.appraisal[].rows[].quote|locator`；`证据记录.metadata_check[]`；`证据记录.appraisal[].study_type_check` | `python3 scripts/recheck.py --result /app/output/result.json --input-root /input --out /app/output/recheck.json` |
| 结果完整性 | `result.json → 证据记录.appraisal[].coverage_matrix{family:{applicable,judged,abstained,decisive_ratio}}`；类型检查点行（`type_scope != fixed`） | `python3 scripts/run.py --self-check` |
| 结果可核验性 | `locator`(file/page/line/section/table)+`rule_id`+`threshold`；`docs/RECHECK.md` | `python3 scripts/recheck.py --result /app/output/result.json --input-root /input` |
| 质量增益 | `result.json → summary{decisive_ratio, rows_decisive, calc_findings, grade_quote_conflicts}` | `python3 scripts/run.py --self-check`（断言 decisive_ratio ≥ 0.80） |
| 效率增益 | `result.json → 证据记录.appraisal[].review_queue[].opens`；`human_review_item_count` | `python3 scripts/recheck.py ...`（重算队列长度比对） |
| 增益可验证性 | `docs/GAIN.md` 对照表；`scripts/contrast.py`；`work/contrast.json` | `python3 scripts/contrast.py --case examples/case_a --work work` |
| 新增能力 | `证据记录.scale`（量表驱动）；`rows[].quote/locator`（证据锚定）；`overall.bounds`（区间分级）；`不可评价/弃权` | `python3 scripts/run.py --self-check`（bound/弃权断言） |
| 方法改进 | `证据记录.scale_effects[]`；`overall.bounds`；`证据记录.adjudication[]` | `python3 scripts/run.py --self-check`（adjudication ≥2 含 scale_amendment） |
| 创新证据 | `docs/BOUNDARY.md` 三类方案条目数对照表 | `python3 scripts/contrast.py --case examples/case_a --work work`；`run.py --self-check` |
| 调用与易用性 | `SKILL.md` frontmatter `description`；一条命令 | `python3 scripts/run.py --help`；空目录零参数跑通 |
| 运行稳定性 | `examples/` 三案例 + `tests/selftest.py`；两跑一致性 | `python3 scripts/run.py --self-check`；对照两次 result.json 除时间戳外一致 |
| 异常处理 | `状态说明.missing_metadata[]`、`access_limits[]`、`not_appraised[]`、`gap_notes[kind=unreachable/metadata_missing/access_limited]` | `python3 scripts/run.py --case examples/case_c/case.json ...`（case_c 覆盖缺元数据与权限） |
| 文档完整性 | `docs/SCALE.md`、`docs/RECHECK.md`、`docs/GAIN.md`、`docs/BOUNDARY.md`、`docs/failure_notes.md`、`docs/REVIEWER_MAP.md`、`docs/CASES.md` | 字段名与代码逐条对应（`grep` 可查） |
| 资源可复用性 | `scripts/`（run/extract/retrieve/checks/appraise/recheck/contrast/generic）+ `examples/`（3 合成案例）+ `tests/selftest.py` | `python3 scripts/run.py --self-check`（干净副本退出 0）；examples 均标 illustrative |
| 分享推广价值 | `docs/failure_notes.md`（五条真实失败）、`docs/CASES.md` | 每条含现象/原因/改法；不收录真实论文正文 |
| GitHub 公开链接 | 不提供 | 未写 `GITHUB_URL.txt`，仓库保持私有 |