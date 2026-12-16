# 44dab433__evidence-anchored-revision

方向：**证据锚点改稿（子句级）**，v2.2.0 在 v2.1.0（attempt 165878，72.6）上继续增强：

- 混合句（事实/阴性结果 + 无据疑虑）只删防御性子句，保留带统计量的事实子句；
- 括号与数字原子化（`(Δ = +0.6, 95% CI -2.1 to +2.6)` 不会被切开）；
- 删除后残留的从属连词（`although / 虽然 / 由于`）会被剥掉，不留残句；
- 防御措辞与数字或材料内限制同处一个不可分子句时，整句原样保留、状态记 `partial` 并写入
  `uncertainties`，不冒险删数据；
- 句尾/句首谨慎谓语（`... should be interpreted with caution`、`... 应谨慎解读`）可从不可分子句中剥离，事实核心保留；无动词结果短语 + 统计量补中性系动词（`The observed improvement was 18 m (95% CI 4 to 32)`）；
- 仅剩接地设计状语（`Given the single-center design`、`Despite promising results across 240 slides`、`在单中心设计下`）提升为中性独立句，且要求内容词在记录中 overlap ≥ 0.6，否则原样保留并报 `partial`；
- 纯填充子句（`It is important to note`）随防御子句一起删除；删句后悬空的句首连接词（`However,`、`然而，`）剥离并在 `changes` 记 `edit_transition`；
- 具体设计限制（`single-center`/`retrospective`/`non-randomized`）优先于泛化退让；空泛 `存在一定局限性` 不再挡住删除；
- 中英文双语触发词与结构模式，`changes` 给出 `before → after` 与理由，`evidence` 指向具体材料编号。

## 安装与运行

Harbor 把本包装到 `/skills/weekly-skill`。默认一条命令：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

本地显式路径：

```bash
python3 scripts/run.py --input examples/synthetic --work /tmp/w --output /tmp/o
```

只用标准库（Python 3.8+）；有 PDF 时用 `pdftotext -layout`。

## 目录

| 文件 | 作用 |
| --- | --- |
| `SKILL.md` | 入口：契约、输入输出、规则、失败处理 |
| `references/defensive-taxonomy.md` | 句子→子句切分、九类处置、双语触发词、ground test 与保护规则 |
| `scripts/run.py` | 读取 → 子句路由 → 有界改稿 → 核验 → 契约输出（`/app/output/discussion.md` 与 `result.json`） |
| `scripts/revision.py` | 句子/子句切分、处置、重建、核验、证据与改动记录 |
| `scripts/patterns.py` | 中英文触发词表 |
| `scripts/selfcheck.py` | 65 条断言的自检（合成夹具，含中文、干净稿、边界保留、缺稿、v2.2 新增行为） |
| `examples/synthetic/` | 合成示例：输入 + `output.sample/`（正文、result.json、ledger.json） |

## 自检

```bash
python3 scripts/selfcheck.py   # PASS 65 checks，退出码 0
```

## 局限

- 判的是措辞归属，不判事实真伪。
- 触发词之外的同义改写会落入 `unclassified` 保守保留。
- 防御措辞与受保护边界在同一不可分子句内时不拆，原样保留并报 `partial`。
- `examples/` 是合成示例，不是官方固定案例；`output.sample/` 不是正式成绩。
