# v1.4.0-预检修复与增量

## 提交

| 项 | 值 |
| --- | --- |
| 版本 | `v1.4.0-预检修复与增量` |
| Attempt ID | 166365 |
| 父版 | v1.3.0（attempt 163322，预检失败未出分）；实际出分最高 v1.2.0（attempt 161836，74 分） |
| 挑战 ID | `challenge-c6011c12` |
| 提交时间（北京时间） | 2026-12-16 16:35 |
| 提交时状态 | `submitted`；入站后评测（提交时 `evaluating`） |
| 得分 | **75.25**（已出分，`scored` / `final`，`scoreIsFinal: true`；出分时间 2026-12-16 17:23 北京时间） |
| 包 | `build/final-v140.zip`；bundle 25 条目 / 2,188,669 字节，sha256 `9e8f6417c49d85e412fa111f24dd774bdeb2a9e184c6c7a42bc4e27cfdf61eda`；技能载荷 13 个纯文本文件 / 175,125 字节；`native_trace/native_trace.jsonl` 恰好一份；配额 4/5 |
| 查询命令 | `playground status --attempt-id 166365 --json` |

<!-- platform-verbatim attempt=166365 -->
- 查询时间：2026-12-22 09:13（北京时间）
- status：scored；score：75.25；outcome：partial
- resultsJson.harbor_status：scored；resultsJson.non_scored_subtype：无此字段
- resultsJson.harbor_score：75.25；harbor_reward：0.7525；harbor_errors：0
- scoringState.scoreIsFinal：true；scoringState.state：final
- scoringDetails.summary：Received and graded in full. Solid — refine for a more complete and rigorous solution.
- execLog：无
- 出分时间（北京时间）：2026-12-16 17:23（updatedAt 2026-12-16T09:23:48+00:00）
- 提交时间（北京时间）：2026-12-16 16:35（createdAt 2026-12-16T08:35:43+00:00）
<!-- /platform-verbatim attempt=166365 -->

### 父版 v1.3.0 预检失败原因（已在本版修复）

attempt 163322 的 `execLog` 原文：`【未进入沙箱评测 · 格式不匹配（不扣次数）】提交格式不匹配（预检未通过）：outputs/examples/minimal/materials/example_slice.kgml 属于不支持的文件类型（unsupported Skill resource: example_slice.kgml）`。

平台对提交包内 Skill 文本资源做扩展名白名单校验，`.kgml` 不在其中（题面原文列举：`.md`、`.txt`、`.json`、`.yaml/.yml`、`.toml`、`.csv`、`.tex`、`.py`、`.sh`、`.js`、`.html`、`.css`、`.svg`，以及无扩展名的 LICENSE）。v1.2.0 用 `.txt` 同一夹具通过了预检并出分 74；v1.3.0 为让自带的 `eval_independent.py` 能按扩展名识别 KGML 而把夹具改名为 `.kgml`，触发整包不合法的预检拦截，未消耗提交次数、未进入沙箱。本版改回 `.txt`，解析与独立评测都改为按内容嗅探（`<pathway`/`<entry`）。

### 本版修掉的缺陷（对照成功出分版本的形态，再补真实输入形态的缺口）

成功出分的 v1.1.0/v1.1.1/v1.2.0 包形态一致：纯文本、无 `.kgml`/图片等白名单外文件、单份 `SKILL.md`、`result.json` 含 `case_id` 与契约字段。本版保持同一形态，并补上真实测试案例输入结构（公开发布清单显示 `inputs/series/` 下是既有 SVG + `style.json` + `assets_map.json` + 图标 SVG + `terms.csv`）暴露的缺陷：

1. 示例夹具 `.kgml` → `.txt`（修复预检）。
2. SVG 输入 `<rect>` 左上角被当中心坐标（整图偏移、越界），改为 `+w/2,+h/2`；全幅背景 `<rect>` 不再当节点。
3. 输入子目录里的 `style.json` 在 init 模式下不被读取（只认根目录 + extend/replace），改为任何模式按输入树最浅同名文件复用。
4. 案例自定义角色名在调色板里被折叠成 `object`（覆盖丢失），未知角色名保留为独立键。
5. 输入 `assets_map.json` 的对象→素材映射不被读取，改为按 `objects`/`asset_library` 绑定，渲染器与 `asset_map.json` 共用一个查找。
6. 图标 SVG、`assets_map.json`、`terms.csv` 被误当图稿产出多余文件，改为剔除素材/配置/术语表候选。
7. SVG 源 `fill` 可反查 `style.json` 已确认角色，避免退回通用 `object`；SVG 解析出的同角色形状按 `STYLE_FOR_ROLE` 归一。
8. 补 `GITHUB_URL.txt`（题面「GitHub 公开作品链接 5 分」，仓库现已公开）。

