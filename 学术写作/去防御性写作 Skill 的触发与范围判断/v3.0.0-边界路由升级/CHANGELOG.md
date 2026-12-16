# Changelog

## v3.0.0 (2026-12-16) — 边界路由升级

父版本：`v2.0.0-边界路由`（attempt 162919，75.3333 / 100）。

- **清理臂真正执行子句级清理**：复用并扩展子句引擎（`scripts/hedge.py`、`scripts/hedge_patterns.py`），
  `dehedge_clean` 不再只归空白——纯防御句整句删除，混合句只删防御性子句，句首空泛填充语
  （“需要说明的是”“可以认为”“值得注意的是”）只删引导语并保留其后事实与限制，防御措辞与数字/边界
  同处不可分子句时整句保留并记未解决；每处改动输出 `changes`（disposition / sentence / after / basis）。
- **修复中文分句丢空白 bug**：`split_sentences` 在中文句号后未跳过换行，导致按段落标记的 P02 被并成一段而漏清；
  已跳过空白并回归验证。
- **动作判定防误报**：否定动作词（“不要清理”“不必改写”“先别改”）先屏蔽再匹配；判断题
  （“应不应该清理？”“该不该删？”）归 `judgment_only` 而不是清理；主题词“防御性表达”本身不构成授权；
  新增 `explain`（解释/概念）动作与译文清理（翻译 + 明确清理）分支。
- **多交付物拆分增强**：除 `A/B` 与 `①②` 外，新增引文/共同作者意见（照录）与拟入稿正文（清理）同轮拆分，
  以及相邻句子不同动作的归并拆分；子交付物按共享父动词继承翻译动作（`classify_in_context`）。
- **版本角色解析**：按动作与对象选择角色文件——照录/意见优先 coauthor/note/quote，清理/起草优先
  source/draft/manuscript；「最初/原版」「原稿」优先原稿角色文件而非最新附件；新增 `--request/--attachment`
  单轮命令行路由。
- **忠实/判断/解释由模型成文**：脚本不再用源文冒充译文；记录 `source_text`/`source_excerpt`、`source_locator`
  （`file:line`）、`requires_model_composition=true` 与逐条 `instructions`，诚实标 `partial`。
- **单段交付与范围分离**：`只给一段译文` 记 `delivery_length=one_paragraph` 而 `scope=full`；
  `只改首句` 记 `first_sentence`。
- `--through-turn` 支持逐轮不预读；`response.md` 仅写确定性交付，模型轮次不写猜测稿。
- 自检扩展到 46 条断言，新增合成示例 `examples/synthetic/`（五轮，含引文+改稿同轮、A/B 双用途、含糊追问、
  锁定最初版本、切换编辑新版本）与 `output.sample/`。

## v2.0.0 (2026-12-15) — 边界路由

- 上游方向：动笔前路由 action/object/version/scope，逐交付物 `dehedge_trigger`，含糊则澄清。
- 27 条断言自检；合成四轮示例。

## v1.0.0 — 探针

- 最小触发与范围判断骨架。
