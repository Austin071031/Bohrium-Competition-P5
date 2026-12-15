# 来源句段重排

编辑已经圈定 E01…E0n。这份 Skill 不另写句子，只把同一段里已有的子句删重复、去掉套话前缀，或把带数字的子句挪到段首。替换稿里的每个词都能在原段找到。

使用者不必再做这几步：

1. 从 Word 黄标或 `[[ ]]` 里分出可改片段和锁定文字。对应 `fidelity_checklist.provenance` 里的 `locked_copy`。
2. 删掉完全重复的句子，并确认数字和引文还在。对应 `drop_duplicate`。
3. 去掉闭合套话前缀，或把一条不含否定、不含引文的数字子句移到前面。对应 `strip_lead` 和 `move_front`。
4. 对上原稿与改稿。对应每段的 `original`、`replacement` 和 `provenance`。

```bash
python3 scripts/assemble.py --input examples/synthetic --work /tmp/prov-work --output /tmp/prov-out
```

Harbor 上不带参数，读 `/input`，写 `/app/output/result.json`。只依赖 Python 3.8+ 标准库。

限制：不会换近义词；套话里若有数字或否定就不删；引文子句不搬动；批注只记录、不执行。合成示例 `examples/synthetic` 不是 C01–C03。自检：`python3 scripts/selftest.py`。
