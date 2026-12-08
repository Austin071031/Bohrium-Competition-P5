# 如何扩一个本地案例

`examples/minimal` 只用于自检，不是正式案例。扩题集时复制它的四个文件：

```text
your_case/
  case.json
  task.md
  paper.md          # 首页第一行写 EXAMPLE — illustrative only, not an official case
  gold_findings.json
```

`gold_findings.json` 只用于本地回归，不随包冒充正式答案：

```json
{
  "case_id": "EXAMPLE-your-case",
  "expected": [
    {
      "finding_id": "F-001",
      "type": "citation_overreach",
      "category": "citation_support",
      "rule_id": "B2",
      "claim_locator": "paper.md:L8-L8",
      "claim_quote": "the exact sentence from your paper",
      "source": {
        "work": "the cited work",
        "publication_status": "unknown",
        "year": null,
        "venue": "",
        "doi_or_id": "",
        "access": "not_in_input",
        "version_status": "unknown",
        "locator": "refs.json:ref[1]",
        "snapshot": "",
        "quote": ""
      },
      "verdict": "undetermined",
      "support_gap": "source_not_in_input",
      "severity": "major",
      "revision": "name the evidence class needed",
      "basis": "B2; the cited full text is absent from the input.",
      "counter_evidence_checked": true,
      "confidence": "medium",
      "recheck": "open paper.md L8 and refs.json ref[1]"
    }
  ],
  "checked_clean": [
    {"claim_id": "C-002", "claim_locator": "paper.md:L7-L7",
     "basis": "the sentence was checked and no issue was found"}
  ]
}
```

然后运行：

```bash
python3 scripts/selftest.py --case examples/minimal
```

`--case` 会复制该目录到临时输入，跑 `prepare → 注入 gold → check → finalize`，
并断言每个 `type` 与 `verdict` 都在结果中出现。正式提交包只带
`examples/minimal`，不要把你自己的正式案例或金标准放进包内。

## 造案例的最小要求

1. 六类问题各至少一处可判的东西。
2. 摘要、方法、结果、讨论四个章节都有条目。
3. 至少一条来源只在参考文献里、正文不在输入内，用来验证 `not_in_input`。
4. 至少两条干净句，用来验证 `checked_clean`。
5. 所有定位都能在 `paper.md` 的行号上复现；不要写不能回查的页码或 DOI。
6. 首页第一行保留 `EXAMPLE` 标记；不得使用正式案例的标题、DOI 或结论。
