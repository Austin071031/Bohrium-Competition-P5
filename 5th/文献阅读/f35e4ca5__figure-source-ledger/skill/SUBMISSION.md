# SUBMISSION

## 好任务

科研图表解析要把一张原图和全部原表读成可复核结构。照片没有坐标轴时，硬读曲线会造假。

## 好作品

`figure-source-ledger` 先建来源账本：图片哈希与尺寸、原表逐字表头和单元格、未标注单位、无像素图注缺口。运行：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

## 好效果

合成示例中表头 `Specimen / Strength / Modulus MPa` 与数值 `12.3` 保持原样，`Strength` 记为未标注单位，Figure 2 只进缺口，示意图定量轴标为不适用。
