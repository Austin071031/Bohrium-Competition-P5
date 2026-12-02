# v1.0.0-探针

- 新增能跑通的最小骨架：一条 `scripts/run.py` 读取 `/input/case.json` 与 `task.md`，从 PDF 文本层按页抽出文字，在 `/app/output/result.json` 预填 `case_id`、`output_contract` 字段、证据和运行状态。
- 结果不全时写 `status=partial`，并在 `limits` 说明缺少章节、表格与公式结构。不加多栏顺序、复杂表格、公式识别或 OCR 方向检查。
- 夹具为带文字层的示例 PDF（无预抽取文本旁路），本地运行退出码 0，主文件 `result.json` 已落盘。
