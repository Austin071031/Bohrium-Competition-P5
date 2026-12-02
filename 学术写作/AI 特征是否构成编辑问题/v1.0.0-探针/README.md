# ai-feature-editorial-judgment

语境判别探针骨架：读取带候选锚点的科研 Word 原稿，对脚本圈出的候选项逐项给出“应修改”或“应保留”，并在 `/app/output/result.json` 落盘。不改写原文，不扩大候选范围。

一条命令：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

本地夹具：

```bash
python3 scripts/run.py --input /path/to/input --work /path/to/work --output /path/to/output
```

依赖仅为 Python 3.8+ 标准库。

## 管线

1. 分类：读取候选清单或黄色高亮，用普通语言记录比较句、编号结构、强调语、连接语、定义、方法顺序、证据或结论边界等表面特征。形式触发不自动视为清单正式命中，也不自动视为应修改。
2. 有界机械修复：R01 只在证据引文里压缩空白。不改写原稿。
3. 交付核验：每个候选都有编号、表达特征、二元判断、语境功能、`candidates.txt:行号` 依据和处理方向。
4. 契约预填：写入 `case_id`、`result`、`evidence`、`status`、`uncertainties`，并套用 `case.json` 中的 `output_contract`。不能确定的字段标 draft，不留 FILL。
5. 一条运行命令，见上。

## 判断约束

不改写原文，不输出改写稿。输入已给候选清单时，不把清单外的句子列为处理对象。承担定义、方法顺序、证据限定或结论边界的表达应予保护。本骨架不做语义裁断，一律记录“应保留”（draft），因此结果多为 `partial` / 部分完成。

本题 content 未给出 Harbor 挂载路径。本探针按第五期开荒对写作题的约定，使用 `/input/case.json`、`/input/task.md` 与 `/app/output/result.json`。
