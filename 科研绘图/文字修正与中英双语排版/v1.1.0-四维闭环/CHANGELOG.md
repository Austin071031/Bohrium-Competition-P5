# v1.1.0-四维闭环

父版：`v1.0.0-文字真值账本`（平台 97/100）。本版保留文字真值账本，补齐四个维度里可能丢分的环节。

## 语言版本与 OCR

- `--ocr-lang auto`：安装 `chi_sim` 时合并 `eng` 与 `chi_sim+eng`；中文行保留，纯英文行以 `eng` 为准，跨语言重叠行过滤。
- 双语词表输出显式 `lines`；按 `font_rules.bilingual_order` 排序，副行按 `bilingual_secondary_scale`（默认 0.86）缩小，每行独立选择拉丁/中文字库。
- 词表只在目标语言为 `zh` / `bilingual` 时作为翻译权威；`en` / `preserve` 不会因为题面是中文而误译。
- `--rewrite` 的新字符串支持实际换行或 `\n`，形成显式行栈。

## 排版与字号

- 读取并执行 `font_rules.min_font_size`；读取 `line_spacing`（0.8–2.5）。
- 长标题（新文本 ≥ 1.35×旧文本且 ≥ 16 字符）强制两行；中文优先在标点处断开。
- `labels_check` 记录每行 `font` / `size_px` / `scale`，以及 `min_font_size_rule`、`min_font_size_ok`。

## 文字准确与不误伤

- OCR 先拆成原子标签段，token/rewrite/delete 都在原子段上匹配。
- 整串 rewrite/delete 的覆盖阈值提高到 0.85；短节点不会因与长标题相似而被连带改写。
- 仍保留 OCR advisory 与 `unmatched_requests`，不静默丢请求。

## 生图模型

- `inventory` 读取 `environment/resources.yaml` 原文。
- `prompt --mode clean` 生成 clean-plate 提示词；`apply --base` 支持在模型底片上重贴确定性文字；`verify` 仍以原图为基准审计。
- 模型路径可选；没有模型或底片不合规时使用纯确定性路径。VLM/视觉工具用于最终图稿独立复核。

## 验证

- v1.1.0 合成验证：双语 6/6、中文源图 2/2、长标题防误伤 1/1、token/删除 2/2、模拟干净底片 6/6，编辑区外像素均为 0。
