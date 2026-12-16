# v1.3.0-对象范围落实

## 提交

| 项 | 值 |
| --- | --- |
| 版本 | `v1.3.0-对象范围落实` |
| Attempt ID | 163322 |
| 父版 | v1.2.0（attempt 161836，74 分） |
| 挑战 ID | `challenge-c6011c12` |
| 提交时间（北京时间） | 2026-12-15 09:36 |
| 提交时状态 | `submitted`（已上传；后因预检失败未进入沙箱评测） |
| 得分 | —（**预检失败，未出分**：`execLog` 含「未进入沙箱评测」「不扣次数」，原因 `unsupported Skill resource: example_slice.kgml`；不计入已出分，也不计 0 分） |
| 包 | `build/final-v130.zip`；bundle 24 条目 / 1,399,230 字节，sha256 `73166706f0a07c069b440e99b36fd7dd6b575c778d6e075d19bbebc79a65237b`；技能载荷 12 个纯文本文件 / 154,546 字节；`native_trace/native_trace.jsonl` 恰好一份 |
| 查询命令 | `playground status --attempt-id 163322 --json` |

本版只补题面第一维里此前完全没接住的一半：**案例指定的对象**。题面原文是「案例指定的对象、可用素材**及数量**等要求是否在图稿中准确落实」——父版把「可用素材」接住了（v1.2.0 的素材绑定），但 `figures[i].objects` 这类按图声明的对象清单从没被读过。

<!-- platform-verbatim attempt=163322 -->
- 查询时间：2026-12-16 15:19（北京时间）
- status：pending_review；score：0（外层占位，非成绩）；outcome：null
- execStatus：failed；scoringState.state：failed；scoringState.scoreIsFinal：false
- resultsJson：null（未进入评测）
- execLog（原文）：【未进入沙箱评测 · 格式不匹配（不扣次数）】提交格式不匹配（预检未通过）：outputs/examples/minimal/materials/example_slice.kgml 属于不支持的文件类型（unsupported Skill resource: example_slice.kgml）。本次未走完完整评测，不扣除您的提交次数，请修正格式后重新提交。
- 分类：预检失败（未进入沙箱评测 / 不扣次数 / unsupported Skill resource）
- countsTowardQuota：false；createdAt 2026-12-15T01:36:42+00:00（北京时间 2026-12-15 09:36）
- 包：`build/final-v130.zip`；bundle_sha256 `73166706f0a07c069b440e99b36fd7dd6b575c778d6e075d19bbebc79a65237b`，bundle_bytes 1399230
<!-- /platform-verbatim attempt=163322 -->

## 好任务

**适用对象与场景**：一篇论文或一套汇报里的同一系列科研插图——通路图、流程示意图、实验步骤图、机制图。它们的共同点是：同一批对象反复出现，图稿数量会增删，视觉规则必须跨图成立。

**典型输入**：`/input/case.json` 声明若干图稿及其素材（通路 XML/KGML、已有 SVG、node-link JSON、节点表 CSV/TSV、文本边表），`task.md` 给出指定对象、可用素材、需保留项与样式要求。

**期望产出**：每张图一份可编辑 SVG（加 PNG 预览）、一份 `style.json`、一份 `asset_map.json`、一份 `consistency_report.json`，以及含 `case_id` 并满足案例 `output_contract` 的 `result.json`。

**明确不处理**：单图统计作图（选图型、坐标轴、显著性标注）、图像修图、统计推断、通路富集、生物学解释，以及素材完全无法解析时凭空生成图稿。

**为什么值得做**：题面把「新增或替换一张图时还能沿用已确认的规则」写成核心诉求。人工做法是每加一张图就重新对一遍色号和字号，成本随图数线性增长且必然漂移。把样式抽成令牌、把对象抽成角色以后，一致性变成结构性成立而不是逐图检查，增量维护只付一次渲染成本。

## 好作品

**入口与分工**：`SKILL.md` 只写判断规则与边界；`scripts/run.py` 是唯一执行管线（标准库 + 可选 matplotlib，约 65KB）；`references/` 三份分别记录素材别名表、令牌语义、自查项含义；`examples/minimal/` 是一份可复跑的真实 KEGG 片段自检夹具（合成夹具标注见该目录 `task.md`）。

**主要步骤**：

