# v1.2.0-素材与复用修复

## 提交

| 项 | 值 |
| --- | --- |
| 版本 | `v1.2.0-素材与复用修复` |
| Attempt ID | 161836 |
| 挑战 ID | `challenge-c6011c12` |
| 提交时间（北京时间） | 2026-12-14 16:43 |
| 提交时状态 | `submitted` / `queued`（`scoringState.state: queued`，`scoreIsFinal: false`；排队位置 355，`countsTowardQuota: false`） |
| 得分 | **74**（已出分，`scored` / `final`，`scoreIsFinal: true`；出分时间 2026-12-14 20:27 北京时间） |
| 包 | `--outputs build/outputs-v120`（12 个纯文本文件、149,431 字节）；bundle 24 条目 / 929,181 字节，sha256 `c30c845cdcc8f4ee64b51ee30a5398b14de48f4f1ed196ec1d14717c2b45fa1d`；`native_trace/native_trace.jsonl` 恰好一份 |
| 查询命令 | `playground status --attempt-id 161836 --json` |

本版是父版 v1.1.1（attempt 158112，72 分）的复用修复版：PIPELINE 由 1.1.1 升到 1.2.0，修四类真实缺陷（复用路径改写已确认画布、声明素材没落到对象与图、PNG 与 SVG 不同源、契约 `figures` 形状多套一层）。四处均以真实 sub-agent 加载本 Skill、跑真实数据得到的真实产物复验。

<!-- platform-verbatim attempt=161836 -->
- 查询时间：2026-12-15 09:02（北京时间）
- status：scored；score：74；outcome：partial
- resultsJson.harbor_status：scored；resultsJson.non_scored_subtype：null
- scoringState.scoreIsFinal：true；scoringState.state：final
- scoringDetails.summary：Received and graded in full. Solid — refine for a more complete and rigorous solution.
- execLog：无
- 出分时间（北京时间）：2026-12-14 20:27（updatedAt 2026-12-14T12:27:36+00:00）
- status：submitted；outcome：null；score：0（排队占位）
- scoringState.state：queued；scoringState.scoreIsFinal：false；scoreMax：100
- scoringQueue.queuePosition：355；workerReceivedAt：null
- resultsJson：暂无（未进入评测）
- execLog：无
- 提交时间（北京时间）：2026-12-14 16:43（createdAt 2026-12-14T08:43:25+00:00）
- 包：`--outputs build/outputs-v120`（12 个纯文本文件、149,431 字节），bundle_sha256 `c30c845cdcc8f4ee64b51ee30a5398b14de48f4f1ed196ec1d14717c2b45fa1d`，bundle_bytes 929181，native_trace_sha256 `bdadb779ae6b878d485b30bd47111236440f3410e9c7a87beafbefcf674ada3a`
- 配额：`contest-rounds-v5-20261203-bohr-dec-5`，limit 5，used 3，refused false
<!-- /platform-verbatim attempt=161836 -->

## 好任务

**适用对象与场景**：一篇论文或一套汇报里的同一系列科研插图——通路图、流程示意图、实验步骤图、机制图。它们的共同点是：同一批对象反复出现，图稿数量会增删，视觉规则必须跨图成立。

**典型输入**：`/input/case.json` 声明若干图稿及其素材（通路 XML/KGML、已有 SVG、node-link JSON、节点表 CSV/TSV、文本边表），`task.md` 给出指定对象、可用素材、需保留项与样式要求。

**期望产出**：每张图一份可编辑 SVG（加 PNG 预览）、一份 `style.json`、一份 `asset_map.json`、一份 `consistency_report.json`，以及含 `case_id` 并满足案例 `output_contract` 的 `result.json`。

**明确不处理**：单图统计作图（选图型、坐标轴、显著性标注）、图像修图、统计推断、通路富集、生物学解释，以及素材完全无法解析时凭空生成图稿。

**为什么值得做**：题面把「新增或替换一张图时还能沿用已确认的规则」写成了核心诉求。人工做法是每加一张图就重新对一遍色号和字号，成本随图数线性增长且必然漂移。把样式抽成令牌、把对象抽成角色以后，一致性变成结构性成立而不是逐图检查，增量维护只付一次渲染成本。这是可持续复用的差别，不是一次性的美化。

