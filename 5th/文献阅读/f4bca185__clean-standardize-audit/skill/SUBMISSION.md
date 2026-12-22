# SUBMISSION

## 好任务

抽取表同时有同义栏目、单位差异、重复抽取和缺值。错并不同条件，或覆盖原值，都会让统计表无法复核。

## 好作品

`clean-standardize-audit` 按账本、换算、身份闸门、审计四步清洗。运行：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

输入是 `/input/case.json` 与案例材料。输出是 `/app/output/result.json`。

## 好效果

合成示例里 R1/R2 在换算后同为 3.2 eV，标为重复抽取；R3 的 77 K 不与 300 K 合并；R7 与 R9 因来源不同保持分开。这是本地合成自检，不是平台分数。
