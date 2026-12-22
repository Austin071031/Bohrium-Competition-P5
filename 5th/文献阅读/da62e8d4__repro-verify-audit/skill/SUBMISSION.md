# SUBMISSION

## 好任务

复现结论如果没有来源定位、真实运行和复算容差，数字接近也不能说明方法被验证。

## 好作品

`repro-verify-audit` 先记账本，再跑包内方法，最后只接受通过闸门的比较。运行：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

输入是 `/input/case.json` 与案例材料。输出是 `/app/output/result.json`。

## 好效果

合成示例里 method_a 通过闸门，method_b 因超出容差被拒绝，缺失原仓库和 alpha 冲突都保留。结论为 partially_reproducible。这是本地合成自检，不是平台分数。
