# v2.0.0-锚点语境账本

父版本：`v1.0.0-锚点证据账本`（attempt 164105，69.6667 分，rank 14）。同方向继续优化提分，保留
锚点发现与证据账本重心，补足语境窗口、作者范围、跨学科保护规则与门禁。

- 上下文升级：每个候选记录 `context_window`（前后各 2 段，共 5 段）、`section_context`（最近
  章节标题或结构标签）、`anchor_sentence`（锚点所在句）；判据可回看长程上下文。
- 作者范围与锁定：新增 `--author-scope` 与 `input.json` 的 `author_scope` / `edit_scope`，同时
  识别 Word 正文中未高亮的作者范围/锁定说明（`word_scope_notes`）；只锁定被点名的候选或
  `第 N 段`，输出 `scope_locked_keep`，门禁拦截对锁定段的 `应修改`。
- 保护规则扩展：新增 `ethics_boundary`（伦理审查/知情同意/匿名化/价值中立）、`theory_framework`
  （理论框架/分析概念）、`research_design`（研究命题/抽样/编码/饱和）三类受保护线索，覆盖社会学
  项目论证类候选；保护优先于连接词、比较句等形式触发。
- 引导语与强保护：`packaging_lead_in` 增加“首先/其次/第一…第六”等序数引导语；若引导语之后的
  命题承担定义/适用条件/方法顺序/伦理/理论/研究设计等强保护功能，则改判 `应保留` 并在
  `contextual_function` 说明，防止删改削弱命题。
- 过度外推细分：新增 `overextended_causality`（观察性/相关性设计中的“直接导致/必然导致/充分
  说明”等）；已有 hedged 的因果表述判 `hedged_causal_explanation` 应保留；`--context-note` 与
  `context_note` 可作为设计证据参与外推判定。
- 枚举组门禁：成组段内枚举（`candidate_groups`）始终标注 `numbered_structure`，门禁拦截对成组
  枚举的 `应修改`，保留 `navigation` 与 `reference_boundary` 说明。
- 锚点发现修正：未高亮的作者范围说明中出现的候选编号不再劫持该候选的锚点；同一编号同时出现在
  非高亮说明与高亮段落时优先取高亮段落。
- 交付与复现：新增 `/app/output/run_record.json`（版本、输入 case 与 Word 的 SHA-256、配置、
  状态、不确定性、输出清单）；判断字段新增 `contextual_function_zh`、`protected_content_notes`、
  `task_role`、`observed_feature`、`context_window`、`section_context`；对受保护功能一律
  `task_role=preserve_protected_function`；Agent 将基线应修改项保守保留时规则标注为
  `agent_conservative_keep`，不虚报修改规则。
- 本地合成示例（非 C01–C03，非 P01）端到端自测 100 项断言通过：默认样例、门禁翻转、范围收窄、
  缺失原稿、仅高亮发现、观察性处方、社会学多学科语境、作者范围锁定、Word 正文锁定、成组枚举
  门禁。
- 仅 Python 3.8+ 标准库，无第三方依赖；不含任何令牌或凭证；不重写原稿、不扩大候选范围。
