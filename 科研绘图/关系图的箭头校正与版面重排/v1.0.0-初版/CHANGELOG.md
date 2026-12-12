# CHANGELOG

## 1.0.0 — 初版

首个版本。父版本：无。

- 一条命令 `python3 scripts/run.py`：解析 → 对账 → 修正 → 重排 → 渲染 → 核验 → 说明。
- 关系对账：声明关系为唯一真值，逐边分类 `confirmed` / `reversed` / `retyped` / `missing` / `spurious`。
- 方向落实：`direction: reverse` 交换 from/to；`both` 两端加头。
- 箭头语义：激活→箭头、抑制→横杠、普通→圆点。
- 版面重排：最长路径分层 + 目标轴摆放；源朝向与目标朝向不同时强制重排；有界确定性避让；案例声明画布不覆盖。
- 读回核验 15 项，覆盖题面四维：关系方向与端点、可读性（重叠/退化边/出界/空标签）、内容完整（标签逐字、关系数）、交付可用（SVG 可解析、PNG）。
- 契约预填：`case_id` 与可机械推导字段填满，无实测值留 `null` 并记 `uncertainty`。
- 素材解析：图片、SVG、KGML/通路 XML、node-link JSON、CSV/TSV、文本边表，按内容嗅探。
