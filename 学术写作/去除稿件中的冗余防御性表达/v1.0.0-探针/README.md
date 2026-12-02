# remove-defensive-wording

去除稿件中冗余防御性表达的探针骨架：读取 `/input/case.json` 与 `/input/materials/` 中的研究记录、完整原稿和编辑要求，把完整讨论正文落到 `/app/output/discussion.md`，并预填带 `case_id`、`result.text`、`evidence`、`status`、`uncertainties` 和 `output_contract` 的 `result.json`。

一条命令：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

本地夹具：

```bash
python3 scripts/run.py --input /path/to/input --work /path/to/work --output /path/to/output
```

依赖仅为 Python 3.8+ 标准库；遇 PDF 时使用 `pdftotext`。

## 管线

1. 分类：按文件名和 `case.json` 字段区分原稿、研究记录和编辑要求；逐句标记是否能在研究记录中找到依据。
2. 有界机械修复：只做空白规范化，原样保留讨论措辞。本骨架不删除退让或疑虑。原稿已经合适时允许保持原样。
3. 交付核验：`discussion.md` 与 `result.json` 可解析，证据定位为 `source_discussion.txt:行号`。
4. 契约预填：写入题面列出的 `case_id`、`result.text`、`evidence`、`status`、`uncertainties`，并套用 `case.json` 中的 `output_contract`。不能确定的字段标 draft，不留 FILL。
5. 一条运行命令，见上。

本题 content 写明运行输入为 `/input/case.json` 与 `/input/materials/`，工作目录 `/app/work`，最终结果 `/app/output`。官方 `environment/output-contract.md` 位于未能下载的 Wenyon 数据集中；本骨架按 content 已列出的字段预填。

本骨架不声称已完成对无据疑虑和空泛退让的清理，因此结果多为 `partial` / 部分完成。
