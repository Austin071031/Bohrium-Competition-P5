# SUBMISSION

## 好任务

文献抽取表常把同一指标写成多种栏目名，清洗时如果覆盖原值，复核就回不到原文。

## 好作品

`extract-value-ledger` 先读真实抽取表，建立来源账本，再投影出清洗表。运行：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

输入是 `/input/case.json` 与案例材料。输出是 `/app/output/result.json`。

## 好效果

合成示例里 R1 保留 `3.20 eV`，R2 保留 `3200 meV`，二者都映射到 `band_gap`；R4 缺值保持空白并进入待确认。这是本地合成自检，不是平台分数。
