# literature-translation（v1.0.0-探针）

文献翻译的最小可运行骨架。给 Agent 一条命令，把原文按页切成段落，写入带空译文槽位的双语对照 `/app/output/result.json`，并预填 `case_id`、`output_contract` 字段、证据和运行状态。

## 适用

输入是 `/input/case.json`、`/input/task.md` 以及案例里的科研 PDF 或文本。不要用领域标签编造正文。本探针不加术语表锁定、长文续译、数字公式核验或译文质量检查。

## 调用

技能安装目录一般为 `/skills/weekly-skill`。

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --case /input/case.json \
  --input-root /input \
  --work /app/work \
  --output /app/output/result.json
```

本地夹具把 `/input`、`/app/work`、`/app/output` 换成对应目录即可。命令退出码 0 且写出 `result.json` 即为主产物落盘。段落已对齐但译文未填时，`status` 为 `partial`，并在 `limits` 里说明缺什么。

## 方法

1. 分类：解析 `case.json` 中的材料路径，找不到时再扫描输入目录里的 `.pdf`，然后是文本文件。
2. 有界提取：PDF 先用 `pdftotext -layout`，没有再用 PyMuPDF；按换页符切页、空行切段，不改阅读顺序，不补字。
3. 契约预填：写入题面要求的输入标识、阅读/解析结果（段落级双语槽位）、证据、运行状态；案例 `output_contract` 里多出来的字段标 `draft`。
4. 交付核验：检查必填字段和 JSON，然后落盘。
5. 一条运行命令：即上面的 `run.py`。

## 限制

- 只处理已有文字层的 PDF 或 UTF-8 文本。扫描件、加密件、空文字层会写成 `undetermined` 或 `refused`，不会猜字。
- 本探针不生成译文。`translation.state` 为 `untranslated` 的槽位不要用大意或改写填上。
- 依赖运行镜像中的 `pdftotext` 或可导入的 `fitz`（PyMuPDF），不在技能包里放二进制。
- 下面的示意输出只作接口示例，不是正式案例答案。

## 最小调用示例（示例，非正式案例）

输入：`case.json` 中 `case_id` 为 `fixture-probe-001`，材料为带文字层的 `paper.pdf`，任务是把原文译为中文并做段落对照。

调用：上述 `run.py` 命令。

示意输出（节选，示例）：`status` 为 `partial`；`reading_result.paragraphs` 里每项有稳定的 `para_id`、`page`、`source_text`、`locator`，以及 `translation.state=untranslated`。`sources` 指向页码与段落。完整译文不在本探针范围内。

## 文件

- `SKILL.md`：英文说明与调用方式（frontmatter `name` 为 `literature-translation`）
- `scripts/run.py`：上述五段职责
- 本 README：中文使用说明