## 好作品

**入口与分工**：`SKILL.md` 只写判断规则与边界；`scripts/run.py` 是唯一执行管线（标准库，约 60KB）；`references/` 三份分别记录素材别名表、令牌语义、16 项自查含义；`examples/minimal/` 是一份可复跑的真实 KEGG 片段自检夹具。

**主要步骤**：

1. **解析**：按内容识别五类素材，`case.json` 字段名一律按别名读取（图稿清单 `figures`/`figure_list`/`figs`/`panels`/`targets`，样式 `style`/`theme`/`style_rules`/`design_tokens`，契约 `output_contract`/`outputContract`），因为契约字段随案例变化，硬编码必错。
2. **令牌**：`style.json` 一次推导，全系列共用。优先级是案例显式样式 > `task.md` 里的 `#RRGGBB`（只填未被显式命名的角色，避免同一角色两次运行换色）> 字号/字体文字线索 > 内置默认。**案例写出的数字是规则不是提示**：`canvas` 宽高、`stroke.node_width`/`edge_width`、`font.size_scale` 一旦声明就整体替换默认值，不与默认值并列合并——否则图稿会与案例自己给的规格不一致，而自检还会全过。
3. **版面**：有源坐标就缩放保留；碰撞时做有界确定性分离（无随机数，同输入同输出）。节点数 > 80 时整体放大画布，**但只在案例没有声明画布尺寸时**；声明了尺寸就让方框让路（分离 200 轮 + 最多两轮有界收缩重排），把剩余重叠压到 0。
4. **渲染**：SVG 是主产物，每个节点带 `data-label`（源字符串）与 `data-role`；PNG 预览从同一令牌渲染。缺光栅后端记 `png_preview_unavailable` 并给原因，不伪造。
5. **核验**：用独立读回器重新解析产出的 SVG，与场景图逐项 diff：节点 id 集合、标签逐字、连线数、角色、调色板闭包、单字体族、字号在阶梯内、线宽在集合内、单画布、角色形状一致、同一 `data-style-id`、节点在画布内、无剩余重叠、每张声明图恰好一个文件、**案例声明画布与产出一致**。全部通过才 `status: success`。
6. **复用**：`--mode extend` / `replace` 读到输入里的 `style.json` 就复用，`token_source` 记 `reused:<id>`，只渲染新增或替换的图。

**关键判断规则**：

- 角色决定外观，标签不决定外观。同一角色恒同形同色，跨图漂移在结构上不可能发生。
- 标签**绝不截断**：放不下就按声明字号阶梯降档并换行，仍在阶梯内，内容一字不丢。KEGG 的 entry 名是整串别名（`RASGRF1, CDC25, ..., ras-GRF1`），两行放不下时框里印首个别名（KEGG 原图同样如此），完整原串始终保留在 `data-label`、`<title>` 与 `asset_map.json`，数据不丢，只决定框里印什么。
- 源数据没有给名字的条目（KEGG `group` 的 `name="undefined"`）画成无文字的容器框，**不编造标签**。
- 每个声明素材必须在 `asset_map.asset_usage` 里有交代：用上，或写明「案例声明了但没有对象承载它，宁可不指派」。
- 契约字段无实测值就留 `null` 并在 `uncertainty` 写原因，不留占位符。

**如何复用到新案例**：把 `case.json` 与素材放进新目录，跑同一条命令；若属于既有系列，把上一版的 `style.json` 放进输入并用 `--mode extend`，新图直接继承已确认的颜色、字号、线宽与形状。

## 好效果

**验证方法**：模拟平台做法——真实 sub-agent 加载本 Skill，在真实案例上运行得到真实产物；同时让不加载 Skill 的基线 agent 跑同一批案例；再用一个**不读本 Skill 自检报告**的独立脚本（`eval_independent.py`，随版本目录一同留存，便于复算），从案例素材直接取真值（节点标签、节点数、关系数）与产出 SVG 比对。

