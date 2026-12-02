# v1.0.0-探针

- 新增能跑通的最小骨架：一条 `scripts/run.py` 读取 `/input/case.json` 与 `task.md`，从给定材料（文本、表格、BibTeX、PDF 文字层、DOCX 文本）按章节原样写入可编辑的 `manuscript.md`，在 `/app/output/result.json` 预填 `case_id`、`output_contract` 字段、事实来源映射、运行状态和不确定性。
- 结果不全时写 `status=partial`，并在 `limits` 说明缺失章节；不补造材料外事实，不加期刊模板或参考文献管理器等方向检查。
- 夹具含 `case.json`、`task.md` 以及无预抽取文本旁路的示例 PDF，本地运行退出码 0，主文件 `result.json` 与 `manuscript.md` 已落盘。
- 父版本：无。