## 好任务

**适用对象与场景**：一篇论文或一套汇报里的同一系列科研插图——通路图、流程示意图、实验步骤图、机制图。它们的共同点是：同一批对象反复出现，图稿数量会增删，视觉规则必须跨图成立。

**典型输入**：`/input/case.json` 声明若干图稿及其素材（通路 XML/KGML、已有 SVG、node-link JSON、节点表 CSV/TSV、文本边表），`task.md` 给出指定对象、可用素材、需保留项与样式要求；真实案例的素材常放在 `inputs/series/` 子目录，并有已确认的 `style.json`、`assets_map.json`、图标 SVG 和术语表。

**期望产出**：每张图一份可编辑 SVG（加 PNG 预览）、一份 `style.json`、一份 `asset_map.json`、一份 `consistency_report.json`，以及含 `case_id` 并满足案例 `output_contract` 的 `result.json`。

**明确不处理**：单图统计作图（选图型、坐标轴、显著性标注）、图像修图、统计推断、通路富集、生物学解释，以及素材完全无法解析时凭空生成图稿。

**为什么值得做**：题面把「新增或替换一张图时还能沿用已确认的规则」写成核心诉求。人工做法是每加一张图就重新对一遍色号和字号，成本随图数线性增长且必然漂移。把样式抽成令牌、把对象抽成角色以后，一致性变成结构性成立而不是逐图检查，增量维护只付一次渲染成本。

## 好作品

**入口与分工**：`SKILL.md` 只写判断规则与边界；`scripts/run.py` 是唯一执行管线（标准库 + 可选 matplotlib）；`references/` 三份分别记录素材别名表、令牌语义、自查项含义；`examples/minimal/` 是一份可复跑的真实 KEGG 片段自检夹具（合成夹具标注见该目录 `task.md`）；`eval_independent.py` 是不读自检报告、直接回读产物的独立评测脚本；`GITHUB_URL.txt` 给出公开作品链接。

**主要步骤**：

1. **解析**：按内容识别五类素材（不依赖扩展名），`case.json` 字段名一律按别名读取（图稿清单 `figures`/`figure_list`/`figs`/`panels`/`targets`，样式 `style`/`theme`/`style_rules`/`design_tokens`，契约 `output_contract`/`outputContract`）。已有 SVG 的 `<rect>` 左上角换算为中心坐标，全幅背景板不当节点。
2. **图稿发现**：声明优先；未声明时扫输入树并剔除素材/配置/术语表（声明素材路径与名字、非图结构的 JSON、无关系或类型列的 CSV）。
3. **令牌**：输入里有已确认 `style.json`（任意子目录、任意模式）就复用，`token_source` 记 `reused:<id>`，已确认画布视为已声明不被放大；否则从案例推导。案例显式样式 > `task.md` 里的 `#RRGGBB` > 字号/字体文字线索 > 内置默认，案例写出的 `canvas`/`stroke`/`font.size_scale` 整体替换默认值。未知角色名保留为独立调色板键，不折叠成 `object`。
4. **对象范围**：图稿声明里的 `objects` / `object_ids` / `required_objects` / `include` / `keep_objects` / `focus_objects` 命中的对象标 `in_scope`，保持角色调色，线宽取同一宽度族里更粗的 `inhibition_width`，写 `data-in-scope="1"`；不删除未声明对象。
5. **版面**：有源坐标就缩放保留，缩放系数封顶 2.2；无坐标走确定性网格；碰撞做有界确定性分离，无随机数，同输入同输出。
6. **渲染**：SVG 是主产物，每个节点带 `data-label`（源字符串）、`data-role`、`data-asset`；PNG 预览从同一令牌渲染，含图例、边标签与素材角标。缺光栅后端记 `png_preview_unavailable` 并给原因，不伪造。
7. **素材绑定**：声明素材（case 或输入 `assets_map.json`）按角色 → 标签/id 绑定到对象，作为角标画在图上并写 `data-asset`；`asset_map.json` 记真实对象标签、实例数与每个素材的 `used` / `declared_not_used` 状态。
8. **核验**：独立读回器重新解析产出的 SVG，与场景图逐项 diff，19 项检查全部通过才 `status: success`；其中 `content.declared_objects_present` 与 `content.assets_drawn_on_objects` 直接回读 SV、`delivery.canvas_matches_case` 对照案例声明画布。

**关键判断规则**：

