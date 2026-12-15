# v2.0.0

首个版本，方向是**下游渲染与保真**：不决定术语，只把已经确认的标签排进原图并证明不动非目标图形。

- `skeleton`：OCR 多尺度/多 PSM/瓦片定位，输出标签候选、box、置信度，作为人工写 map 的坐标参考。
- `resolve`：把 map 中的 old/new 绑到 OCR box；未命中的标 `unmatched` 并留 placeholder，不静默跳过。
- `render`：真实字库量测、混排字体、槽位换行/受限缩字、长标题 `target_lines`、双语行栈与行间缩放、旧字色轴擦除和背景重建。
- `compose`：只把模型候选的编辑区复制回原图，保护框强制回填原像素；`--base` 可把干净底片交给 renderer。
- `audit`：画布尺寸、编辑区外像素、保护框变化、槽位适配、保护框/标签重叠、字库覆盖、最小字号、语言、旧墨残留和 OCR advisory 回读；全部通过才 `success`。
- `finish`：按 `output_contract` 落盘并写 `result.json`。

本地验证：合成示例 6/6，长标题两行、双语两行、阈值删除残墨比 0、保护框 0 像素变化、编辑区外 0；另用 map+resolve 流程验证 3/3。
