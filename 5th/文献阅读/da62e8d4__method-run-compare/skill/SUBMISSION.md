# SUBMISSION

## 好任务

只转述论文表格、不真正运行候选方法时，无法判断实测指标是否落在事前容差内。

## 好作品

`method-run-compare` 运行包内脚本，保存命令与环境，再比较实测值和论文容差。运行：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

输入是 `/input/case.json` 与案例材料。输出是 `/app/output/result.json`。

## 好效果

合成示例里 method_a 实测 0.81，落在 0.82±0.02 内；method_b 实测 0.55，超出 0.70±0.02。这是本地合成自检，不是平台分数。
