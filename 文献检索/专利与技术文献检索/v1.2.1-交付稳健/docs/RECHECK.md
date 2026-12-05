# 复核流程（第二个人拿到 result.json 与输入后）

前提：只有 `result.json`、`recheck.json` 与原始输入目录。不需要运行本技能即可人工复核；需要机器复核时跑：

```bash
python3 scripts/recheck.py --result /app/output/result.json --input /input
```

输出 `/app/output/recheck.json`（逐项 PASS/FAIL）并打印 `recheck: N/M pass`。任何 FAIL 同时写入 `result.status_notes.self_check`。退出码恒 0；是否放行由验收闸门决定。

## 8 步人工复核

| 步 | 看什么 | 对应字段 | recheck 检查项 |
| --- | --- | --- | --- |
| 1 | 数输入记录条数，对照 `entity_model.records`；每条记录在 `accounted[]` 有交代（命中或排除原因） | `records[]`、`accounted[]`、`entity_model` | R6b |
| 2 | 抽查号码：同一 `core` 全篇是否只有一个 `number_type`；查询侧号码是否不是 `unknown`；`61/…` 是否一律 `provisional` | `documents[].numbers[]`、`retrieval_results.queries[].numbers`、`number_conflicts[]` | R1、R1b |
| 3 | 对照归并：共享公开/授权/申请号核心的记录是否并成一个 `doc_id`；首页摘录是否没有单独占候选名次；候选与 hits 是否按 doc_id 一一对齐 | `documents[].record_ids`、`retrieval_results.candidates`、`queries[].hits` | R2、R7、R7b |
| 4 | 同族：每个 `simple_family` 是否有共享优先权号与两端 `file:line` 边；只共享申请人/IPC/发明人/题名的对是否落在 `near_misses[]` 而不是族里 | `families[]`、`priority_links[]`、`near_misses[]`、`observed_links[]` | R3、R3b |
| 5 | 法律状态：`legal_status[]` 是否只含专利；无官方摘录的行 `current_official_status` 是否为 null；冲突是否进 `status_conflict[]`；期限按 1995-06-08 分界手算一遍（如 1985-10-25 申请、1987-07-28 授权 → max(2004-07-28, 2005-10-25) = 2005-10-25） | `legal_status[].register_class/current_official_status/term_estimate`、`status_conflict[]` | R4、R8b、R8c |
| 6 | 引文：按 `locator` 打开源文件对应行，核对 `claims[].quote`、`events[].quote`、`families[].evidence[]` 是否逐字（空白归一后）；OCR 边界标记是否原样在引文里 | `claims[]`、`legal_status[].events[]`、`families[].evidence[]`、`claim_extraction[]` | R5 |
| 7 | 结论：每条查询的 `facts` 数字是否与结构化数据一致；`conclusion_grade` 是否符合 A/B/C 规则；`coverage_matrix` 五面与 facts 是否同一份计数；`cannot_support` 是否覆盖缺失项；`guards` 计数是否存在 | `answers[]`、`coverage_matrix`、`guards` | R6a、R6d、R8d |
| 8 | 效率与契约：`efficiency` 三个计数手算（专利记录×6 + 技术记录×2；Σcovers；actions/检查数）；`human_review_item_count` 是否等于队列长度；`output_contract` 键是否齐全、无 FILL/PLACEHOLDER；`case_id` 是否与输入一致 | `efficiency`、`review_queue[]`、`output_contract` | R6c、R8a |

## 判定口径

- 全部 PASS 才算「可核对交付」；任何 FAIL 都应在 `status_notes.self_check` 里能看到原因。
- 两跑一致性：同一输入连跑两次，`documents[].doc_id` 集合、`families[].members`、`answers[].conclusion_grade` 与 `conclusion` 必须逐字一致（时间戳字段除外）。
- 本流程不依赖运行环境联网；所有证据都在输入文件与 result.json 内。
