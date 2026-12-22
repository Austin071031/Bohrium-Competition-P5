# formula-mathml-ledger

上游数据真实性方向：从 MathML 建公式结构账本。

评测环境技能装在 `/skills/weekly-skill`。输入是 `/input/case.json` 与 `/input/task.md`，公式材料常见为 `artifacts/source-formulas.xml` 与 `artifacts/publisher-source.xml`。

```bash
python3 /skills/weekly-skill/scripts/run.py
python3 scripts/selfcheck.py
```

合成示例不是正式案例。无公式对象时报告 `insufficient_evidence`，不反推公式。
