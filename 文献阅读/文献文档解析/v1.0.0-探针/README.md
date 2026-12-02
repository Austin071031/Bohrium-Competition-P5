# literature-document-parse（v1.0.0-探针）

文献文档解析的最小可运行骨架。给 Agent 一条命令，把 PDF 文本层按页写进 `/app/output/result.json`，并预填 `case_id`、`output_contract` 字段、证据和运行状态。

## 适用

输入是 `/input/case.json`、`/input/task.md` 以及案例里的科研 PDF。不要用领域标签编造正文。本探针不加多栏顺序、复杂表格、公式结构或 OCR 方向检查。

## 调用

技能安装目录一般为 `/skills/weekly-skill`。

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --case /input/case.json \
  --input-root /input \
  --work /app/work \
  --output /app/output/result.json
```

本地夹具把 `/input`、`/app/work`、`/app/output` 换成对应目录即可。命令退出码 0 且写出 `result.json` 即为主产物落盘。完整提取但没有章节/表格/公式结构时，`status` 为 `partial`，并在 `limits` 里说明缺什么。

## 方法

1. 分类：解析 `case.json` 中的材料路径，找不到时再扫描输入目录里的 `.pdf`。
2. 有界提取：先用 `pdftotext -layout`，没有再用 PyMuPDF；不改阅读顺序，不补字。
3. 契约预填：写入题面要求的输入标识、解析结果、证据、运行状态；案例 `output_contract` 里多出来的字段标 `draft`。
4. 交付核验：检查必填字段和 JSON，然后落盘。
5. 一条运行命令：即上面的 `run.py`。

## 限制

- 只处理已有文字层的 PDF。扫描件、加密件、空文字层会写成 `undetermined` 或 `refused`，不会猜字。
- 不回答案例里的问题；如有问题会记在 `uncertainty`。
- 依赖运行镜像中的 `pdftotext` 或可导入的 `fitz`（PyMuPDF），不在技能包里放二进制。
- 示例输出只作接口示意，不是正式案例答案。

## 文件

- `SKILL.md`：英文说明与调用方式（frontmatter `name` 为 `literature-document-parse`）
- `scripts/run.py`：上述五段职责
- 本 README：中文使用说明
