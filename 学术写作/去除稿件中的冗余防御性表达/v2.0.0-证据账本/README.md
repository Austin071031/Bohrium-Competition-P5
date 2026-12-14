# v2.0.0-证据账本 — 去除稿件中的冗余防御性表达

方向：**上游材料证据账本**。在动笔改稿之前，把成稿的每一句先归到「有据保留」还是「无据删除」，
每个删除都锚到研究记录 / 编辑要求里的一行。改稿只是按账本执行，不做语气词统计。

与另一方向的错位：本方向的重心在**输入侧事实归属**（这条怀疑到底有没有材料背书？），
账本是主产物，编辑是账本的副产物；另一个方向的重心在**输出侧质量闸门**（改完后再审计）。

## 安装与运行

Harbor 把本包装到 `/skills/weekly-skill`。默认一条命令：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

本地显式路径：

```bash
python3 scripts/run.py --input examples/example-c01 --work /tmp/w --output /tmp/o
```

只用标准库（Python 3.8+）；有 PDF 时用 `pdftotext -layout`。

## 目录

| 文件 | 作用 |
| --- | --- |
| `SKILL.md` | 入口：契约、输入输出、规则、失败处理 |
| `references/defensive-taxonomy.md` | 七类处置的定义、触发词与 ground test 判据 |
| `scripts/run.py` | 读取 → 建账本 → 有界改稿 → 交付核验 → 契约预填 |
| `scripts/selfcheck.py` | 29 条断言的自检（合成夹具） |
| `examples/example-c01/` | 合成示例：输入 + `output.sample/`（账本、正文、result.json） |

## 判据（摘要）

- **保留**：fact / necessary_limit / negative_result / recommendation，逐字保留。
- **删除**：set_up_then_deny（先立强主张再否认）/ unfounded_doubt（把研究没报告的因子说成缺陷）/
  empty_caveat（无材料依据的泛泛退让）。
- ground test：句子的特征词（数字、实词）若都出现在研究记录或编辑要求里 → 有据，保留；
  unfounded_doubt 需实证「该因子在研究记录里缺失」。改稿是原句的子序列，不新增任何句子。
- 修改 / 删除字数不作质量目标；原稿已妥则原样返回，`outcome=success`、`removed_count=0`。

## 自检

```bash
python3 scripts/selfcheck.py   # PASS 29/29, 退出码 0
```

## 局限

- 账本判「措辞归属」，不判事实真伪：它证明一句话在材料内且强度一致，不证明研究正确。
- 三类处置都靠触发词或结构模式起步，再靠 ground test 兜底；完全无材料可依时落 `unclassified` 保留（保守）。
- `examples/` 是合成示例，不是官方案例；`output.sample/` 不是正式成绩。
