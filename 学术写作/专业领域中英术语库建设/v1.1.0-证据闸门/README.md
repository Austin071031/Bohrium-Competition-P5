# 证据闸门（term-evidence-gate）v1.1.0

中英术语库建设 Skill 的**方向 A：上游证据真实性**。

## 这个方向解决什么

术语库最容易出的错不是"少收了几条"，而是**收进来的条目查不到出处**：引文是改写的、定位符指向不存在的行、来源标了"未取得全文"却照样被引用。这一版把判定权交给闸门，抽取只负责产出候选。

五道闸门按顺序判，第一个失败项写进 `pending.json`：

| 闸门 | 拦下什么 |
| --- | --- |
| `pair_complete` | 中英文有一侧为空 |
| `quote_verified` | 引文不是来源文件里的字面子串 |
| `locator_present` | 定位符不是 `文件:行号`，或该行不含引文 |
| `scope_recorded` | 来源未读、读取失败或没有阅读范围 |
| `concept_match` | 中英两侧指的不是同一概念 |

`quote_verified` 是这一版的核心：引文从磁盘重读后比对，所以改写的句子、凭记忆写的句子、从别的案例带来的句子都过不去。

## 与方向 B 的区别

本仓库同题另有 `v1.2.0-维护账本`，重心在下游的版本变更、稳定 ID 与合并去向。两份 bundle **零共享文件**，各自可独立运行。

## 快速开始

```bash
# Harbor 上（默认 /input、/app/work、/app/output）
python3 /skills/weekly-skill/scripts/run.py

# 本地跑合成夹具
python3 scripts/run.py --input fixtures/synthetic-c02 --work _work --output _out
```

八件产物写在输出目录：`terms.json`、`pending.json`、`sources.json`、`evidence.json`、`changes.json`、`run-log.json`、`summary.md`、`result.json`。

## 自检

```bash
python3 tools/selftest.py
```

30 项断言，覆盖"基线八件产物齐备""改写引文被拒""删掉来源后不留残留证据""错行号被拒""同一文献两个入口不重复计数""孔容/孔容积合并且记入 changes"。

## 目录

```
SKILL.md                     入口与运行契约
scripts/run.py               唯一执行体，纯标准库
references/gating-rules.md   闸门判定说明与错配表
references/output-contract.md 八件产物的字段契约
fixtures/synthetic-c02/      合成夹具（明确标注非官方案例）
tools/selftest.py            30 项断言
```

## 已知限制

- 概念对应只做机械可判的方向性/数量性错配，表外情况一律放行并在 `usage_boundary` 标注"仅按所引局部原文用法"。
- 不联网，不声称做过检索。C02 的联网搜集能力不在本版范围。
- `fixtures/synthetic-c02` 是为了验证闸门写的合成材料，不是真实文献，不能当作学术来源。
