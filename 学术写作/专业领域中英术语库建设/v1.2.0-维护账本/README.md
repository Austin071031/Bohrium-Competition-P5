# 维护账本（term-ledger-maintain）v1.2.0

中英术语库建设 Skill 的**方向 B：下游版本演进与账本**。

## 这个方向解决什么

术语库的第二类失效方式是**版本演进后账对不上**：合并了两条却没说并到哪、改了字段却查不到改前值、某一行悄悄消失。这一版把"上一版每一行都有且只有一个处置"写成硬不变量。

| 处置 | 含义 |
| --- | --- |
| `retain` | 原样进入新版本 |
| `merge` | 并入另一条，记录去向 ID 与被并别名 |
| `revise` | 保留并改字段，记录 before/after |
| `hold` | 保留在新版本但转入待补证表，写明原因 |

无法给出任何处置的行会让账本失衡，进程报错而不是输出一张更短的表。

## 与方向 A 的区别

同题另有 `v1.1.0-证据闸门`，重心在**收录前**的证据真实性（引文是否字面存在、定位符是否指向正确行）。本版不做那层判定，只负责版本演进后的关联是否仍然成立：合并后证据是否随之转移、修订后改前值是否可查、新增条目会不会分叉出两个 ID。两份 bundle **零共享文件**，各自可独立运行。

## 快速开始

```bash
# Harbor 上（默认 /input、/app/work、/app/output）
python3 /skills/weekly-skill/scripts/run.py

# 本地跑合成夹具
python3 scripts/run.py --input fixtures/synthetic-c03 --work _work --output _out
```

八件产物：`terms.json`、`pending.json`、`sources.json`、`evidence.json`、`changes.json`、`run-log.json`、`summary.md`、`result.json`。

## 自检

```bash
python3 tools/selftest.py
```

32 项断言，覆盖"账本平衡""合并保留目标 ID 且旧 ID 不出现在正式表""修订不改 ID""冲突配对转 hold 而非静默保留""无证据的新增请求 refused 且留待补证行""重跑结果幂等""空表报 partial 而非 complete"。

## 目录

```
SKILL.md                      入口、四类处置、稳定 ID 约束
scripts/run.py                唯一执行体，纯标准库
references/ledger-rules.md    处置判定顺序、合并去向记账、请求语义
references/output-contract.md 八件产物字段契约，含 rows_in/rows_accounted
fixtures/synthetic-c03/       合成夹具（旧表 7 行 + 6 条变更请求）
tools/selftest.py             32 项断言
```

## 已知限制

- 处置顺序里的"检查类请求"只判证据是否齐备与是否属于机械可判的冲突，不做语义裁决。
- 不联网，不声称检索能力。
- `fixtures/synthetic-c03` 的旧表是主办方情景模拟式的合成材料，不是真实历史提交，不能当作学术来源。
- 不带 `--fail-on-unbalanced` 时，账本失衡只写进产物并以 0 退出；Harbor 上请读 `result.json` 的 `ledger_balanced`。
