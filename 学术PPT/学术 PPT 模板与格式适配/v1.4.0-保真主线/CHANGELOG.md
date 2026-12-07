# CHANGELOG

## v1.4.0-保真主线

- 代码父本与评分父本：**v1.1.0-补齐主产物**（attempt 140040，第五期最高终分 62.3333）。整份代码复制自 v1.1.0，引擎路径、函数签名、主题/母版/版式字节继承、占位符原地替换、字号阶梯与溢出进备注、图片 contain/noChangeAspect、原生表格移植、导出与记录全部不变。
- 唯一改变 deck 内容的下注：**保真叙事重组**，替换 `plans_from_sources` 的分组装页逻辑。
  - 句子按材料中出现顺序排列（`collect_sources` 的 path+locator 顺序），不再按问题/方法/结果/图表/限制/结论分桶。
  - 目标页数 $N$（`slide_bounds` 的 exact；只有 max 时取 min(max-1, 句数)，无上限时按 3 句/页自然页数），内容页 $N-1$；$M$ 句按 $\lceil M/(N-1)\rceil$ / $\lfloor M/(N-1)\rfloor$ 前余后均分配，单页句数硬上限 4 句，超出的原句进该页备注与证据映射。
  - 只有 $M<N-1$（材料实在不够）时才写 gap 页，文案与 v1.1.0 的诚实口径一致；不再出现「前面页塞 3 句、后面页是空壳」的分布。
  - 标题优先取该页首句所属的材料小节标题（markdown `#`/`##` 头；PDF 里的编号小节头与「摘要/引言/方法/结果/讨论/结论/Abstract/Introduction/…」类整行，整行 ≤60 字符且不以句末标点结尾）；否则取首句前 20 字（zh）/前 48 字（en）逐字截断，截到最近的子句分隔符，截段 ≥8 字（zh）/≥4 词（en），不以虚词或标点收尾；都不满足才退回角色标签。标题与正文同过数字守卫。
  - 图表页标题用原文图注逐字句；图号↔图片绑定逻辑不变。封面沿用 `paper_title`，作者/出处写 notes，不新造。
  - `speaker_notes` 每页先给一句结构性过渡（只引用结构角色，无事实无数字），随后是该页原句与 `file:locator`。角色仍逐句标注，写进 notes 与 `evidence_map`，四要素逐页可查；全册缺失的要素如实写进 `uncertainty`，不为凑要素编造。
- 只进记录、不改 deck 内容的增补（从 v1.2.0 挑选）：`brief`（audience/minutes/slide_count_requested）写入 `slides.json`/`result.json`；`render_report.json` 增加 `pages[]`（slide_index、可见词在对应 PDF 页文本的覆盖比例、缺失词 ≤8、PNG 是否存在）与 `role_coverage`；`write_zip` 固定时间戳，同一输入三次运行 `deck.pptx` 字节一致。
- SKILL.md 工作流压到三步（run → 读 check_report → 不行才 finalize），并写明 **不需要 Agent 起草任何页内容**，`run` 全程零模型请求。
- 明确不做：不引入 v1.2.0 的行数收束/行距阶梯/标题对齐，不引入 v1.3.0 的 prepare/compile/`slide_plan` 与转述放宽、OCR 全页改动，不做第四期六个版式单点。

## v1.1.0-补齐主产物

- 相对父版本 v1.0.1-打包修复（与 74063 字节同源），新写进主产物的行为只有一条：**起始稿里的原生表格（`a:tbl`）移植**。
  - `deck_plans` 捕获起始稿里 `<p:graphicFrame>` 内的 `<a:tbl>`，放进 `plan["tables"]`。
  - 新增 `transplant_tables`，把表格 graphicFrame 按 contain 放进模板页的图位，重新编号 `cNvPr` id，行、列、单元格数字原样保留，不压平为文本、不另画。
  - `place_images` 在图表移植之后调用 `transplant_tables`。
  - `selftest` 增加一个含原生表格的用例，断言 `a:tbl` 与表格内唯一数字 `0.427` 保留。
- 其余行为不变：主题/母版/版式字节继承、占位符原地替换、字号阶梯与溢出进备注、图片 contain/noChangeAspect、页脚日期页码保留、evidence_map 带 file:line、PDF/PNG 渲染与记录。
