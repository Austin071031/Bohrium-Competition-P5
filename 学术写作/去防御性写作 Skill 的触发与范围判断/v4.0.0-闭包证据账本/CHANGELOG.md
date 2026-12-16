# Changelog

## v4.0.0 (2026-12-16) — 闭包证据账本

父版本：`v2.0.0-边界路由`（attempt 162919，75.3333 / 100）。上一版 `v3.0.0-边界路由升级`
（attempt 165892）仍是纯路由分类器前向输出，得分与 v2.0.0 相同（75.3333），说明仅改路由正则
无法提升 S（复现记录/过程）与 V（对基线的实际增益）。本版改为完全不同的优化方向：

- **哈希锚定材料账本**（`scripts/ledger.py: build_ledger`）：把 `materials/` 下文本/JSON 切为
  `P01`… 段落块，每块记 `id=file#paragraph`、`file:line`、`role`（source/quote/editor）与完整
  SHA-256 / sha16，写入 `evidence_ledger.json`，任何结论可离线复算。
- **逐交付物闭包**（`closures.json`）：每个交付物绑定授权块集合、版本、范围、目标语言、交付长度、
  标记要求与响应预算，而非只输出标签。
- **确定性候选认证**（`compose_deterministic`）：`verbatim_quote` 输出逐字原文；
  `dehedge_clean` 走子句级有界清理并候选回退，优先零 fail 零 warn 候选；`clarify` 只输出澄清问句。
  每条候选的约束核验结果（pass/warn/fail + repair）全部留档，无零 fail 候选时 `certified=false`
  并列出 `unresolved_violations`。
- **统一约束表**（L4）：K1 数字（排除 P02 段落标签）、K2 单位、K3 标记（仅用户要求时强制）、
  K4 否定/限定平衡、K5 完整长度与句数（防摘要式翻译）、K3 范围外尾句存活、澄清纯度 Q1–Q3、
  判断 J1–J2、预算 K9。
- **成文约束**（`compose_brief`）：为 `faithful_translate` / `judgment_only` / `explain` / `draft`
  输出必保数字、单位、限定词与 do/do_not，附授权 `source_text`，让 Agent 直接依据锁定块成文。
- **成文后复核**（`--replies`）：对 Agent 写的回复跑同一张约束表，输出 `reply_audit.json` 与
  逐项修复提示；不通过的回复不得直接交付。
- **逐轮交互协议**：新增 `--request` / `--attachment` / `--turn-id` 单轮模式，历史累加在
  `/app/work/turn_history.json` 且只在本案例内；**不读取** `requests.json` 或 `case.json` 中的未来轮次；
  stdout 打印可直接照抄的认证回复或成文约束摘要。兼容官方 `input.json` 的 `requests` 指针与
  `materials/` 形状，修复此前 `requests: "materials/requests.json"` 被当作请求文本误解析的缺陷。
- **修复对象/版本/标记误判**：
  - `verbatim_quote` 只有对象为意见/引文/原话时才取 quote 角色文件，照录段落 `P02` 仍取 `source.txt`；
  - “不要改稿”中的“改稿”不再被识别为对象；
  - 未要求保留 `P01/P02` 时不再产生 K3 标记告警，同语言清理不再误设目标语言；
  - 中文候选清理后把源文分隔符并入下一句的回归问题，改为保留 `truncated_tail` 逐字拼接与核验。
- 自检扩展到 69 条断言，新增官方 `input.json` 形状、单轮 `--request`、逐轮历史累计与摘要只显示本轮。

## v3.0.0 (2026-12-16) — 边界路由升级

- 子句级清理引擎、否定词/判断题防误报、引文+改稿同轮拆分、角色化版本解析、忠实/判断诚实标 `partial`；
  自检 46 条。得分仍为 75.3333（与 v2.0.0 相同），故本方向被取代。

## v2.0.0 (2026-12-15) — 边界路由

- 动笔前路由 action/object/version/scope，逐交付物 `dehedge_trigger`，含糊则澄清；自检 27 条。

## v1.0.0 — 探针

- 最小触发与范围判断骨架。
