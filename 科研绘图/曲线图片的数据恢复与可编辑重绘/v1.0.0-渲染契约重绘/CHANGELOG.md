# CHANGELOG — v1.0.0-渲染契约重绘

## v1.0.0（2026-12-15）
- 初版：方向 B·下游渲染工程 / 可编辑性与渲染契约审计。把 meta 编译成显式渲染契约，用闸门客观证明 SVG 可编辑、风格忠实、矢量几何可反演回数据表。
- 文档模型：命名分组（title/frame/grid/x-ticks/y-ticks/x-label/y-label/series-*/legend）；标签皆真实 <text>，数据皆 polyline/rect；无 <image>/base64/foreignObject/文字转路径。
- 审计闸门：编辑性 E_*（无位图、刻度文字数、轴名/图例/标题、每系列矢量）+ 风格 S_*（颜色/刻度值/图例名）+ 往返 R_*（反演 SVG 自身框几何复现 data.csv）。
- 提取刻意精简（颜色最近邻 + 列质心/竖棒列段），工程预算集中在契约与审计。
- 合成夹具（SYNTHETIC，脚本生成、无二进制）：双峰折线/对数 y/分组竖棒/比例 y/meta 像素刻度；selftest PASS 101/101（含退化、确定性、闸门敏感性篡改必拒）；往返归一化 RMSE=0.0000。
