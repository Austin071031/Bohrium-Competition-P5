# 论文逻辑与论证审查：v2.0.0-一致性核验

这是一份可被 Agent 加载的 Skill，也是一条能在本地复跑的审查链。它把一篇论文变成一张可逐条回复的审查单：每条问题带定位、逐字原文、立场、类型、严重度依据、反证检查和可执行修改建议；没有问题的句子进入 `checked_clean`，不靠“只挑刺”充数。

## 安装与依赖

- Python 3.8+，只用标准库；`prepare_case.py`、`check_evidence.py`、`finalize_result.py`、`selftest.py` 均不依赖第三方包。
- 可选：`pdftotext`（poppler）用于保留版面地抽取 PDF；没有时依次尝试 `pypdf`、字节级文本块。扫描件在 `environment/resources.yaml` 列出 `tesseract` 且本机有 `pdftoppm` 时才尝试 OCR。
- 平台落点：把本目录放到 `/skills/weekly-skill`；输入是 `/input/case.json`、`/input/task.md` 与稿件；工作目录 `/app/work`；产物 `/app/output`。

## Quickstart

```bash
python3 /skills/weekly-skill/scripts/prepare_case.py --input /input --work /app/work
# 按 NEXT ACTION 写 /app/work/findings/batch_01.json
python3 /skills/weekly-skill/scripts/check_evidence.py --work /app/work --strict
python3 /skills/weekly-skill/scripts/finalize_result.py --input /input --work /app/work --output /app/output
```

本地示例：

```bash
python3 scripts/prepare_case.py --input examples/minimal --work /tmp/arg-work
python3 scripts/selftest.py
```

`prepare_case.py` 会先清掉自己上一次的 `text/`、`findings/`、`claims.json` 等中间产物，不动 `/app/output`。结尾打印 `NEXT ACTION:`，写明批次数、第一档条数和下一条命令。

## 输入

| 文件 | 说明 |
| --- | --- |
| `case.json` | 必读；`case_id`、材料、`output_contract`、可选 `review_facets`/`checks` |
| `task.md` | 必读；每条要求拆成 `REQ-01` 起的编号 |
| 论文 PDF/MD/TXT | 主张、数字和引文的唯一来源；可有多份材料 |
| `environment/resources.yaml` | 可选；只有其中列出 OCR 工具时才尝试 OCR |

`task.md` 不存在时，依次读 `case.json` 的 `review_facets`、`checks`、`requirements`、`focus`、`must_check`；都没有才用六类各一条加四组跨节对照作为默认要求。要求只从输入读，不自拟。

## 输出

### `/app/output/result.json`

固定键：`case_id`、`status`、`requirements`、`findings`、`evidence`、`coverage`、`changes`、`limits`、`output_contract`；`output_contract` 点名的键按原样并列在同一层。

- `findings[]`：每条含 `locator`、`quote`、`stance`、`issue_type`、`category`、`rule_id`、`severity`、`severity_basis`、`revision`、`basis`、`counter_evidence_checked`、`status`、`confidence`、`recheck`。
- `evidence.checked_clean[]`：查过且没有达到问题门槛的句子，带定位和一句依据。
- `evidence.linkage`：承诺—交付、摘要—正文、图表—正文、跨节数字四组。
- `coverage`：六类、四组链接、六节、文本完整性、队列总数、已判读数、未检查项。
- `changes[]`：每批判读量，只记过程，不写效率分。
- `status`：`success`、`partial`、`failed`。截断、预算未判完或契约键无内容时只能是 `partial`。

### `/app/output/review_report.md`

由 `result.json` 渲染，逐条表行数等于 `findings` 条数；不新增判断，不含自评分。

## 判读标尺

1. **立场六态**：`author_claim`、`result_report`、`cited_view`、`hypothesis`、`stated_assumption`、`control_design`。判别顺序见 `references/claim-taxonomy.md`。假设、对照、转述不得报成作者矛盾。
2. **推理链七型**：RSN-01 结论跳跃、RSN-02 隐含假设、RSN-03 替代解释、RSN-04 相关当因果、RSN-05 以偏概全、RSN-06 循环论证、RSN-07 忽略反证。见 `references/reasoning-rules.md`。
3. **严重度三判据**：影响主结论吗；可修正吗（改一句/补证据/无法补救）；影响可复现吗。按回答落 `critical`/`major`/`minor`/`suggestion`，不按“读起来严不严重”。见 `references/severity-rules.md`。
4. **跨节四组**：LNK-01、SEC-01、SEC-02、FIG-01、NUM-01。见 `references/section-linkage.md`。

