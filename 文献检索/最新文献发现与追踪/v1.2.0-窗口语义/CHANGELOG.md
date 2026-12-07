# CHANGELOG

## v1.2.0-窗口语义（以 v1.1.0-水位链路 为代码底稿）

v1.1.0 在评测阶段判官未启动（`JudgeUnavailable`，未形成分数），从未被评测。
本次不原样复交，逐条修掉六处在真实案例上会直接判错或自伤的设计：

1. **增量与投递分离（C1）**。原先命中去重/投递登记的身份会从 `alerts` 里消失，
   增量又依赖 `/app/work` 旧状态，连续重复运行会交出「无新增」的空清单。现在
   `increments` 与 `alerts` 只由输入决定，状态只改变 `delivery_log[].action`
   （`deliver` / `already_delivered`）。同一输入重跑，`increments`、`alerts`
   逐字节一致；删掉状态目录后重跑仍一致。
2. **来源日期语义（C2）**。原先一个通用 `parse_date` 把 `created`（Crossref 入库
   时间）当作发表日期，会整批判错窗口。现在按来源分档取发布日期（Crossref
   `published-print` > `published-online` > `issued`；EuropePMC
   `firstPublicationDate` > `electronicPublicationDate` > `pubYear`；出版方
   `datePublished` > ... > `coverDate`），入库时间只降级使用并标
   `date_degraded`。每条候选产出 `date_used` / `date_field` / `date_source`。
   字段表见 `resources/source_fields.md`。
3. **关系边并链（C3）**。原先身份只靠共键，预印本与正式版 DOI 不同就断链。现在
   用并查集：`EDGE-DOI`、`EDGE-ARXIV`、`EDGE-RELATION`（`relation.is-preprint-of`
   / `has-preprint` / `is-revision-of` 等显式字段）、`EDGE-TITLE-AUTHOR-YEAR`
   （标题规范化相同 + 首作者姓相同 + 年差 ≤1）。灰区不合并、进 `review_queue`；
   `merged_duplicates = 记录数 − 身份数`。
4. **撤稿通知回链（C4）**。原先只认一个布尔 `retracted`，撤稿通知
   （Crossref `update-to[].type=retraction`、EuropePMC
   `pubType=retraction of publication`）会被当成新文献推送。现在识别通知型记录并
   回链被撤工作：首到即撤稿/通知进 `excluded`（`CHAIN-EXCLUDE`，`reason` 区分
   `retracted_on_arrival` 与 `notice_on_arrival`），已见条目出
   `retraction_notice`，更正独立成 `correction_notice`。
5. **窗口来源扩展（C5）**。原先只在 `case.json` 有 `window` 时生效，窗口写在
   `task.md` 正文时静默退回「无窗口」。现在解析顺序
   `case.json` → `task.md` 正文（ISO 日期、括号区间、中文「时间窗/本期/截至」
   等）→ 状态水位 → unknown，来源写进 `window.source`，未知时明确降级为
   `status=partial`。
6. **产物可判读、单次原子写（C6）**。原先先写 partial 再原地升级、深嵌套、字段名
   是内部代号、`json.dump` 未禁 `NaN`。现在单次原子写（临时文件 +
   `os.replace`），`allow_nan=False` / `ensure_ascii=False`，顶层加 `追踪摘要`
   计数器块，每条候选固定四槽（`identity` / `window_slot` / `prior_slot` /
   `decision_slot`），`状态说明` 附计数恒等式字符串，`--verify` 独立重算。

失败路径：任何异常都在顶层捕获，仍写出完整 `result.json`、`status=partial`、
退出码 0；部分失败不静默，写进 `状态说明.incomplete` / `degraded_sources`。
