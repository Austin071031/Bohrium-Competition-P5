# 最小调用示例（合成，illustrative）

本示例说明接口形状，不是正式案例结果。输入为一篇合成的开放标签随机
交叉试验短文（`minimal/paper.md`），内容为演示而虚构。

## 输入

- `minimal/case.json`：`case_id=example-min-crossover`，`example: true`，
  `illustrative: true`，材料指向 `paper.md`。
- `minimal/task.md`：评价任务说明。
- `minimal/paper.md`：合成文献（开放标签、未说明洗脱期、24 人全程完成）。

## 调用

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --case /path/to/minimal/case.json \
  --input-root /path/to/minimal \
  --work /tmp/work --output /tmp/out/result.json
# 可选第二段：读 /tmp/work/span_pack.md，写 /tmp/work/fill/paper.md.json，
# 再 python3 /skills/weekly-skill/scripts/run.py --finalize（其余参数相同）
```

## 示意输出

`minimal/example_result.json` 为上述输入的一次真实运行结果，并额外标
记 `illustrative: true`。要点：

- `证据记录.appraisal[0].study_type = rct_crossover`，命名句定位在方法段。
- 27 行评价覆盖四族；`blinding_participants` 与
  `blinding_outcome_assessor` 因「not blinded (open-label)」判 明确存在；
  `washout` 因「No washout period is stated.」判 证据不足（不是
  明确存在），`overall.level = 高风险`。
- `scale_effects` 含 absence_not_risk（washout 与 harms），前后等级与
  双引文齐全；复核队列 1 条（washout），`human_review_item_count = 1`。
- `证据记录.verification.recheck.status = pass`：引文定位、判级重放、
  总等级与队列重算全部一致。