## 误报防线

- **逐字闸门**：`quote` 必须出现在定位区间内；只归一空白、引号和连字符，不改写原文。
- **立场防线**：`contradiction` 两侧都必须是 `author_claim`，各带双锚；一侧是假设、对照或转述时，改报 `linkage_break`/`evidence_gap` 或不报。
- **反证检查**：`critical`/`major` 必须在全文找过限定条件、已交付的承诺、已排除的替代解释；找不到才写 `counter_evidence_checked: true`。
- **同口径检查**：跨节数字先核对分母、亚组、时间点和舍入；口径不同写 `to_recheck`，不写矛盾。
- **截断诚实**：`truncated: true` 时禁止“全文审查完成”式表述，未覆盖节写 `not_checked` + `reason: truncated`。

## 适用范围与不适用

适用：有可解析正文的实证论文、综述性论证、报告型材料；中英文均可；PDF、Markdown、纯文本均可。判据依赖文本内部的立场、强度、设计与章节对应关系，不依赖学科词表。

不适用：文字润色与语言优化；查重与学术不端判定；参考文献格式检查；原始数据重分析与统计复算；投稿策略与期刊选择；需要外部数据库才能裁决的学科事实。越界产物不加分，也会挤占预算。

## 失败处置

`prepare_case.py` 把失败写进 `input_inventory.degraded`，不抛栈、不中断。`references/failure-modes.md` 列了 18 种情况，每条给出 `status` 与 `limits` 写法。要点：

- 无正文 -> `status: failed`，仍写出可读的 `result.json`。
- 扫描件 -> 页级定位 `paper.pdf:p7`，`line_map: false`。
- 截断 -> `partial`，未覆盖节 `not_checked`，理由 `truncated`。
- 引用源不在输入 -> `to_recheck`，不判“引用不支持”。
- 章节缺失 -> 记 `sections_missing`，不补造内容。

## 复跑与维护

```bash
python3 -m py_compile scripts/*.py
python3 scripts/selftest.py
```

`selftest.py` 在临时目录跑完整链：示例夹具的 stance 分类、六类第一档队列、三条合规 finding、四类负例（伪引文、章节名定位、假设侧矛盾、空泛建议）、反证锚点越界、`changes` 对账、三次 finalize 逐字节相同、无稿件、截断变体，以及扫描 PDF、仅摘要、无讨论节、无 `output_contract` 四种退化输入。退出码 0 才算通过。

版本：`v2.0.0-一致性核验`。维护信息见 `CHANGELOG.md`；扩题集见 `examples/CASE_TEMPLATE.md`。

## 主张—证据对齐与跨节一致性（v2 新增）

`prepare_case.py` 在抽取之后跑一次确定性扫描，写 `consistency_scan.json`，在第一次模型调用前就把候选摆出来：

- **设计标签**：从方法/引言判定 `rct`/`cohort`/`cross_sectional`/`observational`/`case_control`/`in_vitro`/`animal`；`temporal_order_present` 只认本研究方法节里真正建立时序的句子（被引队列不算，带否定词的“无法确立时序”也不算）。
- **逐条对齐**：每条作者主张带 `support`（`cited`/`number`/`none`）、强度与 causal 标记；`unsupported_strong` 是无引用也无数字的强主张。
- **方向冲突**：摘要结论与正文方向相反、且两侧有强主张时进 `direction_conflicts`。
- **跨节数值**：只信两类签名——显式物理单位（`%`、`mmHg`、`mmol/L` 等）与计数型样本量的裸整数；同签名在不同章节出现不同值才进 `number_conflicts`。

这些只是候选行，`issue_type` 与 `severity` 仍由模型判定。结果落在 `result.json` 的 `evidence.claim_alignment` 与 `coverage.claim_alignment`，并在 `review_report.md` 渲染成一张对齐表。规格见 `references/consistency-scan.md`。

## 边界声明

本 Skill 不生成预置答案，不按标题或 DOI 硬编码结论，不写自评分、不写与基础 Agent 的分数差。平台在同一批案例上生成对照；本包只交付可核对的事实与记录。
