# 第二人复核流程（RECHECK）

拿到一份 `result.json` 与原始文献后，第二个人不需要重跑整个 Skill，
按以下 8 步即可逐条复核并复现同一判断。每一步对应 `scripts/recheck.py`
的一项自动检查；自动检查之外的判断点也在此写明。

1. **对号**：确认 `case_id` 与 `sources[]` 列出的文件就是手头文献，
   `检索结果.candidates[]` 的 kept/reason 与实际可读性一致。
   （recheck：source 文件必须找得到，找不到该行记 FAIL。）
2. **抽文本**：`recheck.py` 用 `pdftotext` 重新抽取原文，不复用运行时的
   任何缓存；扫描件无文本层时所有行必须是 不可评价。
3. **验引文**：逐行取 `rows[].quote` 与 `rows[].locator`
   （file/page/line/section/table），回到原文该页该节确认句子真实存在。
   （recheck：归一化空白与引号后逐行比对，页码不符但全文找得到会注明。）
4. **重放判级**：按 `rule_id` + `threshold` 重放该行规则——
   明确存在 的引文必须含「未实施/开放标签/由研究者分配」类句子，
   未见迹象 必须含保护句，证据不足(absence) 必须含「未报告/未描述」句。
   （recheck 用自带的重放表做 grade–quote 一致性，不复用判级代码。）
5. **验算 calc 行**：每条 `calc` 给出 a、b、op、tolerance、verdict 与两处
   原文片段，手工重算一次（如 入组 120 vs 分析 96）。
6. **重算总等级**：只看适用 bias_risk 行，按
   `scale.overall_threshold` 重新汇总，与 `overall.level` 比对。
   （recheck：独立实现同一阈值规则并比对。）
7. **重算复核队列**：把 可能存在/证据不足/不可评价/conflict 的行数一遍，
   与 `human_review_item_count` 比对；确认每条队列项有 `opens`。
8. **读 verification 与 scale_effects**：`quotes_verified/quotes_checked`
   应接近 1，`quotes_rejected` 是合并阶段被丢弃的 agent 引文；
   `scale_effects` 里每条 abstract_downgrade/absence_not_risk 都有前后
   等级与双引文，可逐条确认规则确实改变了等级。
9. **重放极性自检**（v1.4.0）：对每条 bias_risk 决定性行，先看引文极性
   是否与等级矛盾——判 未见迹象 的引文若含风险词、或判 明确存在 的引文
   若含保护词且无风险词，复核人应标记并要求降为 证据不足。
   （recheck 独立重放 `_replay_polarity`，每篇记 PASS/FAIL 到
   `grade_quote` 行；判级侧 `_polarity_selfcheck` 已先降级，这里验证
   降级确实发生、且无残余矛盾行。）
10. **重放类型二次读数**（v1.4.0）：取 `appraisal.study_type_check` 的
    primary/secondary 两套类型读数与其引文，回到原文标题/摘要与方法/结果
    各核一遍；agree=false 时必须看到 kind=`type_conflict` 的 conflicts
    条目保留双引文。`recheck` 不重算类型，只要求该条目存在且有引文。

`recheck.py` 运行后写 `/app/output/recheck.json`（逐行 PASS/FAIL 与
汇总），并向 stdout 打印 `recheck: N/M pass`。FAIL 不为 0 时数量同时
写进 `状态说明.self_check.recheck_failed`，退出码恒为 0。