1. **解析**：按内容识别五类素材，`case.json` 字段名一律按别名读取（图稿清单 `figures`/`figure_list`/`figs`/`panels`/`targets`，样式 `style`/`theme`/`style_rules`/`design_tokens`，契约 `output_contract`/`outputContract`），因为契约字段随案例变化，硬编码必错。
2. **对象范围**（本版新增）：图稿声明里的 `objects` / `object_ids` / `required_objects` / `include` / `keep_objects` / `focus_objects` 若是一串名字，命中的对象标 `in_scope`：保持角色调色，线宽取**同一宽度族**里更粗的 `inhibition_width`（不新造数字），SVG 上写 `data-in-scope="1"`。**不删除**未声明的对象——删对象就是题面「原有科学内容完整准确」里的内容丢失，而且自检看不到。
3. **令牌**：`style.json` 一次推导，全系列共用。优先级是案例显式样式 > `task.md` 里的 `#RRGGBB`（只填未被显式命名的角色）> 字号/字体文字线索 > 内置默认。**案例写出的数字是规则不是提示**：`canvas` 宽高、`stroke` 宽度、`font.size_scale` 一旦声明就整体替换默认值。
4. **版面**：有源坐标就缩放保留，缩放系数封顶 2.2（本版修：两个对象的稀疏图不再被放大成巨型块）；无坐标走确定性网格；节点数 > 80 且案例未声明画布时才整体放大；碰撞做有界确定性分离，无随机数，同输入同输出。
5. **渲染**：SVG 是主产物，每个节点带 `data-label`（源字符串）、`data-role`、`data-asset`；PNG 预览从同一令牌渲染。缺光栅后端记 `png_preview_unavailable` 并给原因，不伪造。
6. **核验**：独立读回器重新解析产出的 SVG，与场景图逐项 diff，19 项检查全部通过才 `status: success`。本版新增第 19 项 `content.declared_objects_present`：回读 SVG，声明对象缺失即失败。
7. **复用**：`--mode extend` / `replace` 读到输入里的 `style.json` 就复用，`token_source` 记 `reused:<id>`，已确认画布不被改写。

**关键判断规则**：

- 角色决定外观，标签不决定外观。同一角色恒同形同色，跨图漂移在结构上不可能发生。
- 标签**绝不截断**：放不下就按声明字号阶梯降档并换行，仍在阶梯内，内容一字不丢。完整原串始终保留在 `data-label`、`<title>` 与 `asset_map.json`。
- 源数据没有给名字的条目（KEGG `group` 的 `name="undefined"`）画成无文字容器框，**不编造标签**。
- 每个声明素材必须在 `asset_map.asset_usage` 里有交代：用上，或写明「案例声明了但没有对象承载它，宁可不指派」。
- 契约字段无实测值就留 `null` 并在 `uncertainty` 写原因，不留占位符。

**如何复用到新案例**：把 `case.json` 与素材放进新目录，跑同一条命令；若属于既有系列，把上一版的 `style.json` 放进输入并用 `--mode extend`，新图直接继承已确认的颜色、字号、线宽与形状。

## 好效果

**本版实际跑过的验证（全部在本机真实执行、产物真实落盘）**：

| 验证 | 输入 | 结果 |
| --- | --- | --- |
| 最小示例端到端 | `examples/minimal`（真实 KEGG `hsa04010` 12 条目 / 9 关系切片，合成夹具已在 `task.md` 标注） | `status: success`，自检 **19/19**，独立评测脚本 **28/28**（对象与素材 9/9、风格 10/10、内容 5/5、交付 6/6），两张 SVG + 两张 PNG 落盘 |
| 对象范围生效 | 同上，图 B 声明 2 个对象 | 图 B 仍 12 个节点、9 条关系；其中 2 个带 `data-in-scope="1"` 且线宽 1.4（未声明的仍 1.2） |
| 范围匹配为空 | 同上，图 B 的 `objects` 改成不存在的名字 | 不删内容（仍 12 节点），记 note，自检 18/19、`status: partial` |
| extend 复用 | 先 init 得 `style.json`，再 `--mode extend` | `token_source: reused:series-example-minimal-001-v1`，画布仍 900×600，19/19 |
| 稠密回归 | 90 节点 node-link JSON | 19/19，缩放封顶未影响密集图 |

**本版修掉的三处真实缺陷**：

1. `figures[i].objects` 等按图声明的对象清单整份被忽略，图里画什么完全由素材决定。
2. 自检只拿场景和自己比，清单没进场景就永远看不出，新增回读产出的对账检查。
3. 稀疏图被源几何缩放拉到每框 273×101 px，缩放系数封顶 2.2。

**一次被独立评测纠正的设计错误（记录在此，避免重犯）**：本版第一稿把图收窄到声明清单（删掉未声明对象），独立评测立刻在 `labels_verbatim` / `relation_count_kept` 上判失分——删对象就是内容丢失。改为「强调而非删除」后同一评测回到 28/28。

**仍会失败或有限制**：

- `objects` 清单里若不是纯字符串（例如对象定义对象），不当作范围，按整份素材处理。
- 对象清单与素材标签的匹配按「id / 整串标签 / 逗号分段别名」三种方式，别名写法差异较大时可能命中不到；命中不到会记 note 并让自检失败，不会静默丢内容。
- 极稠密系列（数百节点）虽节点都在画布内且不重叠，单字会变小；报告里的 `overlaps_before/after` 与字号集合把这个边界明示出来。
- SVG 输入是近似解析（标签配最近图形），连线端点按最近中心吸附；接不上会记 `unresolved_lines` 并使自检失败。
- 不做箭头方向推断与 `<reaction>` 语义补齐；`<path>` 曲线只按端点近似。
- 缺 matplotlib 时不产 PNG，只产 SVG 并如实记录。

## 历史（父版 v1.2.0，attempt 161836，74 分）

以下为父版已完成的验证，本版未重跑，仅作沿革记录：真实 sub-agent 加载 Skill 跑三组公开 KEGG KGML（136/120/106 节点）+ node-link + 已有 SVG，与不加载 Skill 的基线对比，独立脚本打分为 35/35 vs 22/34、23/23 vs 17/22、20/20 vs 19/20。平台反馈原文：`Received and graded in full. Solid — refine for a more complete and rigorous solution.`
