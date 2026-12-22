# SUBMISSION

## 好任务

科研论文翻译如果术语漂移，读者无法判断标题里的方法和结论里的方法是不是同一个对象。本题要把真实文献译成可回原文核验的双语结果，术语必须全篇锁定。

## 好作品

`term-lock-ledger` 先读真实论文，建立术语账本，再按锁定译名翻译每一段。运行：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

输入是 `/input/case.json` 与论文文件。输出是 `/app/output/result.json`。

## 好效果

合成示例里 `graph neural network` 在摘要、方法、图注和结论中都译为「图神经网络」，`0.12 eV`、`12.4%` 和 `[3]` 保持原样。这是本地合成自检，不是平台分数。
