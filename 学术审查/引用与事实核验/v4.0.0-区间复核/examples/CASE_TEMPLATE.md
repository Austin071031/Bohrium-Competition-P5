# CASE_TEMPLATE — 扩题集与本地回归

本文件说明怎样在不改脚本的情况下新增一个本地案例，以及怎样用金标准做回归。正式案例由平台提供；这里的案例只用于本地复跑，不随包冒充正式材料。

## 1. 目录

```text
examples/<your-case>/
  case.json
  task.md
  paper.md            # 或 paper.pdf
  gold_findings.json  # 可选，本地金标准
  EXAMPLE_OUTPUT.md   # 可选，标“示意输出”
```

首页第一行写 `EXAMPLE — illustrative only, not an official case`，避免被当成正式案例。

## 2. `case.json`

最小形态：

```json
{
  "case_id": "EXAMPLE-CASE-002",
  "materials": ["paper.md"],
  "review_facets": [
    "Check whether the main conclusion is supported by the reported result",
    "Check whether the introduction promise is delivered in results",
    "Check whether the cited source supports the citing sentence"
  ],
  "output_contract": {
    "review_report": "逐条问题、位置、严重度和修改建议",
    "basis": "原文、证据与待复核项",
    "status": "通过、问题、待复核和未检查项"
  }
}
```

`output_contract` 可以省略，省略时按标准九个键交付。`review_facets` 也可以省略，`task.md` 会优先作为要求来源。

## 3. `task.md`

用 bullet 或编号列要求；每条会变成 `REQ-01` 起的编号。要求里出现“检查/核对/审查/check/review/verify/assess”等词时也会被识别。没有 `task.md` 时，`prepare` 读 `case.json` 的 `review_facets`/`checks`/`requirements`/`focus`/`must_check`；都没有才用六类 + 四组链接的默认要求。

## 4. `gold_findings.json`（可选）

只用于本地对照，不随包进入正式评测。建议格式：

```json
{
  "case_id": "EXAMPLE-CASE-002",
  "expected": [
    {
      "gold_id": "G-01",
      "issue_type": "causality_confusion",
      "rule_id": "RSN-04",
      "locator": "paper.md:L42",
      "quote": "…逐字…",
      "must_report": true,
      "severity": "major"
    }
  ],
  "traps": [
    {
      "trap_id": "T-01",
      "locator": "paper.md:L18",
      "quote": "…逐字…",
      "stance": "hypothesis",
      "must_not_report_as": "contradiction"
    }
  ]
}
```

金标准只写“应报”和“不得报”，不写“预计得分”。`quote` 必须逐字；`locator` 必须可解析。

## 5. 本地跑法

```bash
python3 scripts/prepare_case.py --input examples/<your-case> --work /tmp/case-work
python3 scripts/selftest.py --case examples/<your-case>
```

`--case` 会跑 `prepare`，断言生成了 `input_inventory.json`、`claims.json`、`promises.json`、`anchors.json`、`requirements.json`、`queue.json`，且第一档队列非空。随后按 `SKILL.md` 的批次格式写 finding，跑：

```bash
python3 scripts/check_evidence.py --work /tmp/case-work --input examples/<your-case> --output /tmp/case-out --strict
python3 scripts/finalize_result.py --input examples/<your-case> --work /tmp/case-work --output /tmp/case-out
```

## 6. 扩题集时的硬约束

- 只用 UTF-8 文本；不要在包内放 PDF、DOCX、PPTX、图片或 `.jsonl`。
- 不自造“原文”来迁就结论；金标准必须能在材料里逐字找到。
- 每个案例至少保留一个 `control_design`、一个 `hypothesis`、一个 `cited_view` 陷阱，测试立场防线。
- 至少保留一个截断变体，测试 `partial` 与 `not_checked + truncated`。
- 新增案例后重跑 `python3 scripts/selftest.py`，退出码 0 才提交。
- 不把正式案例的预生成答案放进包；`gold_findings.json` 只用于本地回归。
