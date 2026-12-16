# turn-boundary-router

多轮科研写作对话的**任务边界路由**：动笔前先判定这一轮做什么、对象是谁、用哪个版本、
授权范围多大、是否允许清理防御性表达；同一轮多用途逐项判定，含糊则澄清。

- **方向**：上游边界路由（父版本 `v2.0.0-边界路由`，attempt 162919，75.3333）。
- **入口**：`SKILL.md`；规则唯一依据 `references/routing-rules.md`；
  分类与版本解析 `scripts/route.py`；管线与契约输出 `scripts/run.py`；
  `dehedge_clean` 的子句级清理引擎 `scripts/hedge.py` + `scripts/hedge_patterns.py`。
- **本版相对 v2.0.0 的升级**：见 `CHANGELOG.md`。

## 安装与运行

Harbor 挂载到 `/skills/weekly-skill`，默认一条命令（无参数）：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

显式路径 / 只看前 N 轮 / 单轮交互式路由：

```bash
python3 /skills/weekly-skill/scripts/run.py --input /input --work /app/work --output /app/output
python3 /skills/weekly-skill/scripts/run.py --input /input --through-turn T02
python3 /skills/weekly-skill/scripts/route.py --request "请把原稿P02忠实译成英文" --attachment source.txt
```

本地合成示例：

```bash
python3 scripts/run.py --input examples/synthetic --work /tmp/w --output /tmp/o
python3 scripts/selfcheck.py
```

只用标准库（Python 3.8+），不联网。

## 输入与输出

- 输入：`/input/case.json` 或 `/input/input.json`（`case_id`、`turns`/`requests`、可选 `output_contract`），
  `/input/materials/` 下的附件，必要时 `/input/task.md`。
- 输出：`/app/output/result.json`（`case_id`、`result.turns[].deliverables[]`、`evidence`、`status`、
  `uncertainties`、`output_contract`），`/app/output/response.md`（确定性交付文本），
  `/app/work/routing.json`（路由中间记录）。

## 目录

| 文件 | 作用 |
| --- | --- |
| `SKILL.md` | 入口：运行契约、流程、规则、失败处理 |
| `SUBMISSION.md` | 题目要求的说明（好任务 / 好作品 / 好效果） |
| `references/routing-rules.md` | 判定顺序表、拆分规则、版本优先级、范围与澄清边界 |
| `scripts/route.py` | 动作分类（含否定词与判断题保护）、多交付物拆分、对象/版本/范围、单轮 CLI |
| `scripts/run.py` | 读题 → 路由 → 交付 → 契约预填与 `response.md` |
| `scripts/hedge.py` | 子句级有界清理引擎（删除 / 混合句删子句 / 填充语引导删除 / 保护与核验） |
| `scripts/hedge_patterns.py` | 中英文防御措辞词表 |
| `scripts/selfcheck.py` | 断言式自检（含端到端、反向断言、无预读与缺输入） |
| `examples/synthetic/` | 合成示例（标注为合成，非官方案例）及其 `output.sample/` |

## 局限

- 不做机器翻译、不代写判断/解释正文：脚本记录授权源文、定位与约束，由 Agent 写出最终回复；
  这类轮次 `outcome=partial`。
- 词表之外的表达会保守保留/转澄清。
- 依赖 Agent 遵守 `result.json` 中的 `instructions`（特别是单段范围 `authorized_span`）。
- `examples/` 是合成示例，不是官方固定案例；`output.sample/` 不是正式成绩。
