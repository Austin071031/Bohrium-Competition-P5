# 文献筛选与智能排序（v1.3.0-判读合规）

第五期题目「文献筛选与智能排序」的第四版 Skill。在 v1.2.0-判读入环（判读入环 +
fail-closed 引文闸门）之上只做两件事：**包体合规**（54 → 35 文件，过平台 50 文件
硬上限）与**判读执行率加固**（把「评测 Agent 跳过判读直接跑一条命令收工」这一
失败模式堵死）。判读协议、引文闸门、五层分层、打分、去重、冲突裁定、稳定性、
复核、recheck、回退路径与 v1.2.0 逐字节一致。

分工一句话不变：**模型只给证据级判断（这个人群是成人还是儿童、这个设计是 RCT
还是综述、这句话在原文哪里），层与分数全部由脚本从判据状态算出。**

## 调用（三步）

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" && pwd)"

python3 "$SKILL/scripts/run.py" prepare     # 1) 出回退产物 + 判读输入包，并打印 NEXT-ACTION 指令
# 2) 按 /app/work/judge/BATCHES.md 逐批判读，写 /app/work/judge/judgments.jsonl
#    （一批可拆多次回复，追加写同一文件，doc_id 去重后写覆盖先写）
python3 "$SKILL/scripts/run.py" finalize    # 3) 引文闸门 + 确定性组装，并打印覆盖播报
```

**第 2 步没做完就直接跑第 3 步**：`finalize` 对没判读的记录逐条回退到 v1.1.0
关键词网格，产物仍然完整。`python3 "$SKILL/scripts/run.py"`（无子命令）=
prepare + finalize 连跑，即全回退路径，结束时打印 `NOTE: no agent judgments found;
all records used the keyword fallback.` 保底警告。该路径只作保底，不是推荐工作流。

输入：`/input/case.json`、`/input/task.md` 及它们引用的材料。工作目录：
`/app/work`（判读包在 `/app/work/judge/`）。主产物：`/app/output/result.json`。

本地自检（8 个失效模式夹具 + 2 个判读路径夹具）：

```bash
python3 scripts/selftest.py          # 期望输出 PASS 10/10，退出码 0
python3 scripts/recheck.py --result /tmp/o/result.json --input <输入目录>
```

## 本版两件事

### 1. 包体合规（54 → 35）

| 合并 | 前 | 后 |
| --- | --- | --- |
| `examples/traps/` F1–F8（17 文件） | 每夹具 case.json + task.md（F8 多 materials/garbled.csv） | `examples/traps/fixtures.json`（1 文件，selftest 物化到临时目录再跑，断言逐条不变） |
| `examples/judge/` F9/F10（2 文件） | 两份预写判读 jsonl | `examples/judge/fixtures.jsonl`（2 行，按 `fixture_id` 拆分物化） |
| `docs/`（6 份） | 含 CONTRAST.md、RECHECK.md | 4 份：CONTRAST 并入 BOUNDARY、RECHECK 并入 METHOD |

`scripts/` 14 个内核脚本（normalize/parse_input/criteria/profile/match/tier/rank/
dedup/conflict/stability/recheck/contrast/finalize/judge_io）与 v1.2.0 **逐字节一致**
（SHA-256 留证）；schema/、templates/、examples/minimal/ 逐字节一致。文件总数 35，
平台红线 50、提交红线 48。

### 2. 判读执行率加固

- `run.py prepare` 的 stdout 打印固定格式 `NEXT ACTION` 块（读 BATCHES.md → 逐批写
  judgments.jsonl → finalize），Harness Agent 会读到工具输出；
- `run.py finalize` 的 stdout 打印 `judgments: model=X/Y, fallback=Z,
  quotes_checked=.., quotes_rejected=..`（同时写入 `证据记录.judgment_coverage` 与
  `summary`）；
- 无参数整跑（全回退）结束打印 `NOTE: no agent judgments found; ...` 警告（只进
  stdout，不进 result.json）；
- BATCHES.md 明确允许一批拆多次回复、每批头部给 tokens 量级提示与三条纪律
  （引文逐字、缺证据必 unknown、mismatch 需正面反证），由 `run.py` 在
  `judge_io.prepare` 之后叠加（`judge_io.py` 保持逐字节不变）。

## 方法一句话

判据先行（从标注标准/inclusion/exclusion/scope 抽取编号判据）→ 每条记录抽六槽
画像 → **三值匹配（判读入环：评测 Agent 读摘要给状态 + 逐字引文；无判读则回退
关键词网格）** → 引文闸门 fail-closed → 硬闸门五层分层 → 分层优先排序（k、平局、
core set）→ 版本族去重 → 冲突裁定 → 四变体稳定性审计 → 复核队列。详见
`docs/METHOD.md`、`docs/CODEBOOK.md`、`docs/BOUNDARY.md`、`docs/FAILURE_NOTES.md`。

## 与 v1.2.0 / v1.1.0 的差别

| 方面 | v1.1.0-判据分层 | v1.2.0-判读入环 | v1.3.0-判读合规 |
| --- | --- | --- | --- |
| 相关性判断来源 | 关键词网格 | 评测 Agent 逐条语义判读 + 逐字引文 | 同 v1.2.0，另把判读执行率加固 |
| 包内文件数 | 51 | 54（超限被预检拦） | 35（≤44，红线 48） |
| 判读执行 | — | SKILL 三步，依赖 Agent 自觉 | prepare/finalize 的 stdout 指令 + 播报 + 无参警告 |
| 无模型时 | 产物本身 | 逐条回退到 v1.1.0 网格 | 同 v1.2.0（逐字节一致） |
| 分层/打分/去重/稳定性 | 脚本确定性计算 | **同一套脚本确定性计算** | **同一套，一行未改** |

## 限制

有限本地快照，不声称全局召回；不做全文阅读与双人独立筛选；不发起在线检索。
判读只发生在评测 Agent 侧，脚本自身零模型调用、零网络。`examples/` 全部为
EXAMPLE 夹具（`examples/traps/fixtures.json` 与 `examples/judge/fixtures.jsonl`），
不是正式案例答案。标注为"合成重复/冲突意见"的输入按输入夹具处理，不当作标准
答案；gold/expected/whiteboard 字段一律忽略并在状态说明记录。
