# academic-manuscript（探针骨架）

学术论文写作的最小可运行骨架。评测环境安装路径为 `/skills/weekly-skill`。

## 一条运行命令

```bash
python3 /skills/weekly-skill/scripts/run.py
```

默认读取 `/input/case.json`、`/input/task.md` 以及案例给出的材料，工作目录 `/app/work`，主产物写入 `/app/output/result.json`，并同时写出可编辑稿件 `/app/output/manuscript.md` 和 `fact_source_map.json`。

## 能做什么

- 按案例或题面列出的章节模板组织稿件；材料里有的段落原样写入对应章节，并标注 `file:line`（PDF 为页码）。
- 数值、单位、样本量、图注和参考文献条目只来自给定材料，不补造材料外事实。
- 材料中没有的必需章节显式标为缺失，留待人工确认。
- 同一条件、同一单位下的数值冲突只标记、不裁决。
- `result.json` 预填案例里的 `output_contract` 字段和 `case_id`；不能确定的写实测事实并标 draft。

## 不能做什么（本骨架的边界）

- 不生成材料中不存在的摘要、引言或讨论，不把趋势写成因果。
- 不对扫描件做 OCR，不解析图片内容。
- 不提交预制答案，不把示例输出冒充正式案例结果。
- 未实现期刊模板排版、参考文献管理器，也没有按题面可选方向做额外检查；那些留给后续提分。

## 示例

`examples/` 中的输入与 `examples/output.sample/` 中的示意输出仅用于说明接口，不是正式测试案例，也不是平台案例结果。本地可用：

```bash
python3 scripts/run.py \
  --input examples/input --work /tmp/academic-manuscript-work --output /tmp/academic-manuscript-out
```

依赖 Python 3.8+ 标准库。若材料中有 PDF，需要环境中的 `pdftotext`。
