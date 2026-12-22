# translation-verify-ledger

这道题要解决的是译文看起来通顺、但数字、否定、公式或引用已经偏离原文的问题。

这份 Skill 让使用者少做的步骤：

- 不用人工逐段核对 `12.4%`、`[3]` 和公式是否还在。
- 不用自己判断否定有没有被译丢，漏检会进入 `review_queue`。
- 术语锁定和段号对齐在核验前完成，复核时能直接指回原文。

运行：`python3 scripts/run.py`。输入是 `/input/case.json` 与真实论文。输出是 `/app/output/result.json`、`bilingual.md` 和 `review_queue.json`。

合成示例：`python3 scripts/selfcheck.py`。示例不是正式案例。
