# SUBMISSION

## 好任务

文献知识图谱如果把同名术语、转述和跨篇数值合成一个结论，读者无法回到原文核对。

## 好作品

`kg-align-query-gate` 聚焦过程质量控制。运行：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

输入是 `/input/case.json` 与两篇论文材料。输出是 `/app/output/result.json`。

## 好效果

合成示例里两篇论文的 DOI 保持分开，XRD/TiO2 等同名术语不跨篇合并，查询不少于 3 条且带回定位。这是本地合成自检，不是平台分数。
