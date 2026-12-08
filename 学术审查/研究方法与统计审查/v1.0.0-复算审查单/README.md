# 研究方法与统计审查：复算审查单

一个可被 Agent 加载的技能：读入一篇稿件与 `task.md`，走完研究设计、变量定义、
统计方法、样本量、结果报告五个检查面，输出一份带定位、逐字原文、缺陷类、
状态、严重度、依据和修改建议的审查单。

差异点不是"多写意见"，而是三件事同时落地：

1. **能算的就重算。** p 与统计量/自由度、置信区间与标准误、人数守恒、表内加和、
   2×2 效应量、样本量公式，由 `recompute.py` 按 R1–R14 复算并记录输入与容差。
2. **说"没报告"先证明。** 每个缺项主张先在全文档检索该要素的术语；有命中就改判
   "报告了但不足"或撤条。
3. **每条都能回查。** `locator` + 逐字 `quote` + 规则号 + 复核命令，缺一项就过不了
   闸门。

## 安装与依赖

- Python 3.8+，只用标准库。
- 可选：`pdftotext`（poppler）用于保留版式的 PDF 抽取；`pypdf` 作为第二顺位。
  两者都没有时退回字节级文本块抽取；仍取不到文本层则按扫描件降级到页级定位。

## Quickstart

```bash
# 1. 机械准备：文本、行号、章节、数字候选、要求、三档队列
python3 scripts/prepare_case.py --input /input --work /app/work

# 2. 抄统计事实（模型写 /app/work/stat_facts.json），然后复算
python3 scripts/recompute.py --work /app/work

# 3. 写缺项主张，再举证
python3 scripts/verify_absence.py --work /app/work

# 4. 判读：每批 8 条，写 /app/work/findings/batch_NN.json
python3 scripts/check_evidence.py --work /app/work --strict

# 5. 合并、契约透传、渲染
python3 scripts/finalize_result.py --input /input --work /app/work --output /app/output
```

平台运行时技能安装在 `/skills/weekly-skill`，因此第一条命令的规范写法是：

```bash
python3 /skills/weekly-skill/scripts/prepare_case.py --input /input --work /app/work
```

## 输入与输出

| 输入 | 说明 |
| --- | --- |
| `/input/case.json` | `case_id`、材料、`output_contract`、审查面 |
| `/input/task.md` | 必须逐条回答的要求；缺失时从 `case.json` 的审查面生成默认要求 |
| 稿件 | PDF / Markdown / 纯文本；PDF 优先 `pdftotext -layout` |

| 输出 | 说明 |
| --- | --- |
| `/app/output/result.json` | 主产物；固定键 + 契约键并列 |
| `/app/output/audit_report.md` | 由 `result.json` 渲染的逐条表与覆盖表 |

`result.json` 的 `findings[]` 每条包含：`facet`、`category`、`rule_id`、
`defect_class`、`state`、`severity`、`locator`、`quote`、`reported_values`、
`recompute` 或 `absence`、`impact`、`basis`、`revision`、`recheck`。

## 五个检查面与六类审查

- 五面：P1 设计、P2 变量、P3 统计方法、P4 样本量与效能、P5 结果报告。
- 六类：`fact`、`citation_support`、`method`、`statistics`、`argument`、`norms`。
- 两个字段都必填：`facet` 记缺陷落在哪个面，`category` 记它属于哪类审查。

## 判定口径

- 严重度按"改不改结论"定，不按缺陷类型批量定级。
- `error` 才能配 `critical`；`insufficient` 与 `norms` 最高 `major`；
  `suggestion` 只能配 `suggestion`；`needs_review` 最高 `major`。
- 数值类结论必须带 `recompute`，或在 `basis` 写明 `not_recomputable` 的具体理由。
- 缺项类结论必须带 `absence.verified = true`；要素不适用于当前设计类型时拒绝。
- 事后效能只作描述，不能单独用来判"样本量不足"。
- 四舍五入差、SD/SE 未注明、单位写法不统一不判 `error`。

## 适用与不适用

适用：有可解析正文（或可退化到页级）的实证研究稿件；任务要求逐条审查设计、
变量、统计、样本量与报告。学科不限，判据是文档内部一致性与方法学规则。

不适用：没有正文却要求具体数值判断；需要联网核验 DOI 或撤稿状态；需要学科专属
事实裁决；需要文献综述、翻译、润色、代写审稿结论或投稿决策。

## 限制

- 图表只按 caption 与可读文本判断；图片里的数值不估读。
- 扫描件无文本层时定位退化到页级，`line_map: false`，`status` 通常为 `partial`。
- 原始数据、协议、统计输出不在输入内时写 `needs_review`，不猜。
- 引用只在方法学引用影响判断时审查；不联网确认文献存在性。
- selftest 验证链路与闸门，不代表平台分数；包内不写自评分或对照分。

## 失败处置

`prepare_case.py` 把异常写进 `input_inventory.json` 的 `degraded`，不抛栈：

| 情况 | 处置 | 状态 |
| --- | --- | --- |
| 无稿件 | 写 `failed` 结果，保留清单 | `failed` |
| PDF 无文本层 | 页级定位，`line_map: false` | `partial` |
| PDF 工具缺失/损坏 | 依次退回 `pypdf`、字节级 | `partial` |
| 只有摘要 | 方法/结果/讨论记 `not_applicable` 并写理由 | `partial` |
| 统计输出缺失 | R 检查记 `indeterminate`，条目 `needs_review` | `partial` |
| 预算不足 | 未判条目进 `coverage.not_checked`，理由 `budget` | `partial` |
| 引文对不上 | 修定位，不改数字；仍对不上则撤条 | 闸门拦截 |

## 维护与扩展

- 规则表 `references/rule-registry.md` 55 条，每条有严重度上界与"能判/判不了"。
- 复算表 `references/stat-recompute.md` R1–R14；缺项表 `absence-proof.md` 15 个要素。
- 扩题集按 `examples/CASE_TEMPLATE.md`；`scripts/selftest.py` 展示全链与负例。
- 版本 `v1.0.0-复算审查单`；改规则或脚本时同步 `CHANGELOG.md` 并重跑 selftest。

## 复跑自检

```bash
python3 scripts/selftest.py
```

自检在临时目录复制 `examples/minimal`，跑 prepare → 事实 → 复算 → 缺项举证 →
判读 → check → finalize，并覆盖改词引文、假 DOI、越界定位、严重度组合、
缺项未改判、计数不等、删除稿件等负例。退出码 0 表示全部断言通过。
