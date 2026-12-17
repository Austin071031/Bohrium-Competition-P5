# 研究前沿与趋势分析 Skill

一条命令把固定的本机文献材料做成四类可检查的研究趋势产物：年度产出趋势、主题演化、分阶段代表作、有边界的研究空白。本版先把语料里的文件归一为「工作」（预印本与见刊版是一篇），再在归一后的语料上计数。

- 赛道：深度研究与文献综述
- 题目：研究前沿与趋势分析（挑战 ID `challenge-073af7d3`）
- 版本：`v4.0.0-语料归一`（父版本 v1.0.0；本版在计数前先解析语料身份：文件数 ≠ 工作数）
- 作品位置：本目录（提交包根）。入口 `SKILL.md`；运行入口 `scripts/run.py`；自查 `scripts/selftest.py`

## 它解决什么

科研人员判断一个方向“现在做到哪、往哪走、哪里还空着”，靠的不是一次检索，而是把同一主题下跨年份的文献放到一起看。现成 Agent 在这件事上的典型失败是把检索结果前若干条当“前沿”、把关键词热度当“趋势”、把术语换了说法当“新兴主题”、把“没检索到”当“研究空白”。

这道题要求把这四件事做成可运行、可复核的最小成果。判断做对与否不看整理了多少篇、画了多少张图，而看：趋势是否有可核对的年度分布支撑、演化是否说清“什么时候因为什么变化”、代表作是否覆盖各阶段且口径可说明、空白是否有排除证据而不是检索遗漏。

## 怎么用

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL=/app/submission
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" 2>/dev/null && pwd)"
[ -f "$SKILL/scripts/run.py" ] || { echo "skill not found" >&2; exit 2; }
python3 "$SKILL/scripts/run.py"
```

路径可显式映射：`--input <输入> --work <工作> --output <输出>`；`--stage prepare|finalize` 可分步。

- **输入**：`/input/case.json`（字段名不固定，支持别名/camelCase）、`/input/task.md`、`/input/**` 材料（PDF 全文、文本、元数据 JSON）。
- **输出**：`/app/output/result.json`（题面 `output_contract` 每个键 + `case_id`）、`evidence_matrix.csv`、`run_report.md`。
- **预算**：64 请求 / 900 秒 / 单次 16384 tokens。管线内 **0 次模型请求**、**不联网**，真实 10 个来源约 5 秒出产物。

## 语料身份（本版新增）

文件不是工作：同一 DOI、同一 arXiv 号、或标题词 Jaccard ≥ 0.75 的两个文件归一为一个工作，carrier 取最像见刊版的文件；元数据里有记录但没有文件的进 `ghost_records`，只作溯源、绝不计数。`corpus_identity` 给出工作表与版本链，`reconciliation` 逐条对账（文件 = carrier + 被并 + 不可读 + 不可引用；记录 = 匹配 + 幽灵；计数 + 无年 = 工作数），`all_pass` 失败会落 `run_status=partial`。

## 四个产物

| 产物 | 对上哪条考察内容 | 是什么 |
| --- | --- | --- |
| `time_trend` | 时间趋势 | 声明年份口径后的逐年**工作**数（预印本/见刊版只计一次）、转折点判据、口径敏感性表、并排的按文件序列 |
| `theme_evolution` | 主题演化 | 每个主题词的年份、轨迹（出现/增长/持续/断续/衰退）、子主题首次年份、术语漂移两义对照 |
| `representative_works` | 代表性工作 | 分阶段代表作，选取规则明示（方法首创加权，非总被引），带阶段覆盖率 |
| `research_gaps` | 研究空白 | 带原文未决陈述 + 检索范围 + 排除条件的空白；跨来源重复提出单独分组 |

## 关键方法（每条都能被复核）

1. **年份口径显式声明，不默认**。每个来源从三处取年，各自带页码与行号：见刊行（只在**首页**读，因为第 9 页的年份是被引文献的年份）、arXiv 编号 `YYMM`（**不是**页眉的版本日期）、元数据（只作溯源）。产物用逐来源的解析年份（见刊→arXiv→元数据），单口径序列仍计算并放在 `time_trend.basis_sensitivity`；峰值年份随口径变化时 `basis_changes_conclusion` 会写明。
2. **产出变化要分类，不能只报数**。`|delta| >= 2` 且当年至少 2 个来源才算 `turning_point`，否则是 `single_year_fluctuation`；判据写进每一行。
3. **主题只在有可引用片段时报告**。`references/theme_lexicon.json` 只决定查什么词，不是“主题存在”的断言。无匹配片段记 `not_evidenced_in_material`；只在无年份来源出现的记 `present_but_undatable`。
4. **术语漂移两侧都引**。同一个词两个含义（如 decomposition 是网络内模块还是预处理），两条用法各带定位引用，`same_name_different_meaning` 置真。
5. **代表作不是被引排序**。本机材料没有引用数，规则明示且不依赖引用数：主题在全语料首次出现的来源（方法首创，含长尾）权重 2 倍，再看阶段内主题广度。
6. **空白要比“没找到”更硬**。空白必须 (a) 引原文未决陈述、(b) 给检索范围、(c) 给排除条件；表注、表格行、指标说明永远不能当空白。同一强线索且至少 3 个共享实词才算跨来源重复提出。

证据闸门 fail-closed：每条判断的引文须逐字存在于命名来源，且须落在记录的页上；唯一可修复则修复留痕，否则拒收。

## 适用与限制

- 只处理本机材料；不做联网检索、不做单篇逐句精读、不重跑论文实验。
- 语料是本机便利样本：某阶段的来源数是**材料覆盖**，不是该领域的产出量；`uncertainty.bias_notes` 明写这一点。
- 材料没有引用数，代表作不使用总被引口径，也不假装使用。
- 词表决定查什么词，词表外的主题无法报告；因此 `theme_evolution.lexicon_is_a_claim` 为 `false`。
- 材料缺失、无法判断、运行失败在 `run_status.status_breakdown` 里分三类陈述；任何情况都仍写出 `result.json`。
- 依赖：核心管线仅标准库；PDF 首选外部 `pdftotext`（poppler-utils），缺失时回退可选 `pypdf`。

## 自查

```bash
python3 "$SKILL/scripts/selftest.py"
```

十五组夹具 + 一次确定性重跑，**PASS 58/58**、退出码 0。夹具全部由字面文本现场生成，不需要 PDF 工具链。
