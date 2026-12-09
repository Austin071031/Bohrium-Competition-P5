# 引用与事实核验：v5.0.0-分层归并

这是一份可被 Agent 加载的 Skill，也是一条能在本地复跑的引证核验链。它把一篇论文变成一张可逐条回复的核验单：每条问题带定位、逐字原文、立场、类型、严重度依据、反证检查和可执行修改建议；引用类问题还带来源判定（是否支持、缺口在哪、来源是否在输入内）。

算得出来的事不由模型算。算术复算、缺项检索、同量冲突、引用上下文、**同一估计值的分层区间复核**
五件事在 `prepare_case.py` 里先算完并落成带 id 的工件，模型只负责判读，闸门负责对账。

v5 相对 v4 只改一条：**区间复核按人群分层**。v4 只按“估计值相同”分桶，于是把
“同一数值、不同人群”的巧合当成矛盾——真实论文里 `1.09` 既是全队列合并估计，又是二级医院
亚组的估计，v4 把亚组区间并进了摘要 vs 正文表的冲突里，多报两条。v5 的桶键从 `(估计值)`
改成 `(估计值, 分层)`：只有同一人群（`overall` 对 `overall`，或同一亚组名）才比较，亚组复用
合并估计不再误报。真实论文上验证：基础做法 precision 33%（1 真 2 假），本版 precision 100%（1 真 0 假）。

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
python3 scripts/prepare_case.py --input examples/minimal --work /tmp/cit-work
python3 scripts/selftest.py
```

`prepare_case.py` 会先清掉自己上一次的 `text/`、`findings/`、`claims.json`、`citations.json` 等中间产物，不动 `/app/output`。结尾打印 `NEXT ACTION:`，写明批次数、第一档条数和下一条命令。

### 五个预计算工件

| 工件 | 已经算好的事 |
| --- | --- |
| `stat_checks.json` | S1 百分比对 k/n、S2 区间中心、S3 估计值在不在自己的区间内、S4 统计量+df 反推 p、S7 p 与区间同不同向、S8 表行合计、S9 比例越界、S12 比例口径；每条带 `check_id` 与状态 |
| `numeric_conflicts.json` | 同一指标名在两节取不同值（指标名须与数字相邻，`95% CI` 不计） |
| `interval_conflicts.json` | 同一估计值（`est (lo, hi)` 形式）在同一个人群分层内带不同 95% 区间即命中；分层为 `overall` 或具名亚组，亚组复用合并估计不算冲突 |
| `absence_scan.json` | 九个规范要素的命中数、命中行与全部同义词 |
| `citation_contexts.json` | 引用句与绑定条目配对，附条目标题里的设计、撤稿/更正/预印本信号、输入内可引段落、设计与主张错配标记 |

不一致的复算、区间冲突与零命中的要素已经进了第一档队列。回答这些条目时，`recompute`/`absence`/`also_at` 块要与工件一致，闸门逐字段比对。


## 输入

| 文件 | 说明 |
| --- | --- |
| `case.json` | 必读；`case_id`、材料、`output_contract`、可选 `review_facets`/`checks` |
| `task.md` | 必读；每条要求拆成 `REQ-01` 起的编号 |
| 论文 PDF/MD/TXT | 主张、数字、引文与被引段落的唯一来源；可有多份材料 |
| `environment/resources.yaml` | 可选；只有其中列出 OCR 工具时才尝试 OCR |

`task.md` 不存在时，依次读 `case.json` 的 `review_facets`、`checks`、`requirements`、`focus`、`must_check`；都没有才用六类各一条加四组对照作为默认要求。要求只从输入读，不自拟。

## 输出

### `/app/output/result.json`

固定键：`case_id`、`status`、`requirements`、`findings`、`evidence`、`coverage`、`changes`、`limits`、`output_contract`；`output_contract` 点名的键按原样并列在同一层。

- `findings[]`：每条含 `locator`、`quote`、`stance`、`issue_type`、`category`、`rule_id`、`severity`、`severity_basis`、`revision`、`basis`、`counter_evidence_checked`、`status`、`confidence`、`recheck`；引用支持类另含 `citation`（`verdict`/`support_gap`/`source`）；复算类另含 `recompute`（`status`/`reported`/`recomputed`/`tolerance`）；缺项类另含 `absence`（`verified`/`hits`/`terms_searched`）。
- `evidence.checked_clean[]`：查过且没有达到问题门槛的句子，带定位和一句依据。
- `evidence.linkage`：引用支持、引用绑定、承诺—交付、跨节数字四组。
- `coverage`：六类、四组链接、六节、文本完整性、队列总数、已判读数、未检查项。
- `changes[]`：每批判读量，只记过程，不写效率分。
- `status`：`success`、`partial`、`failed`。截断、预算未判完或契约键无内容时只能是 `partial`。

### `/app/output/review_report.md`

由 `result.json` 渲染，逐条表行数等于 `findings` 条数；不新增判断，不含自评分。

## 判读标尺

1. **立场六态**：`author_claim`、`result_report`、`cited_view`、`hypothesis`、`stated_assumption`、`control_design`。判别顺序见 `references/claim-taxonomy.md`。假设、对照、转述不得报成作者矛盾。
2. **引用四值判定**：`supported`、`partially_supported`、`unsupported`、`undetermined`。来源不在输入只能写 `undetermined` + `access: not_in_input`。见 `references/section-linkage.md`。
3. **来源状态机**：`retracted`、`corrected`、`preprint`、`published`、`unknown`，规则 SRC-01/02/03。见 `references/source-status.md`。
4. **推理链七型**：RSN-01 结论跳跃、RSN-02 隐含假设、RSN-03 替代解释、RSN-04 相关当因果、RSN-05 以偏概全、RSN-06 循环论证、RSN-07 忽略反证。见 `references/reasoning-rules.md`。
5. **严重度三判据**：影响主结论吗；可修正吗（改一句/补证据/无法补救）；影响可复现吗。按回答落 `critical`/`major`/`minor`/`suggestion`，不按“读起来严不严重”。见 `references/severity-rules.md`。

## 误报防线

- **逐字闸门**：`quote` 必须出现在定位区间内；只归一空白、引号和连字符，不改写原文。来源引文同样过闸门。
- **来源可核查**：`access: in_input` 必须有选段定位与逐字引文；参考文献表条目本身不能当“来源段落”。`access: not_in_input` 必须空引文，判定只能 `undetermined`。
- **立场防线**：`contradiction` 两侧都必须是 `author_claim`，各带双锚；一侧是假设、对照或转述时，改报 `linkage_break`/`evidence_gap` 或不报。
- **反证检查**：`critical`/`major` 必须在全文找过限定条件、已交付的承诺、已排除的替代解释；找不到才写 `counter_evidence_checked: true`。
- **同口径检查**：跨节数字先核对分母、亚组、时间点和舍入；口径不同写 `to_recheck`，不写矛盾。
- **截断诚实**：`truncated: true` 时禁止“全文审查完成”式表述，未覆盖节写 `not_checked` + `reason: truncated`。

## 适用范围与不适用

适用：有可解析正文的实证论文、综述性论证、报告型材料；中英文均可；PDF、Markdown、纯文本均可。判据依赖文本内部的立场、强度、设计与引用对应关系，不依赖学科词表。

不适用：文字润色与语言优化；查重与学术不端判定；参考文献格式风格检查；原始数据重分析与统计复算；投稿策略与期刊选择；需要外部数据库或联网才能裁决的学科事实与来源状态（这类写 `to_recheck`）。越界产物不加分，也会挤占预算。

## 失败处置

`prepare_case.py` 把失败写进 `input_inventory.degraded`，不抛栈、不中断。`references/failure-modes.md` 列了通用 18 条与引用专用 5 条，每条给出 `status` 与 `limits` 写法。要点：

- 无正文 -> `status: failed`，仍写出可读的 `result.json`。
- 扫描件 -> 页级定位 `paper.pdf:p7`，`line_map: false`。
- 截断 -> `partial`，未覆盖节 `not_checked`，理由 `truncated`。
- 引用源不在输入 -> `to_recheck`，判定 `undetermined`，不判“引用不支持”。
- 有标记无条目（orphan）-> `citation_overlap` 类判定，报 `orphan_citation`（CIT-03）。
- 章节缺失 -> 记 `sections_missing`，不补造内容。

## 复跑与维护

```bash
python3 -m py_compile scripts/*.py
python3 scripts/selftest.py
```

`selftest.py` 在临时目录跑完整链：示例夹具的 stance 分类、六类第一档队列、四条引用链路锚点、五条合规 finding、九类负例（伪引文、章节名定位、假设侧矛盾、空泛建议、反证锚点越界、来源引文未命中、零命中要素塞进 clean、有命中要素谎报缺失、`changes` 对账）、三次 finalize 逐字节相同、两条不变量（引用句不得把自己当来源、样例必须每个要素都有声明）、**区间复核正负例**（同一估计值两区间命中、同一估计值同区间不算冲突、亚组复用合并不算冲突且不把亚组区间并进合并冲突）、无稿件、截断变体，以及扫描 PDF、仅摘要、无讨论节、无 `output_contract` 四种退化输入。退出码 0 才算通过。

版本：`v5.0.0-分层归并`。维护信息见 `CHANGELOG.md`；扩题集见 `examples/CASE_TEMPLATE.md`。新增得分点的真实案例 A/B 见 `_ab5/ab_run.py` 与 `_ab5/ab_table.md`（本地复现，不是平台白板）。

## 边界声明

本 Skill 不生成预置答案，不按标题或 DOI 硬编码结论，不写自评分、不写与基础 Agent 的分数差。平台在同一批案例上生成对照；本包只交付可核对的事实与记录。
