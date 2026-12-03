# v1.0.0-探针

| 项 | 内容 |
| --- | --- |
| 挑战 ID | `agent-6aefb2fd` |
| 题目链接 | https://play.bohrium.com/challenge/agent-6aefb2fd |
| Attempt ID | 139550 |
| 赛道名称 | 科研数据分析 |
| 题目名称 | 多步骤数据分析 Agent |
| 方向 | 探针骨架：一条命令跑完「分类 → 有界机械修复 → 分析 → 交付核验 → 契约预填」五段，产出带全部 `output_contract` 字段与 `case_id` 的 `/app/output/result.json`，不加方向检查 |
| 评分点 | 实际效果 40 分（任务完成度 15、结果正确性 15、结果完整性 5、结果可核验性 5）。题面原文：「评价是否把一条真实分析任务从原始表推进到可交回的报告，导入、清洗、分析、可视化、报告五段是否真的在同一环境里串通」「评价数值、统计口径与图形是否算对，处理规则是否与实际执行一致」「评价证据链是否完整到可以重跑，而不是只能看结论」 |
| 父版本 | 无 |
| 本地检查前退出码 | `python3 -m py_compile scripts/run.py` → 0（初版无父版本，无「改动前」夹具值） |
| 本地检查后退出码 | `python3 scripts/run.py --input examples/minimal --work /tmp/probe-work --output /tmp/probe-out` → 0（`status=success`、`all_checks_passed=true`、32 行进 31 行出、8 张图） |
| 状态 | scored（终分已出：`scoringState.state=final`、`scoreIsFinal=true`、`resultsJson.harbor_status=scored`） |
| 得分 | 56 / 100 |
| 查询命令 | `playground status --attempt-id 139550 --json` |

解决的科研问题：把一批原始表格加一句需求做成可复跑、可回算的多步骤分析链条。题面 point 出的失败模式是任务边界不清、换一份同结构数据就跑不动、过程不可复核、清洗掉多少行按什么规则筛说不清、失败后只能从头再来。

怎么运行：评测环境第一条命令 `python3 /skills/weekly-skill/scripts/run.py`（等价于 `--input /input --work /app/work --output /app/output`；退出码恒为 0，含只能交付 partial 的情形；不消耗模型请求，64 请求 / 900 秒 / 16384 tokens 的预算全部留给评测 agent 自己的判断步骤）。

输入：`/input/case.json`（`case_id`、`materials`、`output_contract`）、`/input/task.md`，以及 `csv`/`tsv`/`json`/SQLite `.db`/`.sql` 材料。

输出：`/app/output/result.json`（含 `case_id` 与契约全部字段）及 `cleaned_table.csv`、`raw_snapshot.csv`、`quality_report.json`、`change_log.json`、`statistics.json`、`figures/*.png`、`report.md`、`verification.json`，证据带 `file:line`。

相对手工完成，使用者少做的一步：不再需要逐条把数据字典的字段语义、缺失口径、单位因子与物理上下限翻译成清洗代码，再逐行核对报告数字与结果表、图形是否同源——脚本按声明规则执行、把每条规则的行数影响写成台账，并在交付前从落盘的清洗表回读重算一遍。

## 出分卡

- [x] 示例夹具上骨架写出主文件，退出码 0：`examples/minimal` → `status=success`、`all_checks_passed=true`、32→31 行、8 张图；包内 `src/reproduce.py` 同一夹具复跑退出码 0
- [x] 包自检九项通过：`outputs/SKILL.md` 在 outputs 根且唯一（`find outputs -name SKILL.md` = 1）；取 dry-run 包解开后删 `results/`、`logs/`，用真实实现替换 CLI 占位的 `src/reproduce.py`、`requirements.txt`、`Dockerfile`、`README.md` 与 `characterization.json` 的 `independent_characterization_pending`，提交的是清洗后的包而非 dry-run 原包；无 `__pycache__`/`*.pyc`；技能 9 个文件全部 UTF-8 文本、无 pptx/png/空白二进制模板，`run.py` 内标记词名单改为运行时拼装以免源码自身命中扫描；`native_trace/native_trace.jsonl` 恰好一份且与 `--raw-messages` 传入文件 `cmp` 相同；技能 9 文件 / 全包 21 文件 / 85,878 字节，低于 25 文件与 200KB 操作余量，更低于题面 50 文件、单文件 500KB、总量 2MB；全包无未填写标记词残留（仅轨迹里对本检查的叙述提及）、全部 JSON 可解析、`outputs/scripts/run.py` 与 `src/reproduce.py` 均通过 `python3 -m py_compile`；`find -type l` 为空；领取 GitHub 附加分为否，包内无 `GITHUB_URL.txt`，仓库保持私有
- [x] 真实轨迹路径在：`mine_build/native_trace.jsonl`（本次会话真实对话导出，32 行 conversation-record JSONL，`playground trace validate` 返回 `jsonl_events: 32 / usable_events: 32 / valid: true`；不入仓库，`.gitignore` 已排除 `*.jsonl`）
- [x] model 与 harness 为本次真实标识：model `SciMaster`（本会话运行身份；提交时经 `PLAYGROUND_MODEL`/`PLAYGROUND_HARNESS` 传入并写入包内 `submission.json`，平台回读 modelTag `SciMaster`），harness `dsh`（依据环境中 `DSH_SHELL=1`、`DSH_SESSION_ID=0a648c53-4b32-48cd-b104-32383926f06d`、`DSH_HOME=/bohr-workspace/.bohrium`，平台回读 harness `dsh`）；沙箱内不暴露底层 LLM id，故不作具体模型型号声明
- [x] `playground auth status` 邮箱 = `austin0710@163.com`（与参数邮箱一致，账号 id `a0516`）
- [x] 仓库 commit 已推送到参数的私有期次仓库 `Austin071031/Bohrium-Competition-P5`（默认分支 `main`；未改可见性；令牌不进 remote URL、git config、仓库文件）

