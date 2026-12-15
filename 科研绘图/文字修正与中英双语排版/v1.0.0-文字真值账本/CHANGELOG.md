# v1.0.0

首个版本，方向是**上游文字真值**：先锁定“图里应该写什么”，再让像素去服从账本。

- `inventory`：读 `case.json`、`task.md`、`capability_scope`、`font_rules`，锁定目标语言版本；没有明确要求时保持原语言，不因中文题面而翻译。
- `build --pair`：只在 OCR 词框内替换目标 token，保留 look-alike 并记录。
- `build --rewrite`：整串重写，自动换行/在有界范围内缩字号，不删科学限定语。
- `build --delete`：按 OCR 命中短语删除，按背景插值重建被擦除区域。
- `build --terms`：从多种 JSON 形态抽取词表，按最长词优先替换；未命中词表的片段保持原文并标 `needs_confirmation`。
- `apply` / `verify`：确定性字面 Unicode 重贴；逐项核对画布尺寸、编辑区外像素、字库覆盖、新字墨迹、语言版本和删除残墨；OCR 只作为建议性回读。
- `finish`：按 `output_contract` 落盘 `figure.png`、`labels_check.json`、`result.json`，缺文件或未定位请求时写 `partial`。

本地验证：`examples/minimal` 合成词表示例 6 个标签全部替换、`p < 0.05` 保持原样、编辑区外改变像素 0；另用合成英文图验证 `MAPs→MMPs` 两处 token 替换和长标题两行重排/阈值删除。
