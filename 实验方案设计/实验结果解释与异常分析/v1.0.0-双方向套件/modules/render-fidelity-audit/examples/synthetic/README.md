# 合成吸光度动力学最小示例

**本例全部数据均为人工构造的合成数据，仅用于测试渲染与审计，不是正式竞赛案例答案。** 样本 A 在 90 s 缺失一个读数，在 180 s 有一个上限饱和读数；前者造成断线，后者用空心上三角表示且不计为精确定量。

## 文件布局

- `input/`：完整最小输入，含 `case.json`、`visual_spec.json`、`absorbance_kinetics.csv`，全部为 UTF-8 文本。
- `visual_spec.json`：与 `input/visual_spec.json` 相同的 spec 文本副本，便于直接审查。
- `expected/`：真实成功运行的七个文本产物副本，含 SVG、CSV、JSON 和 Markdown；没有 PNG/PDF。

因此，独立 Skill 包不需要访问包外输入即可运行。开发交付树还在 `inputs/synthetic` 保留同一输入，并在 `outputs/synthetic-run/positive` 保留真实 PNG/PDF。

## 本地调用

在本 Skill 根目录执行：

```bash
python3 scripts/render_review.py run \
  --input examples/synthetic/input --case examples/synthetic/input/case.json \
  --spec examples/synthetic/input/visual_spec.json \
  --work /app/work --output /app/output
python3 scripts/render_review.py verify \
  --input examples/synthetic/input --case examples/synthetic/input/case.json \
  --spec examples/synthetic/input/visual_spec.json \
  --work /app/work --output /app/output
```

正式容器中不要把 spec 写入原始 `/input`；由 Agent 在 `/app/work/visual_spec.json` 创建后，用 `--case /input/case.json --spec /app/work/visual_spec.json` 调用。示例省略 `--case/--spec` 时才会回退到输入目录内的同名文件。

## 预期事实

- `run` 与 `verify` 均退出 0；`result.json` 的 `status` 为 `complete`。
- 总计 21 条图形记录（B 在第二面板复用 7 行）：19 个精确定量点、1 个缺失、1 个上限饱和。
- A 的折线在 90 s 和 180 s 处断开，不跨缺失或截尾插值。
- 饱和点只有空心三角形，不进入精确误差棒；注释绑定 CSV 第 8 行。
- 每个输出合同字段都投影到实际固定产物，没有补造字段。
- `verify` 报告源映射已重算、manifest 哈希通过、干净重跑文本一致。

预期产物的 SHA-256 以 `expected/render_manifest.json` 为准。渲染器/Matplotlib 版本变化可能改变图形文本或布局；此时应审查差异，而不是把旧哈希当成跨环境不变承诺。
