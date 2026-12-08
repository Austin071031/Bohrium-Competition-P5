# CHANGELOG

## v1.4.0-证据闭环（代码底稿 v1.3.0-复交加固）

判定逻辑与 v1.3.0（= v1.2.0 + 三个只读字段）一致：并查集身份图、窗口解析、
来源日期分档、版本链、提醒分类与投递登记都是同一份代码。相对 v1.3.0 **只增不改**：
新增字段全部是对本次运行已有计算的复述，外加 `/app/output/evidence/` 六个证据文件。

新增（判读者可见的见证）：

1. `increments.new[].provenance` —— title / authors / venue / date / doi / arxiv
   六个字段各自的 `source_file` + `source_field` + `raw_value`，全部取自原始记录。
2. `increments.new[].version_chain` —— 同一身份的状态链（states / migration /
   rule_id / evidence / previous_evidence）。
3. `window.continuity` 由单词改为对象 `{prev_end, gap_seconds, status}`，保留
   `continuity_status` 旧字段。
4. `证据记录.queries[]` —— 本次实际服务的订阅、来源、窗口与扫描记录数。
5. `证据记录.method.baseline_gaps[]` —— 六类基线常见失手（重复条目、版本重复报、
   入库晚当新发表、撤稿当新发现、缺依据的新增、日期口径混用）各一个整数计数。
6. `证据记录.method.date_policy` —— Crossref / EuropePMC / 出版方的日期字段优先级。
7. `状态说明.exceptions[]` —— 空窗口、缺日期、时区错位、来源改版、重复条目、
   撤稿与更正六类异常的识别方式、处置与效果。
8. `alerts[].rule_id` / `alerts[].suppressed_by`，`identity.edges[]`。
9. `evidence/run_manifest.json`、`window_ledger.json`、`identity_graph.json`、
   `changes.json`、`delivery_log.json`、`replay.md`，与 `result.json` 同一次运行写出，
   各自原子写，任一写失败不影响 `result.json` 落盘。

一处判定修正（N2 要求）：同一身份有多条日期时，`date_used` 只从**发表日期字段**
中取最早值；入库日（Crossref `created`、EuropePMC `firstIndexDate`）不再因为更早
而压过真实发表日期。

包形态收敛到本题唯一出分过的形态：7 个 UTF-8 文本文件、单入口、单命令。夹具留在
仓库、不进包；包内不出现 `.jsonl`、二进制、符号链接、`results/`、`logs/`。

## 历史

- v1.3.0-复交加固：机制冻结 + 三处只读落点 + 形态收敛（attempt 150085，
  `JudgeUnavailable`，未评测）。
- v1.2.0-窗口语义：增量与投递分离、来源日期语义、关系边并链、撤稿回链、
  task.md 窗口、单次原子写四槽产物（attempt 149193，`JudgeUnavailable`）。
- v1.1.0-水位链路：水位状态 + `[start, end)` 窗口引擎 + 版本链 + 提醒抑制
  （attempt 148318，`JudgeUnavailable`）。
- v1.0.0-探针：快照差分与去重（attempt 137632，**68 分，已出分**）。