- 角色决定外观，标签不决定外观。同一角色恒同形同色，跨图漂移在结构上不可能发生；SVG 源对象优先按填充色反查已确认角色。
- 标签**绝不截断**：放不下就按声明字号阶梯降档并换行，仍在阶梯内，内容一字不丢。完整原串始终保留在 `data-label`、`<title>` 与 `asset_map.json`。
- 源数据没有给名字的条目画成无文字容器框，**不编造标签**。
- 每个声明素材必须在 `asset_map.asset_usage` 里有交代：用上，或写明原因。`counts.assets_unused` 与 `asset_usage` 必须一致。
- 契约字段无实测值就留 `null` 并在 `uncertainty` 写原因，不留占位符。

**如何复用到新案例**：把 `case.json` 与素材放进新目录，跑同一条命令；若属于既有系列，把上一版的 `style.json`（以及 `assets_map.json`）放进输入即可，新图直接继承已确认的颜色、字号、线宽、形状与素材绑定。

## 好效果

**本版实际跑过的验证（全部在本机真实执行、产物真实落盘）**：

| 验证 | 输入 | 结果 |
| --- | --- | --- |
| 最小示例端到端 | `examples/minimal`（真实 KEGG `hsa04010` 12 条目 / 9 关系切片，合成夹具已在 `task.md` 标注，`.txt`） | `status: success`，自检 **19/19**，独立评测 **28/28**（对象与素材 9/9、风格 10/10、内容 5/5、交付 6/6），两张 SVG + 两张 PNG 落盘 |
| 真实输入形态合成夹具 | `inputs/series/` 下 2 张 SVG + `style.json` + `assets_map.json` + 2 个图标 SVG + `terms.csv`（模拟发布清单结构） | 只产出 2 张图（修复前 6 张），`token_source: reused:series-demo-v1`，画布保持案例声明的 800×500，素材 `assets_used: 2` / `assets_unused: 0`，19/19 |
| 无 `case.json` 的输入树 | 同上删去 `case.json` | 19/19，图稿按输入树发现、仍为 2 张 |
| 3 图 SVG 系列 | 3 张同结构 SVG + `style.json` | 3 张图、共用 800×500 画布、`reused:` 令牌、19/19 |
| extend 复用 | 先 init 得 `style.json` 再 `--mode extend` | `token_source: reused:series-example-minimal-001-v1`，画布仍 900×600，19/19 |
| 90 节点密集回归 | node-link JSON | 19/19 |

**本版修掉的缺陷（按题面四维与复用诉求）**：

1. `.kgml` 后缀触发平台预检拦截（`unsupported Skill resource`），改回 `.txt` 并按内容嗅探。
2. SVG 输入坐标原点错位（`<rect>` 左上角当中心），整图偏移且边缘对象出画布。
3. 输入子目录 `style.json` 在 init 模式下被忽略，已确认样式被重新推导。
4. 自定义角色名在调色板里被折叠成 `object`，配色丢失。
5. 输入 `assets_map.json` 的对象→素材映射被忽略，素材全部 `declared_not_used`。
6. 图标 SVG / `assets_map.json` / `terms.csv` 被误当图稿，产出多余文件。
7. SVG 源 `fill` 不反查已确认角色，同对象退回通用 `object` 灰；SVG 同角色形状不归一。
8. 补 `GITHUB_URL.txt` 领取 GitHub 公开链接附加分（仓库已公开）。

**仍会失败或有限制**：

- 示例夹具按内容而非扩展名识别，若某案例同时放多份路径 XML 且命名无区分，按文件名排序取图，可能不符合案例预期顺序。
- SVG 输入是近似解析（标签配最近图形），连线端点按最近中心吸附；接不上会记 `unresolved_lines` 并使自检失败，不会静默丢失。
- 图标 SVG 以角标 + `data-asset` + `asset_map.json` 绑定，不内联图形进图稿。
- 极稠密系列（数百节点）虽节点都在画布内且不重叠，单字会变小；报告里的 `overlaps_before/after` 与字号集合把这个边界明示出来。
- 不做箭头方向推断与 `<reaction>` 语义补齐；`<path>` 曲线只按端点近似。
- 缺 matplotlib 时不产 PNG，只产 SVG 并如实记录。

## 历史（父版 v1.2.0，attempt 161836，74 分）

以下为更早版本已完成的验证，仅作沿革记录：真实 sub-agent 加载 Skill 跑三组公开 KEGG KGML（136/120/106 节点）+ node-link + 已有 SVG，与不加载 Skill 的基线对比，独立脚本打分为 35/35 vs 22/34、23/23 vs 17/22、20/20 vs 19/20。平台反馈原文：`Received and graded in full. Solid — refine for a more complete and rigorous solution.`
