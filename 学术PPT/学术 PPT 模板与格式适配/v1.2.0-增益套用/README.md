# v1.2.0-增益套用（听众时长收束 + 行距先于字号 + 同版式标题对齐）

学术PPT模板与格式适配，Skill `academic-ppt-template`。在父版本 v1.1.0-补齐主产物（attempt 140040，62.3333）基础上，只做三处会改变 `deck.pptx` 正文、段落行距或标题坐标的行为，对准题面「使用增益」「创新增益」两格：

1. **听众与时长收束页内行数**——有分钟和页数时，每页正文行数上限 `max(2, min(6, round(分钟/页数*2)))`；科普/非专业/public 再减 1（下限 2），组会/同行/expert 用原上限。超上限的行原样移入该页备注，不删、不改写、不新造句子。
2. **先收行距再降字号**——先保持原字号按 1.35→1.20→1.05 试行距并写入 `a:lnSpc`，仍放不下再降字号（90%/80%，下限不变）。原字号原行距已放得下的形状不改字号也不改行距。
3. **同一版式标题纵坐标对齐**——同一版式上漂移 >20000 EMU 的标题 `y` 收到该版式标题占位符的 `y`，只改幻灯片形状，不动母版/版式/主题。

父版本已经做对的守成行为保持不变：主题/母版/版式字节继承、占位符原地替换、字号下限（标题 20pt/正文 14pt）、溢出进备注、图片 contain/`noChangeAspect`、原生表格移植、页脚日期页码保留、`evidence_map` 带 file:line、先写 pptx 再导出、导出失败 `status=partial` 且退出码 0。

## 目录

| 文件 | 说明 |
|---|---|
| `SKILL.md` | 技能本体 |
| `scripts/adapt_deck.py` | `run` / `finalize` / `selftest` |
| `references/layout-rules.md` | 版式、字号、行距与标题对齐规则 |
| `schemas/result.schema.json` | `result.json` 字段 |
| `examples/mini/` | 合成示例，标明 EXAMPLE ONLY，不得写入真实 deck |
| `skill-dependencies.json` | Python ≥ 3.9，无第三方包 |
| `CHANGELOG.md` | 本版变更 |
| `SUBMISSION.md` | 覆盖表、夹具退出码与出分卡 |

## 使用

```bash
python3 scripts/adapt_deck.py run --input /input --work /app/work --output /app/output
python3 scripts/adapt_deck.py selftest
```

## 本版新增

使用者少做的两步：按听众和时长把页内行数收束进备注，不再逐页手删；同一版式的标题纵坐标不再逐页手调。脚本把这两步和「溢出先收行距、再降字号」写进一条命令，并把 `brief`（听众/分钟/请求页数/每页行数上限）与 `pages[]`（每页可见词在 PDF 文本层的覆盖比例）留在可复核记录里，供平台在同一案例上做公平对照。
