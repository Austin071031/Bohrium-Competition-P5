# CHANGELOG

## 1.0.0

首版。

- 一条 `run.py` 完成：读案例 → 解析底图 → 解析掩膜 → 文本级补丁 → 独立核验 → 追加账本 → 预填契约 → 出前后对照。
- 支持四类属性改动：颜色、材质（pattern/gradient 引用）、形状（rect/circle/ellipse/diamond/triangle/hexagon/rounded）、素材替换（SVG 内联或位图内嵌）。
- 目标与保护集支持对象 id、`data-label`、文本标签、bbox 区域，以及"除某对象外其余全部"。
- 版本账本记录每轮父版本、底图 sha256、改动清单、保护集与产物 sha256；底图解析失败或有歧义时 `blocked`。
- 核验为独立读回：元素集合、画布、非目标元素原文、文本节点、目标属性逐项比对。
- 前后对照输出为 SVG（并置 + BEFORE/AFTER 标注），不依赖栅格后端。
