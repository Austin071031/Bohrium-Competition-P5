# SUBMISSION

## 好任务

下游程序需要可解析的 Nanopublication 图，同时每条边仍能回到原文。

## 好作品

`nanopub-export-audit` 先拆条款、绑定引文、过闸门，再导出 JSON-LD 与 TriG。运行：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

输入是 `/input/case.json` 与论文。输出是 `/app/output/result.json`、`nanopubs.jsonld`、`nanopubs.trig`。

## 好效果

合成示例把 conversion 55% 与 purity 88% 拆开并写入图；未通过闸门的条款不进图。这是本地合成自检，不是平台分数。
