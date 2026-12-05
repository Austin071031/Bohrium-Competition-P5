# 第二人复核流程（RECHECK）

拿到一份 `result.json` 与原始文献后，第二个人不需要重跑整个 Skill，
按以下步骤即可逐条复核并复现同一判断。每一步对应 `scripts/recheck.py`
的一项自动检查；自动检查之外的判断点也在此写明。

1. **对号**：确认 `case_id` 与 `检索结果.candidates[].source.locator` 列出的
   文件就是手头文献；`sources[]` 的 file/kind 与实际输入一致。
   （recheck：source 文件必须找得到，找不到记 FAIL。）
2. **抽文本**：`recheck.py` 重新抽取原文，不复用运行时的任何缓存；扫描件
   无文本层时所有行必须是 不可评价。
3. **验引文**：逐行取 `rows[].quote` 与 `rows[].locator`
   （file/page/line/section/table），回到原文该页该节确认句子真实存在；
   `quote_b` 同样核验。`检索结果.candidates[].screening.quote` 与
   `relevance.quote` 也回到来源文件核对。
   （recheck：归一化空白与引号后逐行比对，页码不符但全文找得到会注明。）
4. **重放判级**：按 `rule_id` + `threshold` 重放该行规则——明确存在 的引文
   必须含「未实施/开放标签/由研究者分配」类句子，未见迹象 必须含保护句，
   证据不足(absence) 必须含「未报告/未描述」句。v1.3.0 的保护句规则族
   （随机化/分配隐藏/盲法/样本量/失访/预设结局/利益冲突/数据可得）在
   recheck 里有镜像副本。
   （recheck 用自带的重放表做 grade–quote 一致性，不复用判级代码。）
5. **极性自检**：对 bias_risk 行重放 v1.3.0 的判级—引文极性检查——引文含
   风险信号却判 未见迹象，或引文含保护句却判 明确存在，都必须已被降为
   证据不足；仍有残留直接 FAIL。
6. **验算 calc 行**：每条 `calc` 给出 a、b、op、tolerance、verdict 与两处
   原文片段，手工重算一次（如 入组 120 vs 分析 96；基线差 vs 均衡声明；
   声称随访 12 个月 vs 只报 3 个月）。
7. **重算总等级与区间**：只看适用 bias_risk 行，按
   `scale.overall_threshold` 重新汇总，与 `overall.level` 比对；再按
   `interval_grading` 把未决行按最好/最坏情形代入同一阶梯，与
   `overall.bounds` 的 optimistic/pessimistic 端点比对。
   （recheck：独立实现同一阈值规则与区间端点并比对。）
8. **重算复核队列与决定性比例**：把 可能存在/证据不足/不可评价/conflict 的
   行数一遍，与 `human_review_item_count` 比对；确认每条队列项有 `opens`。
   用非 证据不足/不可评价 行数 ÷ 全文本总行数重算 decisive_ratio，与
   `summary.decisive_ratio` 比对。
9. **读 verification、scale_effects 与 adjudication**：
   `quotes_checked/quotes_verified` 应接近 1；`grade_quote_conflicts` 是
   极性自检发现的矛盾数（应为 0 或已在 conflicts 里说明）；scale_effects
   里每条 abstract_downgrade/absence_not_risk 都有前后等级与双引文；
   `adjudication[]` 的分歧、裁决与 scale_amendment 与 conflicts 对应。
   `metadata_check[]` 的 match/mismatch/not_available 与声明值/响应值/原文
   句子逐一核验（mismatch 不覆盖原文）。

`recheck.py` 运行后写 `/app/output/recheck.json`（逐行 PASS/FAIL 与汇总），
并向 stdout 打印 `recheck: N/M pass`。FAIL 不为 0 时数量同时写进
`状态说明.self_check.recheck_failed`，退出码恒为 0；夹具与合成案例上必须
FAIL = 0 才允许提交。