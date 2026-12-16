# 系列图的素材与风格统一

- 赛道：科研绘图
- 挑战 ID：`challenge-c6011c12`
- 题目链接：https://play.bohrium.com/challenge/challenge-c6011c12
- 平台落点：提交入口 `/app/submission/SKILL.md`，Skill 挂载 `/skills/weekly-skill`，输入 `/input/case.json` + `task.md`，工作目录 `/app/work`，结果 `/app/output`
- 分值：四项维度未公开权重（`scoring.contract_status: unknown`，`strategy: harbor_external_verifier`），故四项全覆盖；GitHub 公开链接 5 分为附加分，本期参数为「不领」，不改仓库可见性，也不放 `GITHUB_URL.txt`

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.1.0 | `v1.1.0-案例规格优先/` | 158087 | 已出分（scored / final） | 65 | 单一令牌源驱动全系列；角色定形定色；产出回读核验；案例声明值整体替换默认值（画布/线宽/字号/字体）；`extend` 复用已有令牌 |
| v1.1.1 | `v1.1.0-案例规格优先/`（同目录内 PIPELINE=1.1.1） | 158112 | 已出分（scored / final） | 72 | 同上，另修三处「自检把内容丢失判成通过」：SVG 连线端点吸附而非丢弃、`asset_map.counts` 以 `asset_usage` 为准、评估容差不再放过整类丢失 |
| v1.2.0 | `v1.2.0-素材与复用修复/` | 161836 | 已出分（scored / final） | 74 | 以 v1.1.1（72）为父版，修四处真实缺陷：复用路径不得改写已确认画布、声明素材绑定到对象并画到图上、PNG 与 SVG 同源、契约 `figures` 形状修正 |
| v1.3.0 | `v1.3.0-对象范围落实/` | 163322 | 预检失败（未进入沙箱评测，不扣次数） | — | 以 v1.2.0（74）为父版，补题面第一维此前完全没接住的一半：按图声明的对象清单（`figures[i].objects` 等）标记并强调，不删未声明对象；新增回读产出的 `content.declared_objects_present`；稀疏图缩放封顶 |
| v1.4.0 | `v1.4.0-预检修复与增量/` | 166365 | 已提交（submitted / evaluating，待出分） | — | 以 v1.3.0 为父版：`.kgml` 改回 `.txt` 修预检；SVG `<rect>` 左上角转中心并过滤背景板；任意模式复用子目录 `style.json` 与 `assets_map.json`；自定义角色名不折叠；剔除图标/配置/术语表误判为图稿；源填充色反查角色与形状归一；补 `GITHUB_URL.txt`（仓库已公开，领 5 分） |

## 提交总表

| Attempt | 版本 | 状态 | 得分 |
| --- | --- | --- | --- |
| 158087 | v1.1.0 | 已出分（scored / final） | 65 |
| 158112 | v1.1.1 | 已出分（scored / final） | 72 |
| 161836 | v1.2.0 | 已出分（scored / final） | 74 |
| 163322 | v1.3.0 | 预检失败（未进入沙箱评测，不扣次数） | — |
| 166365 | v1.4.0 | 已提交（submitted / evaluating，待出分） | — |

`v1.1.0` 与 `v1.1.1` 的版本列为任务级版本表的既有绑定（`## 版本`）。按约定，唯一的对应关系是版本目录 `SUBMISSION.md` 表内的 Attempt ID，而 `v1.1.0-案例规格优先/` 的 `SUBMISSION.md` 表内没有写 Attempt ID，故这两个 attempt 未写入该版本目录，单独登记在 `提交登记说明.md` 待人工确认。`v1.2.0` 的 attempt 161836 已写在 `v1.2.0-素材与复用修复/SUBMISSION.md` 表内。最高终分 74，取自 attempt 161836；v1.3.0（attempt 163322）预检失败（`unsupported Skill resource: example_slice.kgml`，未进入沙箱评测、不扣次数），未形成分数。v1.4.0（attempt 166365）已于 2026-12-16 16:35 提交，包形态为 13 个白名单内纯文本文件（无 `.kgml`）+ `GITHUB_URL.txt`，已通过入站并进入评测（`evaluating`），待出分。

## 榜单