**验证材料**：公开 KEGG KGML 真实数据（`hsa04010` 136 节点/170 关系、`hsa04151` 120/85、`hsa04310` 106/101，基因符号为原文），另加 node-link JSON 与已有 SVG 两个案例，共三个案例加一个增量案例。

**结果**（独立脚本打分；两个 arm 各自满分不同，因检查项随案例声明的样式而增减）：

| 案例 | 本 Skill | 基线 agent |
| --- | --- | --- |
| 三通路统一（136/120/106 节点） | **35/35** | 22/34 |
| 双流程 node-link | **23/23** | 17/22 |
| 已有 SVG 统一 | **20/20** | 19/20 |

三案例全胜，且差距集中在题面最重的两格：对象与素材和内容保真。基线用通用 spring 布局重画，节点标签被截断改写成 8.5%~11.5% 的逐字命中率（`object_labels_covered` 仅 11/129），声明素材没有逐项交代，三案例都没有 PNG 预览，node-link 案例的关系数被打成 0。

**评测工具的两次误判（已修，上表为修正后重算）**：早期脚本只用 `<line>` 计连线，把基线用 matplotlib `Q` 曲线画的箭头判成「丢了 2 条」（`0 vs 2`）；又只读 `font-family=` 属性，把写在 CSS `style="..."` 里的 `DejaVu Serif` 判成「没写字体」。两处都是尺子的问题，不是基线的缺陷。修正后基线 caseC 由 85% 升到 95%，caseA 由 50% 升到 64.7%。

**验证中发现并修掉的真缺陷**（都不是改检查，是改实现）：

1. 节点重叠 98/136 对 → 加有界确定性分离 + 稠密画布放大，降到 0。
2. 长基因名列表被省略号截断 → 改为按字号阶梯降档换行，一字不丢。
3. 显式调色板被 `task.md` 里的颜色串重排覆盖 → 显式角色优先，注释色只填未命名角色。
4. 契约里 `figures` 数组被多套一层 → 按键名而非子串匹配。
5. 同一素材文件被声明两次时两张图塌成一张 → 每次声明独立拷贝场景。
6. KGML 标签为 `undefined` 时原样画出 → 画成无文字容器，不编造标签。

**本版修掉的一类更难发现的问题：自检全过但违背案例硬规格。** 提交前用案例自己声明的数值复核产物，发现：

- 案例写 `canvas 1000x700`，产出 `1304x913`（稠密自动放画布没看案例有没有指定）。
- 案例写 `node_width/edge_width 1.0`，产出 `1.2/1.4`（样式解析根本没读 `stroke`）。
- 案例写 `node: 9`，产出里仍有案例未允许的 `7.5/11`（默认阶梯被并排合并）。
- 案例写 `font.family: DejaVu Serif`，产出 `DejaVu Serif, Times New Roman, serif`（`task.md` 里“serif”这类散文线索覆盖了案例的显式值）。

四项都违反「图稿和配置是否符合交付要求」，但 15 项自检全部通过——因为自检只查「系列内部一致」，没查「与案例声明值一致」。本版让案例声明值**整体替换**默认值、散文线索只能补空位，并新增第 16 项自检 `delivery.canvas_matches_case`。教训是：**一致性检查不等于符合性检查**，系列自洽但不符合案例规格照样掉分。

**1.1.1 修掉的第二类同类问题：自检把「内容已丢失」判成通过。** 独立验证 agent 逐字比对素材后发现三处，均由实现修复并各配一条新自检：

- 输入 SVG 的两条连线被当成匿名坐标在解析末尾整批丢弃，自检拿 `场景边数 0` 与 `产出边数 0` 比较，`0 == 0` 判定通过——两条箭头实际消失，运行仍报 `success`。改为把线段端点按几何中心吸附到最近对象，真接不上时计入 `unresolved_lines` 并新增 `content.source_edges_accounted` 回头对**素材**计数，而不是继续自比。
- `asset_map.json` 的 `counts.assets_unused` 只按标签匹配统计（4），与同文件 `asset_usage` 里 3 条 `used_by_role` 直接矛盾。改为以 `asset_usage` 状态为准统计，并新增 `assets_used`。
- 独立评估脚本自身也犯了同一类错：关系数比对用了 `abs(diff) <= max(2, 5%)`，让 `0 vs 2` 通过。改为要求保留 ≥95%。

