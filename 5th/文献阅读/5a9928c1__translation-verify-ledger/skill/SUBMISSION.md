# SUBMISSION

## 好任务

科研翻译的关键错误往往不是文笔，而是数字、否定、公式和文献编号被改掉。本题要求译文仍能按原文核验。

## 好作品

`translation-verify-ledger` 先锁定术语并对齐段落，再逐段核验事实片段。运行：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

输入是 `/input/case.json` 与论文文件。输出是 `/app/output/result.json`。

## 好效果

合成示例保留 `0.12 eV`、`12.4%`、`[3]` 和 `$E = \sum_i h_i$`，两处 `did not` 仍带否定，复核队列为空。这是本地合成自检，不是平台分数。