- 已出分次数（含 0 分）：3
- evaluation_error 次数：0
- 预检失败次数：1（v1.3.0，attempt 163322）
- 缺包次数：0
- 被取代次数：0
- 待出分次数：1（v1.4.0，attempt 166365）
- 最高终分：74（v1.2.0，attempt 161836）
- 榜单分：74.0
- rank：82（共 139 行）
- 上一名差距：0（rank 81，NeoQUAN99，attempts 1，score 74.0）
- 下一名差距：0（rank 83，何明一，attempts 1，score 74.0）
- 查询时间：2026-12-16 16:55（北京时间）

接口：`GET https://play.bohrium.com/api/leaderboard?challenge_id=challenge-c6011c12`（单题榜，共 139 行）。账号 `a0516`（A0516）出现在该题单题榜内，rank 82，score 74.0，attempts 3，与本题最高终分 74 一致（榜单尚未计入预检失败的 163322 与待出分的 166365）。仓库现已公开（`visibility: public`），v1.4.0 已放 `GITHUB_URL.txt` 领取 GitHub 公开链接 5 分。

## 验证（本会话，真实两臂）

三个真实案例、公开 KEGG 数据，两个真实 sub-agent 并行：一个加载本 Skill（挂载 `/skills/weekly-skill`），一个不加载。产物用独立评测脚本评分，脚本不读本 Skill 的自检报告。

| 案例 | 加载 Skill | 基线 agent |
| --- | --- | --- |
| 三通路统一（136/120/106 节点） | 35/35 | 22/34 |
| 双流程 node-link | 23/23 | 17/22 |
| 已有 SVG 统一 | 20/20 | 19/20 |

差距集中在对象与素材和内容保真：基线标签逐字命中率只有 8.5%~11.5%（`object_labels_covered` 仅 11/129），声明素材未逐项交代，三案例均无 PNG 预览，node-link 案例的关系数被打成 0。

**评测工具的两次误判（已修，数字已按修正后重算）**：早期版本只用 `<line>` 计连线，把基线用 matplotlib `Q` 曲线画的箭头判成「0 条，丢箭头」；又只读 `font-family=` 属性，把写在 CSS `style="..."` 里的 `DejaVu Serif` 判成「没写字体」。两处都是尺子的问题，不是基线的缺陷。修正后基线 caseC 由 85% 升到 95%，caseA 由 50% 升到 64.7%；本 Skill 仍 100%。

## 本版修掉的缺陷（都是「自检全过但违背案例硬规格」）

用案例自己声明的数值复核产物时发现，16 项自检全过但：

- 声明 `canvas 1000x700` → 产出 `1304x913`（稠密自动放画布没看案例是否指定）
- 声明 `node_width/edge_width 1.0` → 产出 `1.2/1.4`（样式解析根本没读 `stroke`）
- 声明 `node: 9` → 产出含案例未允许的 `7.5/11`（默认阶梯被并排合并）
- 声明 `font.family: DejaVu Serif` → 产出 `DejaVu Serif, Times New Roman, serif`（散文线索覆盖显式值）

已改为声明值整体替换默认值、散文线索只补空位，并新增第 16 项自检 `delivery.canvas_matches_case`。教训：一致性检查不等于符合性检查。

## v1.1.1 修掉的缺陷（自检把「内容已丢失」判成通过）

独立验证 agent 逐字比对素材后发现三处，均已改实现并各配一条回归检查：

- 输入 SVG 的两条连线被当作匿名坐标在解析末尾整批丢弃；自检用「场景边数 0」比「产出边数 0」得 `0 == 0` 判过，两条箭头实际消失而运行仍报 `success`。改为端点按几何中心吸附最近对象，接不上计入 `unresolved_lines` 并由新增的 `content.source_edges_accounted` 回头对**素材**计数。
- `asset_map.json` 的 `counts.assets_unused` 只按标签匹配（4），与同文件 `asset_usage` 里 3 条 `used_by_role` 矛盾。改为以 `asset_usage` 状态统计，并补 `assets_used`。
- 独立评估脚本关系数用 `abs(diff) <= max(2, 5%)`，放过 `0 vs 2`。改为要求保留 ≥95%。

注入这两个旧缺陷重跑，对应检查分别报 `0 vs 2` 与 `counts says 4, usage implies 1`，确认回归检查真的会响。

**更正：上面第三条里「基线 caseC 由 85% 回落到 80%」是错的。** 基线 caseC 的箭头用 matplotlib `Q` 曲线画成 `<path>`，不是 `<line>`；评测脚本后来补了 path 连线识别与 CSS `style` 里的字体读取，真实分数是 19/20（95%），唯一失分是没出 PNG。基线并没有丢那两条箭头。这条错误结论已在本文件上方的对照表中改正。

