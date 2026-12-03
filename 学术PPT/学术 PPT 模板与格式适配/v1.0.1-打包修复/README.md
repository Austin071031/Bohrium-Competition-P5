# 74063（模板继承版）

学术PPT模板与格式适配的第 1 个入库版本，Skill `academic-ppt-template` 1.0.0，平台得分 **83 / 100**（attempt 74063）。

## 目录

| 文件 | 说明 |
|---|---|
| `SKILL.md` | 技能本体 |
| `scripts/adapt_deck.py` | `run` / `finalize` / `selftest` |
| `references/layout-rules.md` | 版式与字号规则 |
| `schemas/result.schema.json` | `result.json` 字段 |
| `examples/mini/` | 合成示例，标明 EXAMPLE ONLY，不得写入真实 deck |
| `skill-dependencies.json` | Python ≥ 3.9，无第三方包 |
| `CHANGELOG.md` | 1.0.0 变更 |
| `评测记录.md` | 平台得分 |

## 使用

```bash
python3 scripts/adapt_deck.py run --input /input --work /app/work --output /app/output
python3 scripts/adapt_deck.py selftest
```
