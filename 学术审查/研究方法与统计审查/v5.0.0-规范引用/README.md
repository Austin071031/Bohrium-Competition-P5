# 研究方法与统计审查（methods-stats-audit）

把一篇稿件跑成一份作者可以逐条回复的审查单。每条意见都指到具体行、页或表格单元；
凡是能算的数，都在模型判读之前由脚本重算过；凡是「作者没有报告」的结论，都在全文
范围内检索过并留下 0 命中的记录。

## 安装与依赖

- Python 3.8+，仅用标准库（`math`、`re`、`json`、`pathlib`、`subprocess`）。
- 可选：`pdftotext`（poppler）优先用于 PDF 抽取；没有则用 `pypdf`；再没有则按字节级
  文本块抽取；前三者都失败且环境允许时才走 `pdftoppm` + `tesseract` OCR。
- 不需要网络访问、数据库或第三方服务。
- 安装：把本目录整体放到 `/skills/weekly-skill`，不需要编译或安装步骤。

## 快速开始

```bash
python3 /skills/weekly-skill/scripts/prepare_case.py --input /input --work /app/work
```

按它打印的 `NEXT ACTION:` 走。默认路径就是 `/input`、`/app/work`、`/app/output`。

本地用自带示例跑：

```bash
python3 scripts/prepare_case.py --input examples/minimal --work /tmp/w
python3 scripts/finalize_result.py --input examples/minimal --work /tmp/w --output /tmp/o
```

`examples/minimal` 是自造材料，首页标 `EXAMPLE`，不是正式案例。

## 输入与输出

| 路径 | 作用 |
| --- | --- |
| `/input/case.json` | `case_id`、材料清单、`output_contract`、可选的审查面 |
| `/input/task.md` | 每条要求都会被编号，并在结果里各有一个状态 |
| 稿件 PDF/MD/TXT | 唯一允许引用的来源 |
| `/app/work/input_inventory.json` | 材料清单、设计类型、降级记录、文本完整性 |
| `/app/work/queue.json` | 三档队列，第一档上限 40 条，每批 8 条 |
| `/app/work/stat_checks.json` | S1–S10 算术核对结果（已算好，直接取用） |
| `/app/work/absence_scan.json` | A1–A15 缺项扫描，含状态、命中数与词表 |
| `/app/work/numeric_conflicts.json` | 同一量在不同章节取值不同的配对 |
| `/app/work/inference_checks.json` | C1–C5 推断一致性检查与 n 对账分组 |
| `/app/work/findings/batch_NN.json` | 一批判读结果 |
| `/app/output/result.json` | 主产物 |
| `/app/output/audit_report.md` | `result.json` 的逐条渲染 |

`result.json` 固定保留 `case_id`、`status`、`requirements`、`findings`、`evidence`、
`coverage`、`changes`、`limits`、`output_contract`，并把输入契约点名的键并列放在同一层。

## 关键方法

1. **算术归脚本，语义归模型。** `prepare_case.py` 在判读前就把 t/F/χ²/z 与 df 反算 p、
   CI 中心与点估计、k/n 与百分比、表内加和、p 的书写格式算完，写进 `stat_checks.json`。
   模型不再心算，也不会因为算错而报出错误条目。这是相对基础 Agent 最直接的差异。
2. **缺项靠检索，不靠印象。** A1–A15 十五个要素各有固定词表与适用设计类型。扫描结果是
   `absent`、`reported`、`not_applicable` 三态之一。只有 `absent` 才能写「未报告」，
   且必须带 `absence.verified: true` 与 `hits: 0`。随机化、分配隐藏、盲法、注册号对队列
   研究一律 `not_applicable`，写成缺项会被闸门拒绝。
3. **四类缺陷与四级严重度分轴。** `error` 要求有确定的正确答案（复算不一致、两处原文
   互斥、方法与数据结构失配）；`insufficient` 是报告了但缺参数；`norms` 是全文确实没有；
   `suggestion` 是可接受做法的改进。严重度只看「改不改主结论」，与缺陷类无关。
