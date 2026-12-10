# 造自己的案例与金标准

本包用 `case.json` + `task.md` + 稿件三个文件描述一个案例。想验证技能在你自己的
论文上是否有效，照这个模板做，不要改脚本。

## 一、三个文件

### `case.json`

```json
{
  "case_id": "YOUR-CASE-001",
  "materials": ["paper.md"],
  "review_facets": ["审查研究设计类型与所回答的研究问题是否匹配"],
  "output_contract": {
    "review_report": "逐条问题、位置、严重度和修改建议",
    "basis": "稿件原文、证据与待复核项",
    "status": "通过、问题、待复核和未检查项"
  }
}
```

- `case_id` 必填，会原样写进 `result.json`，闸门会核对批次与交付物的 `case_id` 一致。
- `materials` 列文件名。PDF 也行，`prepare_case.py` 依次尝试 `pdftotext`、`pypdf`、
  字节级抽取、OCR，全部失败时降级到页级定位。
- `review_facets` 会变成 `references/audit-protocol.md` 的遍历面。
- `output_contract` 里每个键都会在 `result.json` 顶层出现同名字段，值由
  `contract_map()` 做同义映射；映射不到的键写 `null` 并在 `limits` 里记一条。

### `task.md`

写成编号要求，每条独占一行或独占一个列表项。`prepare_case.py` 会把它们转成
`REQ-01`、`REQ-02`…，`finalize_result.py` 给每条一个状态：
`issue` / `pass` / `to_recheck` / `not_checked`。

### 稿件

`paper.md`、`paper.pdf` 或 `paper.txt`。第一行写标题，`##` 起章节名（Abstract、
Methods、Results、Discussion、References 等）；表格用 Markdown 管道表，标题行写
`Table 1.`，脚本据此建表结构与行号。

## 二、造金标准

金标准就是你手工标出的“真实缺陷清单”，每条至少写四样：

| 字段 | 说明 |
| --- | --- |
| 主题 | 一句话，例如“三次 t 检验未校正” |
| 规则号 | 必须能在 `references/rule-registry.md` 找到，否则闸门会拒 |
| 严重度 | 与规则上限一致；`critical` 只给会推翻主结论的缺陷 |
| 定位 | `paper.md:L12` 或 `paper.md:Table 1:r4`，不能只写章节名 |

再加上“预期 0 误报”的反例清单：把你知道**不是**缺陷的地方列出来（有意设置的对照、
明确标注的假设、带引用的转述、合计正确的表格），用来检查技能有没有把正常写法报成错。

## 三、跑一遍

```bash
python3 scripts/prepare_case.py --input your_case --work work
# 读 work/stat_checks.json 与 work/absence_scan.json
# 按 work/queue.json 写 work/findings/batch_NN.json
python3 scripts/check_evidence.py --work work --input your_case --output out --strict
python3 scripts/finalize_result.py --work work --input your_case --output out
```

## 四、判读自己的结果

不看分数，看四件事：

1. `evidence.recompute` 里 `inconsistent` 的条目，你是否都写成了 finding，且
   `defect_class=error`。
2. `evidence.absence` 里 `state=absent` 且 `applicable=true` 的要素，你是否都判读过。
3. 金标准里每一条是否都能在 `findings[].rule_id` 找到对应；找不到的是漏报。
4. `findings` 里有没有金标准之外、且你自己不认的条目；有就是误报。

漏报与误报都要回到 `references/rule-registry.md` 看是该规则“判不了”，还是判读口径
错了。前者应写 `needs_review`，后者应改判读。

## 五、不要做的事

- 不要在 `case.json` 里写答案。金标准放包外，或放在本目录的单独文件里，不改脚本。
- 不要让模型自己算 t 分布。算错了没人发现；`stat_checks.json` 里的值是可复核的。
- 不要把“未报告”写成“未做”。前者要 `absence.verified` 与 `hits: 0`，后者需要证据。
