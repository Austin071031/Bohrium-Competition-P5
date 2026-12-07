# CHANGELOG

## v1.3.0-复交加固（以 v1.2.0-窗口语义 为代码底稿，判定逻辑冻结）

v1.2.0 在评测阶段判官未启动（`JudgeUnavailable`，未形成分数），从未被评测。
在没有任何评测反馈的情况下再改判定逻辑，只会把唯一被验证过能出分的那条链路也
赌进去；因此本版**不改判定**，只做三件事。

### 1. 机制冻结

`run.py` 由 v1.2.0 逐字复制后只做加法。与 v1.2.0 的 diff 中被删除的行只有 5 行：
模块 docstring 的版本行、`build_candidate` 的签名、它的调用点、`assemble` 里的
`"window": window`（改为 `window_public`）、`emergency_payload` 里 boundary 的一行。
并查集身份图、`resolve_window`、`extract_date` 的来源分档、`classify_identity`
的判定顺序、`ALERT_KINDS`、投递登记与 `--verify` 的重算全部逐字节保留。

### 2. 三处只读落点（只加字段，不加判定分支）

1. **`检索结果.window.coverage`**：`{"sources_seen", "sources_missing", "records",
   "identities"}`。`sources_missing` = `case.json` 声明的来源（`sources` /
   `source_kinds` / `declared_sources` / `indexes` / `databases`，或
   `materials` / `subscription` 下同名键）减实际解析到的 `source_kinds`；没声明写
   `[]`。`records` 与 `identities` 分别复述 `追踪摘要.candidates_scanned` 与
   `counts.current_identities`。只挂在 `检索结果.window`，`run_record.window`
   仍是不含 `coverage` 的原对象，所以 `run_id` 不变。
2. **`increments.new[].novelty_basis`**：三行固定句式。
   `window` = `date_used` 取自 `date_field`（`date_source`）及在 `[start, end)`
   下的归属；`snapshot` = `prior_slot.matched=false` 与被检索过的快照侧身份键数量；
   `identity` = `key_rule` 与并成一条身份的本地记录数。全部是 `window_slot` /
   `prior_slot` / `key_rule` 的复述。
3. **`证据记录.method.boundary.differences`**：三个对照对象各一条计数事实
   `{"object", "difference", "count"}`，计数分别取 `already_seen`、`excluded`、
   `merged_duplicates`。原有 `boundary.comparison_objects` 保持不变。

### 3. 打包与提交形态（收敛到已验证出分过的那一类）

技能载荷仍为 7 个 UTF-8 文本文件；提交包的 zip 里**只有 `outputs/` 那 7 个文件**，
不再带 `arm_manifest.json`、`traces/`、`logs/`、`results/`、`src/reproduce.py`、
`Dockerfile`、`requirements.txt`、`characterization.json`、`execution/run.log` 这类
附加物（上一份 17 个文件的包并未带来任何好处，只增加入站要处理的物件数）。轨迹只
通过 `playground submit --raw-messages <trace>` 传入，包里不放轨迹副本。

失败路径与 v1.2.0 相同：任何异常都在顶层捕获，仍写出完整 `result.json`、
`status=partial`、退出码 0。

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
