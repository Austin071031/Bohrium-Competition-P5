# formula-math-reasoning

公式解析与数学推理的开荒探针骨架。只做能跑通的最小管线：分类材料、从提供的出版商 XML / MathML 机械抽出 LaTeX 与来源 ID、按原文写变量表、有原文推导句才记步骤、有原文数值才做四则核验，最后把 `result.json` 预填到 `/app/output`。

## 怎么跑

```bash
python3 scripts/run_case.py --input /input --work /app/work --output /app/output
```

评测环境里技能装在 `/skills/weekly-skill`。输入是 `/input/case.json` 与 `/input/task.md`。C01 / C03 常见材料是 `artifacts/publisher-source.xml` 和 `artifacts/source-formulas.xml`。C02 这类没有公式对象的快照，报告 `insufficient_evidence` 或部分完成，不反推公式，不用 0 填空。

## 不会做的事

- 不按常识补变量定义
- 不把缺失对象写成完整推导或复算
- 不提交预制的正式案例答案
- 本仓库版本不领取 GitHub 公开链接附加分
