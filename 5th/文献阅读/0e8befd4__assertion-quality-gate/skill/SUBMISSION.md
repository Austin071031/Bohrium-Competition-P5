# SUBMISSION

## 好任务

过宽断言、找不到原文的引文、缺失来源，会让机器可读导出无法复核。

## 好作品

`assertion-quality-gate` 对候选句做 Q1–Q6 失败即停检查。未通过的句子进入 `rejected_spans`。运行：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

输入是 `/input/case.json` 与论文。输出是 `/app/output/result.json` 和 `quality_audit.json`。

## 好效果

合成示例接受 “removed 64% of the salt”，拒绝含两个动词的 “Flux increased and rejection reached 91%”。这是本地合成自检，不是平台分数。
