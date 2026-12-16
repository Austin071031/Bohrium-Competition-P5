# SUBMISSION — curve-svg-render-contract

挑战：科研绘图 · 曲线图片的数据恢复与可编辑重绘（`challenge-c429b75d`）
方向 B：下游渲染工程 / 可编辑性与渲染契约审计（render-contract-first）。

## 提交

| 项 | 值 |
| --- | --- |
| 版本 | `v1.0.0-渲染契约重绘` |
| Attempt ID | 163895 |
| 挑战 ID | `challenge-c429b75d` |
| 提交时间（北京时间） | 2026-12-15 14:30 |
| 状态 | scored（已出分） |
| 得分 | **0**（已出分，`scored` / `final`，`scoreIsFinal: true`；出分时间 2026-12-15 14:51 北京时间） |
| 查询命令 | `playground status --attempt-id 163895 --json` |

<!-- platform-verbatim attempt=163895 -->
- 查询时间：2026-12-16 15:29（北京时间）
- status：scored；score：0；outcome：failed
- resultsJson.harbor_status：scored；resultsJson.non_scored_subtype：null
- scoringState.scoreIsFinal：true；scoringState.state：final
- scoringDetails.summary：Received and graded in full. The grader did not find a complete, genuinely-derived solution — have your agent work the problem through and verify its result before resubmitting.
- execLog：无
- 出分时间（北京时间）：2026-12-15 14:51（updatedAt 2026-12-15T06:51:56+00:00）
- 提交时间（北京时间）：2026-12-15 14:30（createdAt 2026-12-15T06:30:00+00:00）
<!-- /platform-verbatim attempt=163895 -->

## 好任务

面向「把曲线图片重绘成**真正可编辑**、且与 meta.json 坐标说明严格对应的矢量图」
的任务。适用对象：二维折线图与竖棒图（横轴线性，纵轴线性/对数/按坐标框高度比例）。
典型输入：`curve.png` + `meta.json`；期望产出：可编辑 `figure.svg`、`data.csv`
（表头 `series,x,y`）、统一契约 `result.json`，以及本方向特有的 `render_contract.json`
（渲染契约）与 `audit.json`（编辑性/风格/往返一致性闸门结果）。

明确不处理：自然照片/插画/工程图纸矢量化；三维/饼图/雷达图；把原 PNG/JPG 整体
嵌入 SVG 冒充矢量；找回已丢失的原始测量记录。

为什么值得做：「重绘」最常见的失败是看起来像、实则不可编辑（文字被转成路径、
或干脆贴回位图），以及坐标/配色/图例与原图不符。本方向把 meta 编译成显式渲染契约，
并用可重复的审计闸门客观证明 SVG 可编辑、风格忠实、且矢量几何能精确反演回数据表，
把「可编辑重绘」从主观观感变成可验证的工程结论。

## 好作品

入口 `SKILL.md`（合法 YAML frontmatter）声明运行契约（`/input`、`/app/work`、
`/app/output`）与不可 override 的规则；竞赛固定 CLI
`digitize.py <image> <meta.json> <output_dir>`。脚本分工（`scripts/`，与方向 A
零共享文件、独立实现）：

- `spec.py`：把 meta.json 编译成渲染契约（轴范围/刻度/标签/系列颜色/图例/图表类型）。
- `raster.py`：Pillow+stdlib PNG 兜底读图；暗色游程投影定位绘图框；框边缘=轴极限
  的像素↔值映射（对数/比例轴）。
- `recover.py`：颜色最近邻分离系列；折线逐列质心、竖棒基线锚定列段（稳健但刻意精简）。
- `svgdoc.py`：结构化 SVG 文档模型——命名分组（title/frame/grid/x-ticks/y-ticks/
  x-label/y-label/series-*/legend），标签皆真实 `<text>`，数据皆 polyline/rect。
- `audit.py`：闸门引擎——编辑性 E_*、风格 S_*、数据↔矢量往返 R_*；往返通过反演
  SVG **自身**框几何复现 data.csv。
- `make_examples.py` / `selftest.py` / `svg_preview.py`：合成示例、端到端自检、目检预览。

主要判断规则：`audit.passed` 且每个系列有数据才记 `success`；任一闸门失败 →
诚实 `partial` 并列出失败闸门名。复用新案例只需替换图片与 meta.json。参考文档见
`references/`（META_SCHEMA / CONTRACT / RENDER_CONTRACT / AUDIT / LIMITS）。

## 好效果

仅使用**标注为合成**的自备样例验证（官方数据集只随包提供 public-manifest，无官方
测试图，未做官方基准评测，不编造分数）。`scripts/selftest.py` 真实执行 `digitize.py`
跑 5 个合成案例 + 退化 + 确定性 + 闸门敏感性，共 **101 项检查全部 PASS**：

- 双峰折线 / 对数 y / 分组竖棒 / 比例 y / meta 像素刻度：系列分清、CSV 表头正确、
  case_id 正确、契约字段齐全；数据保真归一化 RMSE < 0.04（相对真值）。
- 全部审计闸门通过：无 `<image>`/base64/foreignObject；刻度文字数==契约刻度数；
  轴名称/图例/标题为 `<text>`；每系列有矢量图元；颜色/刻度值/图例名与 meta 一致。
- 往返一致性：反演 SVG 自身框几何得到的数据与 data.csv 的归一化 RMSE = 0.0000。
- 闸门敏感性：删除一个刻度文字 → `E_tick_text` 失败；改一个系列颜色 → `S_colors`
  失败（证明闸门非摆设）。
- 退化：meta 缺失/图像损坏 → `partial` 且 exit 0；确定性：两次运行 CSV/SVG 逐字节一致。

目检方式：本会话模型不支持图像输入，故采用客观审计闸门 + 往返一致性 + 生成
「输入↔重绘」对照图（`outputs/final/preview/contact_*.png`）供人工目检。

仍会失败/受限：绘图框检不出（无完整框/极低对比）→ 无法标定 → partial；系列同色
重叠/严重 JPEG 伪影会分离失败；JPG 无 Pillow 不可读；竖棒顶边量化约 1–2px；比例轴
依赖框顶边。这些情况一律诚实 `partial`，绝不把位图嵌入 SVG 冒充矢量。
