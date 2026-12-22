# SUBMISSION

## 好任务

同一指标会以 eV/meV、um/nm 和小数逗号出现。没有公式的换算无法复核，未知单位也不能猜。

## 好作品

`unit-standardize-gate` 按换算表转换已知单位，原值留在表内。运行：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

输入是 `/input/case.json` 与案例材料。输出是 `/app/output/result.json`。

## 好效果

合成示例里 3200 meV 换成 3.2 eV 并保留原单位，12 um 换成 12000 nm，`1,25` 收成 1.25；`micron` 与 `mystery_u` 不换算。这是本地合成自检，不是平台分数。
