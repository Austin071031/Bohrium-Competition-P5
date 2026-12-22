# SUBMISSION

## 好任务

科研翻译如果漏段或并段，读者无法把一句译文指回原文。本题要把真实文献做成段号一一对应的双语对照。

## 好作品

`bilingual-align-render` 读取真实论文，按段翻译并渲染对照表。运行：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

输入是 `/input/case.json` 与论文文件。输出是 `/app/output/result.json` 与 `bilingual.md`。

## 好效果

合成示例生成连续 `P001`… 槽位，图注单独成段，覆盖检查 `complete=true`。这是本地合成自检，不是平台分数。
