# SUBMISSION

## 好任务

表面相近的去除率如果指标、染料或预算不同，就不能放进同一列做平均。比较之前必须先判定可比条件。

## 好作品

`comparability-gate` 读取工单和真实论文，抽出六轴后逐对判定。只有全部轴一致才允许定量综合。运行：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

## 好效果

合成示例里 P1 与 P2 通过闸门，P3 因污染物和指标不同被标为 noncomparable，且没有进入 pooled_values。这是本地合成自检，不是平台分数。
