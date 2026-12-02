# ai-feature-rewrite

保真改写探针骨架：读取带编号的科研 Word 原稿，只处理 E01 起的圈定段落，写出可替换文本和保真核对表，并在 `/app/output/result.json` 落盘。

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

1. 分类：按 `E01` 等编号识别目标段，未编号段落不改；标记空白紊乱、连续完全重复句、或已足够清楚。
2. 有界机械修复：R01 压缩空白；R02 删除与前一句完全相同的句子；R03 原样保留已清楚的段落。不做套话语表或修辞改写。
3. 交付核验：每个找到的编号都有替换稿和保真核对表，证据定位为 `passages.txt:行号`。
4. 契约预填：写入 `case_id`、`result`、`evidence`、`status`、`uncertainties`，并套用 `case.json` 中的 `output_contract`。不能确定的字段标 draft，不留 FILL。
5. 一条运行命令，见上。

## 保真约束

只改编号段落。不编造事实，不把计划、构造示例或解释写成已完成研究，不改比较方向，不把描述写成因果，不把引文挪到另一主张，不把有限发现扩大为普遍结论。数字、条件、引文落点和论断力度应保留。

本题 content 未给出 Harbor 挂载路径。本探针按第五期开荒对写作题的约定，使用 `/input/case.json`、`/input/task.md` 与 `/app/output/result.json`。

本骨架不声称已完成去 AI 味的充分改写，因此结果多为 `partial` / 部分完成。
