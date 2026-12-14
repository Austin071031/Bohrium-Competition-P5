# v2.0.0-防御审计 — 去除稿件中的冗余防御性表达

方向：**下游质量闸门**。改稿已经发生，本方向在**改完之后**对成稿做一次审计，把每条违规
就地修掉，并逐条记录不变式编号与材料依据，给出可复核的审计表。

与另一方向的错位：本方向的重心在**输出侧过程控制**（改完的东西干不干净、每条改动站不站得住），
审计表是主产物；另一个方向的重心在**输入侧事实归属**（这条怀疑有没有材料背书），
账本先行。

## 安装与运行

Harbor 把本包装到 `/skills/weekly-skill`。默认一条命令：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

对任意既有初稿单独审计（退出码 0 干净 / 1 有违规 / 2 缺输入）：

```bash
python3 /skills/weekly-skill/scripts/run.py --audit /app/output/discussion.md --input /input --output /app/output
```

只用标准库（Python 3.8+）；有 PDF 时用 `pdftotext -layout`。

## 目录

| 文件 | 作用 |
| --- | --- |
| `SKILL.md` | 入口：契约、输入输出、规则、失败处理 |
| `references/audit-invariants.md` | D1–D4 四条不变式的症状、记录判据与修复动作 |
| `scripts/run.py` | 读取 → 审计 → 就地修复 → 交付核验 → 契约预填；含 `--audit` |
| `scripts/selfcheck.py` | 21 条断言的自检（合成夹具） |
| `examples/example-c02/` | 合成示例：输入 + `output.sample/`（审计表、正文、result.json） |

## 不变式（摘要）

- **D1 无据疑虑**：把材料从未报告的因子说成可能推翻已有发现 → 删除该句。
- **D2 先立后否**：同句内普遍化主张 + 否认 → 整句删除。
- **D3 空泛退让**：无材料依据的泛泛谨慎 → 删除该句。
- **D4 边界丢失**：原稿本有的限制/阴性结果在修复后不见了 → 只报告，标 `partial`（需重生成）。
- 保留：数字、比较对象、阴性结果、作者报告的限制与建议，逐字保留。
- 改稿是原稿的子序列，不新增句子；原稿已干净则 `passed=true`、无 finding。

## 自检

```bash
python3 scripts/selfcheck.py   # PASS 21/21, 退出码 0
```

## 局限

- 审计判「措辞归属」不判事实真伪；它证明改动仍在材料内，不证明研究正确。
- D1–D3 按整句修复（这些稿里疑虑/主张/退让各成一句），不做子句缝合以免产生残句；
  真的丢了边界由 D4 兜住。
- `examples/` 是合成示例，不是官方案例；`output.sample/` 不是正式成绩。
