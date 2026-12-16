# SUBMISSION — curve-data-metrology

挑战：科研绘图 · 曲线图片的数据恢复与可编辑重绘（`challenge-c429b75d`）
方向 A：上游数据真实性 / 计量学恢复（measurement-first）。

## 提交

| 项 | 值 |
| --- | --- |
| 版本 | `v1.0.0-数据计量恢复` |
| Attempt ID | 163894 |
| 挑战 ID | `challenge-c429b75d` |
| 提交时间（北京时间） | 2026-12-15 14:29 |
| 状态 | scored（已出分） |
| 得分 | **0**（已出分，`scored` / `final`，`scoreIsFinal: true`；出分时间 2026-12-15 14:51 北京时间） |
| 查询命令 | `playground status --attempt-id 163894 --json` |

<!-- platform-verbatim attempt=163894 -->
- 查询时间：2026-12-16 15:29（北京时间）
- status：scored；score：0；outcome：failed
- resultsJson.harbor_status：scored；resultsJson.non_scored_subtype：null
- scoringState.scoreIsFinal：true；scoringState.state：final
- scoringDetails.summary：Received and graded in full. The grader did not find a complete, genuinely-derived solution — have your agent work the problem through and verify its result before resubmitting.
- execLog：无
- 出分时间（北京时间）：2026-12-15 14:51（updatedAt 2026-12-15T06:51:34+00:00）
- 提交时间（北京时间）：2026-12-15 14:29（createdAt 2026-12-15T06:29:52+00:00）
<!-- /platform-verbatim attempt=163894 -->

## 好任务

面向「只剩一张 PNG/JPG 曲线图 + 一份 meta.json 坐标说明，需要把图中可辨认的
数据估读出来并重绘成可编辑矢量图」的任务。适用对象：二维折线图与竖棒图；
横轴线性，纵轴线性 / 对数 / 按坐标框高度比例。典型输入：`curve.png` +
`meta.json`（刻度、轴类型、轴名称、系列名/颜色/图表类型）；期望产出：
`data.csv`（表头 `series,x,y`）、可编辑 `figure.svg`、统一契约 `result.json`，
以及本方向特有的计量证据 `metrology.json`。

明确不处理：自然照片、概念插画、复杂工程图纸的矢量化；三维图、饼图、雷达图；
把原图位图整体嵌入 SVG 冒充矢量；找回已丢失的原始测量记录（本技能只做估读）。

为什么值得做：历史资料数字化最大的风险不是「读不出」，而是「读错了却看不出来」。
本方向把每个恢复值当作一次测量，给出可追溯的标定证据与不确定度，并用重投影
保真度客观证明 CSV 确实反映了原图，让下游使用者能判断数据可信到什么程度。

## 好作品

入口 `SKILL.md`（合法 YAML frontmatter）声明运行契约（`/input`、`/app/work`、
`/app/output`）与不可 override 的判定规则；竞赛固定 CLI 为
`digitize.py <image> <meta.json> <output_dir>`。脚本分工（`scripts/`）：

- `meta.py`：容错读取 meta.json（轴/系列/刻度多别名）→ 统一内部规格。
- `imread.py`：Pillow 优先，stdlib PNG 解码兜底（JPG 无 Pillow 时诚实失败）。
- `calibrate.py`：绘图框检测 + 刻度检测；以「框边缘=轴极限」为主标定，刻度做
  验证（偏差>3px 降级）；meta 像素刻度权威；对数轴在 log10 空间拟合；比例轴用框高。
- `extract.py`：按声明颜色最近邻分离系列（抗锯齿加权），无颜色时 k-means 兜底；
  折线逐列亚像素质心，竖棒基线锚定列段+顶边中位数；逐点 sigma 传播。
- `reproject.py`：把恢复 (x,y) 映回像素与原图系列像素比对（覆盖率 + RMSE）。
- `svgwrite.py`：由 meta 驱动重绘可编辑 SVG（真实 `<text>` 与 polyline/rect）。
- `make_examples.py` / `selftest.py` / `svg_preview.py`：合成示例生成、端到端
  自检、本地目检预览光栅器。

主要判断规则：两轴标定置信度 high/medium、每个系列都有数据、平均重投影覆盖率
>=0.6 才记 `success`；否则诚实 `partial` 并在 `uncertainty` 写明原因。复用到新
案例只需替换图片与 meta.json，CLI 不变。参考文档见 `references/`。

## 好效果

仅使用**标注为合成**的自备样例验证（官方数据集只随包提供 public-manifest，
无官方测试图，未做官方基准评测，不编造分数）。`scripts/selftest.py` 真实执行
`digitize.py` 跑 5 个合成案例 + 退化 + 确定性，共 **74 项检查全部 PASS**：

- 线性双系列 / 对数 y / 分组竖棒 / 比例 y / meta 像素刻度：系列分清、CSV 表头
  正确、case_id 正确、契约字段齐全。
- 数据保真：归一化 RMSE < 0.04（相对真值）；重投影覆盖率 ≈ 1.00，折线像素
  RMSE 0.25–0.63px（亚像素），竖棒 ≈ 2px（顶边量化）。
- SVG：无 `<image>`/base64，`<text>` 数 >= 8，每系列有矢量图元，颜色与 meta 一致。
- 退化：meta 缺失 / 图像损坏 → `partial` 且 exit 0；确定性：两次运行 CSV/SVG 逐字节一致。

目检方式：本会话模型不支持图像输入，故采用客观像素级重投影保真度 + 生成
「输入↔重绘」对照图（`outputs/final/preview/contact_*.png`）供人工目检。

仍会失败/受限：无 meta range 且刻度检出不足时标定降级；严重抗锯齿/低对比/
系列同色重叠会分离失败；JPG 无 Pillow 不可读；竖棒顶边量化带来约 1–2px 误差；
比例轴依赖完整框顶边检出。这些情况一律诚实 `partial`，不伪造数据。