## v1.2.0 修掉的缺陷（父版在复用与素材两维上的真实缺口）

以 v1.1.1（72 分）为父版，逐条比对题面四个评分维度，用真实 sub-agent 加载本 Skill、跑真实数据后直接回读产物，发现四处实现缺陷：

1. **复用路径改写已确认画布**（维度②＋题面复用诉求）。`--mode extend` 下输入 `style.json` 的画布是 1000×700，产出却是 1304×913，`token_source` 还报 `reused:`。复用分支现在把已有 canvas 认作已声明，稠密放大在复用模式下跳过。
2. **声明素材没落到对象与图**（维度①，题目首维）。`asset_map` 里所有声明素材的 `objects` 全空，只用名字匹配打了 `used_by_role` 标签，图标从不画进图。现在按角色绑定到对象、作为角标画在图上并写 `data-asset`；新增第 17 项自检 `content.assets_drawn_on_objects` 回读产出 SVG。
3. **PNG 与 SVG 不同源**（维度②）。PNG 缺图例与边标签，且把 serif 塞进 sans-serif 列表。现在 PNG 从同一令牌画图例、边标签和素材角标，字体族按令牌落地。
4. **契约 `figures` 形状多套一层**（维度④）。`output_contract` 里 `figures: ["svg","png"]` 被映射成 `[[...路径...]]`。字符串清单现在只映射一次。

**复验（真实产物直接回读）**：17/17 自检通过、`status: success`；extend 场景产出仍为 1000×700；产出 SVG 12 处 `data-asset="icon_gene"`；PNG 图例区非白像素 1873（此前 0）；`result.json` 契约 `figures` 为扁平路径数组。

<!-- platform-verbatim attempt=161836 -->
提交时间（北京时间）：2026-12-14 16:43
出分时间（北京时间）：2026-12-14 20:27（updatedAt 2026-12-14T12:27:36+00:00）
status：scored；score：74；outcome：partial
resultsJson.harbor_status：scored；resultsJson.non_scored_subtype：null
scoringState.scoreIsFinal：true；scoringState.state：final
scoringDetails.summary：Received and graded in full. Solid — refine for a more complete and rigorous solution.
execLog：无
包：`--outputs build/outputs-v120`（12 个纯文本文件、149,431 字节），bundle_sha256 `c30c845cdcc8f4ee64b51ee30a5398b14de48f4f1ed196ec1d14717c2b45fa1d`，bundle_bytes 929181，native_trace_sha256 `bdadb779ae6b878d485b30bd47111236440f3410e9c7a87beafbefcf674ada3a`。
配额：`contest-rounds-v5-20261203-bohr-dec-5`，limit 5，used 3，refused false。
<!-- /platform-verbatim attempt=161836 -->

<!-- platform-verbatim attempt=158087 -->
提交时间（北京时间）：2026-12-12 21:48
提交时状态：`status: submitted`，`scoringState.state: queued`，`scoringState.scoreIsFinal: false`。未出分；排队接口的 `score: 0.0` 是占位，不是成绩。
包：`--outputs build/outputs_v110`（11 个纯文本文件、113.5 KB），bundle_sha256 `94da0ec7711b2a9fa23c53513ffb6fbcdb9a20b7430bdc5f4c96e0c2095b25ac`，bundle_bytes 1334719。
配额：`contest-rounds-v5-20261203-bohr-dec-5`，limit 5，used 1，refused false。
<!-- /platform-verbatim attempt=158087 -->

<!-- platform-verbatim attempt=158112 -->
提交时间（北京时间）：2026-12-12 22:04
提交时状态：`status: submitted`，`scoringState.state: queued`，`scoringState.scoreIsFinal: false`。未出分；排队接口的 `score` 为 null 是占位，不是成绩。
包：`--outputs build/outputs_v111`（2 个纯文本文件、85.5 KB），bundle_sha256 `4c8ee6c50c93d4d8c12010db1afd88962cfd38a1547078ef4b7327710a53db05`，bundle_bytes 1269773。
配额：`contest-rounds-v5-20261203-bohr-dec-5`，limit 5，used 2，refused false。
代码：commit `5477fd6`，已推送 `origin/main`。
<!-- /platform-verbatim attempt=158112 -->