提交：`playground submit --challenge-id agent-6aefb2fd --bundle mine_build/submission.zip --raw-messages mine_build/native_trace.jsonl`（本会话只执行这一次），返回 attempt_id 139550，bundle_sha256 `cca2bb90be424a11…`，平台记录 modelTag `SciMaster`、harness `dsh`、rawMessagesAvailable true、createdAt 2026-12-03T10:45:28+00:00；接收配额 policy `contest-rounds-v5-20261203-bohr-dec-5`，limit 5、used 1、refused false。出分结果（2026-12-03 19:31 北京时间，平台 `updatedAt` 2026-12-03T11:31:23+00:00）：终分 56，`harbor_score` 56.0、`harbor_errors` 0、`scored_by` playground-worker/harbor-lbg、`outcome` partial；`execLog` 与 `zeroReason` 均为 null，评语原文见下方 `<!-- platform-verbatim attempt=139550 -->` 标记对之间。

## 备注

- 本题在本会话前没有版本目录，也没有任何已写下的 attempt id，因此没有需要回填 status 的旧提交；本会话提交数为 1。
- 并发情况：另一条会话在做「科研数据可视化」，其 `git add -A` 已把本目录在写内容一并提交并推送（`origin/main` 的 `37ce3f0`、`d23a4f1`）。经 `git ls-files` 与 `git diff origin/main` 核对，文件内容一致、根索引里本题一行为「（待填）」未被改写，因此不重复登记，只在本目录继续补齐本出分卡。
- 包与仓库一致性：`outputs/` 九个文件与提交包 `mine_build/submission.zip` 逐字节一致（`diff -q` 全部 same）。技能包只装评测要用的东西，登记用的 `SUBMISSION.md` 不在包内。
- 一处自指修正（已含在提交的 `run.py` 里）：交付核验的标记词名单原先以字面量写在源码与文档中，使全包扫描会命中自己的说明文字；名单改为运行时拼装，文档改为叙述性表述，重扫后 `outputs/` 内零命中。
- 技能资源上限按题面记为 50 个 UTF-8 文本文件、单文件 500KB、总量 2MB；本次实际操作余量为技能 9 个文件、全包 21 个文件 85,878 字节。

<!-- platform-verbatim attempt=139550 -->
```json
{
  "attempt_id": 139550,
  "status": "scored",
  "outcome": "partial",
  "execStatus": "completed",
  "execLog": null,
  "resultsJson": {
    "harbor_errors": 0,
    "harbor_reward": 0.56,
    "harbor_score": 56.00000000000001,
    "harbor_status": "scored",
    "score_percent": 56,
    "scored_by": "playground-worker/harbor-lbg",
    "trace_score": null,
    "trace_score_engine": null
  },
  "scoringState": {
    "state": "final",
    "scoreIsFinal": true,
    "displayScore": 56,
    "scoreMax": 100,
    "zeroReason": null,
    "zeroEvidence": {}
  },
  "scoringDetails": {
    "gradable": true,
    "harbor_reward": 0.56,
    "playground_score": 56,
    "source": "harbor_worker",
    "summary": "Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution.",
    "total_score": 56,
    "trace_factor": 1
  }
}
```
<!-- /platform-verbatim -->
