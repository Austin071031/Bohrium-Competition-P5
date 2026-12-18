# v1.2.0-模型主路账本兜底

父版 v1.0.0=97；v1.1.0=90（回退）。本版恢复父版语义 + 模型主路。

## 恢复父版 97 语义
- OCR 默认 `eng`；`--ocr-lang` 可选 `auto`/`chi_sim+eng`（中文源图显式开启）。
- 整串 rewrite/delete 命中宽松回退（无完整命中时不丢定位）。
- `min_scale=0.82`；核验只要求 新墨 + 字库覆盖 + 语言；`all_verified` 条件同父版。

## 模型主路（题面要求）
- `inventory` 读取 `environment/resources.yaml` 原文与可用 OCR 语言。
- `prompt --mode final|clean` 生成盒级精确 prompt。
- `model-check` 对模型产图做独立像素/语言/OCR 审计（edit_method=image_edit_model）。
- `apply --base` 支持在模型干净底片上重贴确定性文字；不合格回退 `apply`+`verify`。

## 双语与字号（渲染层，非闸门）
- 双语显式两行：按 `bilingual_order` 排序、副行 `bilingual_secondary_scale`(默认0.86)、逐行选字体。
- `min_font_size`/`line_spacing` 读取；`min_font_size_ok`/`overflow` 仅建议记录，不翻转 verified。

## 安全修正
- en/preserve 目标不因词表存在而误译。
- 整串 rewrite/delete 有 ≥85% 完整命中时丢弃短节点相似命中；否则回退父版命中。

## 移除 v1.1.0 回退源
- 原子标签 0.85 硬覆盖、min_font_size 硬下限、overflow 硬失败、强制两行标题。

## 验证
- 双语 6/6、en(含词表)3/3 不误译不误伤、中文源图 2/2、干净底片 6/6、model-check 接受/拒绝均正确；编辑区外像素 0。
