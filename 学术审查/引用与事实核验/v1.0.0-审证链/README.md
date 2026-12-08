# 引用与事实核验 Skill

`citation-fact-audit` 把一篇论文全文和一份审查任务，转成一份可回查的
`result.json`：每条问题都有定位、逐字原文、来源身份与状态、四值判定、
严重度、修改建议和规则号。脚本只做抽取与闸门，语义判定由模型完成。

## 安装与依赖

- Python 3.8+，仅用标准库。
- 可选：`pdftotext`（PDF 文本层）、`pypdf`（Python PDF 回退）、
  `pdftoppm` + `tesseract`（扫描件 OCR）。
- 不需要网络，不需要安装第三方包，不读取作者个人文件。
- 把整个版本目录放到 `/skills/weekly-skill` 即可被 Agent 调用；本地可
  直接从本目录运行。

## Quickstart

```bash
# 1. 抽取文本、主张、引用、数字、要求与队列
python3 scripts/prepare_case.py --input /input --work /app/work

# 2. 按队列逐批判读，写到 /app/work/findings/batch_NN.json
#    每批之后跑闸门
python3 scripts/check_evidence.py --work /app/work --strict

# 3. 合并、透传契约、生成 result.json 与 audit_report.md
python3 scripts/finalize_result.py --input /input --work /app/work --output /app/output
```

不带参数时三条命令分别使用 `/input`、`/app/work`、`/app/output`。
`prepare_case.py` 会打印 `NEXT ACTION:`，写明批次数、第一档条数和下一条命令。

本地示例：

```bash
python3 scripts/prepare_case.py --input examples/minimal --work /tmp/audit-work
python3 scripts/finalize_result.py --input examples/minimal --work /tmp/audit-work --output /tmp/audit-out
```

## 输入

| 路径 | 用途 |
| --- | --- |
| `/input/case.json` | 案例编号、`output_contract`、可选审查面。 |
| `/input/task.md` | 任务要求；逐条转成 `REQ-01...`。 |
| `/input/**` | 论文全文、PDF、附录、被引来源、表格等。 |

PDF 会优先走 `pdftotext -layout`，再尝试 `pypdf`，再退到字节级文本块，
最后才尝试 OCR。任何一步失败都写入 `input_inventory.json` 的 `degraded`，
不抛栈。扫描件保留页标记，定位退化到页级，不补造行号。

## 输出

| 路径 | 内容 |
| --- | --- |
| `input_inventory.json` | 材料清单、路径别名、字符数、页数、文本层比例、SHA-256、工具与降级说明。 |
| `text/*.txt`、`text/*.lines.json` | 正文与行号/页码映射；所有定位回到这里。 |
| `claims.json` | 切句后的主张，含定位、原文、章节、是否带引用/数字、类型。 |
| `citations.json` | 标记到条目的绑定，含孤儿、歧义、未被引条目。 |
| `numbers.json` | 数值三元组与同量异值候选组。 |
| `requirements.json` | 任务要求与对应检查项。 |
| `queue.json` | 三档队列，每批 8 条，第一档分层。 |
| `findings/batch_NN.json` | 模型逐批判读结果。 |
| `/app/output/result.json` | 主产物，固定键 + 契约透传键。 |
| `/app/output/audit_report.md` | 由 `result.json` 渲染的逐条表 + 覆盖表。 |

`result.json` 的 `findings[]` 有定位、原文、判定、严重度、修改建议、依据、
复核路径和来源对象；`evidence.checked_clean` 记录查过但没有问题的句子；
`coverage` 记录六类问题和五个章节的检查状态；`changes` 记录每批判了几条、
报了几条、降级了哪几条。

## 适用与不适用

适用：有全文或可解析材料的科研论文、预印本、报告；需要逐条审查引用支持、
事实一致性、方法设计、统计报告、论证链、学术规范；需要把结论落到行、页、
表或图，并让第二个人按记录复核。

不适用：没有正文、只有标题或摘要且任务要求具体数值判断；需要联网核验
DOI/撤稿状态；需要学科专属事实裁决；需要润色、综述写作或数据建模。这些
情况下只输出可核验的有限结论，并在 `limits` 写明边界。

判据不依赖学科词表。它只判材料内部一致性、句子与所引段落的语义关系，以及
输入里能看到的规范声明；不替代作者、编辑或领域专家对研究结论的判断。

## 判定与严重度

- 四值：`supported`、`partially_supported`、`unsupported`、`undetermined`。
- 过度推断六型：人群外推、因果升级、幅度放大、确定性升级、条件剥离、
  版本漂移；另设 `citation_chain` 与 `quote_drift`。
- 四级：`critical`、`major`、`minor`、`suggestion`。严重度按“改不改结论”
  定，不按读起来严不严重定。
- `major`/`critical` 必须有反证检查记录；没有就降置信度，不带病交付。

## 失败处置

| 情况 | 处置 |
| --- | --- |
| PDF 无文本层 | 保留页标记，页级定位，`line_map: false`，OCR 可用则先 OCR。 |
| PDF 完全解析失败 | 写出零字符 inventory；finalize 写 `status: failed`。 |
| 被引全文不在输入 | `undetermined` + `source_not_in_input`，不判 `unsupported`。 |
| 孤儿/歧义引用 | 报 B1，不替作者选一条顺手的条目。 |
| 撤稿/更正信号 | 按 `references/source-status.md` 记录状态与定位。 |
| 预算将尽 | 只判第一档，其余写 `not_checked` 的 `budget`，状态 `partial`。 |
| 同一条连续两次闸门失败 | 降为 `undetermined`，写 `uncertainties`，继续。 |

## 复跑与自检

```bash
python3 -m py_compile scripts/*.py
python3 scripts/selftest.py
```

`selftest.py` 在临时目录造案例、跑全链、注入合规与伪造 finding、检查
逐字引文/DOI/快照/变更计数闸门、连跑三次比对字节一致，并验证缺材料时仍
写出 `status: failed`。退出码 0 才算通过。

## 版本与维护

- 版本：`v1.0.0-审证链`。
- 维护：只改脚本内的机械规则或文档中的判定规则；每次改动后跑
  `selftest.py`，保持 `result.json` 结构不变。
- 规则号变更必须同步 `references/rule-registry.md` 与
  `references/output-schema.md`。
- 不把运行输出、账号凭证、临时 JSONL 或二进制文件放进本目录。