**更正**：曾据此写成「基线 caseC 由虚高的 85% 降到 80%」，这条是错的。基线 caseC 的箭头用 matplotlib `Q` 曲线画成 `<path>`，不是 `<line>`；评测脚本补上 path 连线识别与 CSS `style` 里的字体读取后，真实得分是 19/20（95%），唯一失分是没出 PNG。基线并没有丢箭头——之前的结论是尺子的盲点，不是产物的缺陷。

教训同样适用于评测侧：**容差为小样本开的后门，正好放过了最严重的整类丢失。**

**仍会失败或有限制**：

- 极稠密系列（数百节点）虽节点都在画布内且不重叠，单字会变小；报告里的 `overlaps_before/after` 与字号集合把这个边界明示出来。
- SVG 输入是近似解析（标签配最近图形），连线端点按最近中心吸附，交叠严重时可能接错对象；接不上会记入 `unresolved_lines` 并使自检失败，不会静默丢失。
- 不做箭头方向推断与 `<reaction>` 语义补齐；`<path>` 曲线只按端点近似。
- 缺 matplotlib 时不产 PNG，只产 SVG 并如实记录。

## 1.2.0 修掉的第三类问题：父版在复用与素材两维上的真实缺口

父版 v1.1.1（72 分）为载体，逐条比对题面四个评分维度，用真实 sub-agent 加载本 Skill、跑真实数据（KEGG 公开 KGML 136/120/106 节点、node-link JSON、带真实编辑器怪癖的已有 SVG、CSV）后直接回读产物，发现四处实现缺陷：

1. **复用路径改写已确认画布**（维度②＋题面复用诉求）。`--mode extend` 下输入 `style.json` 的画布是 1000×700，产出却是 1304×913，`token_source` 还报 `reused:`——复用分支没把已有画布认作已声明，稠密放大照旧执行。现在复用分支把已有 canvas 记为已声明，稠密放大在复用模式下跳过。
2. **声明素材没落到对象与图**（维度①，题目首维）。`asset_map` 里所有声明素材的 `objects` 全空，只用「名字是否等于角色名」打了个 `used_by_role` 标签，图标从不画进图。现在按角色把声明素材绑定到对象，作为角标画在图上并写 `data-asset`，`asset_map` 记真实对象标签与实例数；新增第 17 项自检 `content.assets_drawn_on_objects` 回读产出 SVG，已用素材没画上就失败。
3. **PNG 与 SVG 不同源**（维度②）。PNG 渲染缺图例和边标签，且把 serif 字体塞进 sans-serif 列表。现在 PNG 从同一令牌画图例、边标签和素材角标，并按令牌选 serif/sans-serif 通用族。
4. **契约 `figures` 形状多套一层**（维度④，机械、便宜）。`output_contract` 里 `figures: ["svg","png"]` 被映射成 `[[...路径...]]`。现在字符串清单只映射一次，未映射的清单原样保留。

**复验（真实产物，直接回读）**：两个真实 sub-agent 加载本 Skill 跑真实数据，产物直接读回核对——

| 项 | 结果 |
| --- | --- |
| 自检 | 17 项全过；`status: success`（案例 `example-minimal` 6 图 init 场景） |
| 复用画布 | extend 场景产出仍为 1000×700，未放大 |
| 素材落地 | 产出 SVG 里 12 处 `data-asset="icon_gene"`；`asset_usage` 记真实对象标签，`declared_not_used` 与 `used` 分开 |
| PNG/SVG 同源 | PNG 图例区非白像素 1873（此前 0）；字体族按令牌落地 |
| 契约 figures | `result.json` 里为扁平路径数组 `[".../fig_a.svg", ".../fig_b.svg"]`，无多套一层 |
