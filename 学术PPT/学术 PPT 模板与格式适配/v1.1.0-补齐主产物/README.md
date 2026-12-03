# v1.1.0-补齐主产物（模板继承 + 原生表格移植）

学术PPT模板与格式适配，Skill `academic-ppt-template`。在父版本（74063/138978 字节同源）基础上，补上一个父版没做对的主产物行为：**起始稿里的原生表格（`a:tbl`）不再被丢弃，而是连同行、列、数字一起移植进模板页**。其余行为与父版一致。

## 目录

| 文件 | 说明 |
|---|---|
| `SKILL.md` | 技能本体 |
| `scripts/adapt_deck.py` | `run` / `finalize` / `selftest` |
| `references/layout-rules.md` | 版式与字号规则 |
| `schemas/result.schema.json` | `result.json` 字段 |
| `examples/mini/` | 合成示例，标明 EXAMPLE ONLY，不得写入真实 deck |
| `skill-dependencies.json` | Python ≥ 3.9，无第三方包 |
| `CHANGELOG.md` | 本版变更 |
| `SUBMISSION.md` | 覆盖表与出分卡 |

## 使用

```bash
python3 scripts/adapt_deck.py run --input /input --work /app/work --output /app/output
python3 scripts/adapt_deck.py selftest
```

## 本版新增

使用者少做的一步：研究者演示时，不再需要把起始稿里的数据表手工重新粘贴回幻灯片——脚本把原生表格连同行、列、数字原样移植进模板页，表格数据与源材料可逐格核对。
