# SUBMISSION

## 好任务

论文结论如果整段塞进一个断言字段，后人无法逐条判断真假，也无法回到原文。

## 好作品

`assertion-source-ledger` 拆复合句，绑定逐字引文和原文定位，来源只从 case 复制。运行：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

输入是 `/input/case.json` 与论文。输出是 `/app/output/result.json` 和 `source_ledger.json`。

## 好效果

合成示例把 “yield to 71% … and selectivity reached 90%” 拆成两条，引文都能在原文找到。这是本地合成自检，不是平台分数。