4. **跨节对账与推断一致性前移。** 同一量（比例、估计值、p）在不同章节出现不同值时配成
   `numeric_conflicts.json`；分析样本量跨摘要、正文、表格的取值列进 `n_reconciliation`；
   `inference_checks.json` 报显著性措辞与 p 是否矛盾（C1）、区间方向与 p 是否矛盾（C2）、
   因果动词与非因果设计错配（C3）、多个两两检验未校正（C4）、连续变量中位数二分当归组
   切点（C5）。这些是基础 Agent 只能靠印象给的结论，现在带可核对数值与定位。
5. **逐字引文闸门。** 每条意见的 `quote` 必须在 `locator` 范围内逐字出现，比较前只折叠
   空白、归一全半角与引号。引文不过只改定位，不改引文。

## 适用与不适用

**适用**：有可解析正文（或可退化到页级定位的扫描件）的实证研究稿件；任务要求逐条审查
研究设计、变量定义、统计方法、样本量与结果报告。

**不适用**：没有正文却要求具体数值；需要联网核验 DOI 或撤稿状态；学科专属事实裁决
（例如某个剂量在临床上是否正确）；文献综述、全文翻译、语言润色、代写审稿结论或
投稿决策；从原始数据重做分析。

判据是文档内部一致性与公开的方法学规则，所以跨学科可用，但不能替代领域专家判断。

## 限制

- 复算只覆盖稿件里写出来的数。作者没写的 df、n、效应量不会补，记 `indeterminate`
  并在 finding 里写明缺哪一个。
- 事后效能反算只作描述，不能用来判「样本量不足」。
- 图像内容判不了（输入是文本层）。图像相关结论一律 `needs_review`。
- 被引文献不在输入内时，引用支持只能记待复核，不能判「引用错误」。
- 截断稿件不会给 `success`，未覆盖部分进 `not_checked`。

## 失败处置

`prepare_case.py` 遇到降级不抛栈，写进 `input_inventory.json` 的 `degraded`：

| 情况 | 处置 |
| --- | --- |
| PDF 没有文本层 | 退化到页级定位 `paper.pdf:p7`，状态 `partial` |
| OCR 结果不可读 | 在 `limits` 写明，不从不可读文本报问题 |
| 找不到章节标题 | 记 `section_confidence: low`，改用段落定位 |
| 文本末尾中断 | `truncated`，未覆盖项进 `not_checked`，状态 `partial` |
| 公式与图表数值无法取到 | `needs_review`，写明需要什么才能判 |
| 完全没有正文 | `status: failed`，不编造条目 |

## 自查

```bash
python3 scripts/selftest.py
```

自检建夹具、跑全链、断言通过才退出 0。它覆盖：队列上限与五面覆盖、S1/S4/S8/S10 的
正负例、A1/A2/A4/A9 的适用性、闸门对七类缺陷的拒绝、无 absence 的 `norms` 被拒、
空输入与零批次的诚实交付、以及 finalize 的逐字节确定性。

与基础 Agent 的对照不写在本包内：做法是把同一份未见过的稿件分别交给“只给通用提示词”
和“加载本技能”两条路径，再按平台会机械核验的值逐项比——真实缺陷召回、误报条数、
严重度是否落在规则上限内、定位能否解析且引文逐字命中、缺项是否带 `verified` 与
`hits: 0`、复算条数、`task.md` 要求是否有状态、五面覆盖、重复运行是否逐字节相同。
只比这些能被脚本复算的量，不比文字观感。

## 扩展题集

`examples/CASE_TEMPLATE.md` 写清怎么加自己的案例与金标准：一个目录放 `case.json`、
`task.md` 与材料，金标准用同样的 `findings[]` 结构，只用于本地回归，不进提交包、不冒充
平台案例。

## 版本与维护

见 `CHANGELOG.md`。扩展一个检查项的顺序是：先在 `references/rule-registry.md` 加规则号
与严重度上限，再在 `audit-protocol.md` 写判据，如果可算就在 `prepare_case.py` 加一条 S
规则并在 `selftest.py` 补正负例，最后才在 `SKILL.md` 的判定摘要里提一句。
