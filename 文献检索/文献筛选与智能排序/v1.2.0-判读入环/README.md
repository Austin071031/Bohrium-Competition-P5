# 文献筛选与智能排序（v1.2.0-判读入环）

第五期题目「文献筛选与智能排序」的第三版 Skill。在 v1.1.0-判据分层（三值判据
网格 + 结构化文献画像 + 硬闸门分层 + 稳定性审计）之上，把**读摘要做语义判断**
这件事交回给评测 Agent，脚本只做**引文闸门、确定性分层与打分、版本族、冲突
裁定、稳定性、复核队列、契约组装**。

分工一句话：**模型只给证据级判断（这个人群是成人还是儿童、这个设计是 RCT
还是综述、这句话在原文哪里），层与分数全部由脚本从判据状态算出。**

## 调用（三步）

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" && pwd)"

python3 "$SKILL/scripts/run.py" prepare     # 1) 出回退产物 + 判读输入包
# 2) 按 /app/work/judge/BATCHES.md 逐批判读，写 /app/work/judge/judgments.jsonl
python3 "$SKILL/scripts/run.py" finalize    # 3) 引文闸门 + 确定性组装
```

**第 2 步没做完就直接跑第 3 步**：`finalize` 对没判读的记录逐条回退到 v1.1.0
关键词网格，产物仍然完整。`python3 "$SKILL/scripts/run.py"`（无子命令）
= prepare + finalize 连跑，即全回退路径。

输入：`/input/case.json`、`/input/task.md` 及它们引用的材料。工作目录：
`/app/work`（判读包在 `/app/work/judge/`）。主产物：`/app/output/result.json`。

本地自检（8 个失效模式夹具 + 2 个判读路径夹具）：

```bash
python3 scripts/selftest.py          # 期望输出 PASS 10/10，退出码 0
python3 scripts/recheck.py --result /tmp/o/result.json --input <输入目录>
```

## 方法一句话

判据先行（从标注标准/inclusion/exclusion/scope 抽取编号判据）→ 每条记录抽六槽
画像 → **三值匹配（判读入环：评测 Agent 读摘要给状态 + 逐字引文；无判读则回退
关键词网格）** → 引文闸门 fail-closed → 硬闸门五层分层 → 分层优先排序（k、平局、
core set）→ 版本族去重 → 冲突裁定 → 四变体稳定性审计 → 复核队列。详见
`docs/METHOD.md`、`docs/CODEBOOK.md`。

## 与 v1.1.0 的差别

| 方面 | v1.1.0-判据分层 | v1.2.0-判读入环 |
| --- | --- | --- |
| 相关性判断来源 | 关键词网格（正则/词表） | 评测 Agent 逐条语义判读，逐字引文 |
| 模型预算 | 64 次请求全闲置 | 每批 ≤8 条一次回复，仅做判读 |
| 幻觉防护 | 引文由脚本截取，天然原文 | 引文闸门 fail-closed：改写/不存在的引文一律降 unknown |
| 无模型时 | 产物本身 | 逐条回退到 v1.1.0 网格，产物等价（9 个夹具逐字段比对通过） |
| 可观测性 | 引文校验计数 | 增加 `judgment_source`、`evidence_flags`、`judgment_coverage`、`contrast.b2_model` |
| 分层/打分/去重/稳定性 | 脚本确定性计算 | **同一套脚本确定性计算，一行未改** |

## 限制

有限本地快照，不声称全局召回；不做全文阅读与双人独立筛选；不发起在线检索。
判读只发生在评测 Agent 侧，脚本自身零模型调用、零网络。`examples/` 全部为
EXAMPLE 夹具（含 `examples/judge/` 的两份预写判读），不是正式案例答案。标注为
"合成重复/冲突意见"的输入按输入夹具处理，不当作标准答案；gold/expected/
whiteboard 字段一律忽略并在状态说明记录。
