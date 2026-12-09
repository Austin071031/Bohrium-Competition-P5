# 研究方法与统计审查 v3.0.0-推断对账

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-复算审查单 | 学术审查/研究方法与统计审查/v1.0.0-复算审查单 | 150497 | 已出分 | 0 | 复算审查单：确定性工作压给模型，64 请求内跑不完，无产出 |
| v2.0.0-统计核对 | 学术审查/研究方法与统计审查/v2.0.0-统计核对 | 151092 | 已出分 | 74.6667 | 统计核对：S1–S10 与 A1–A15 前移，模型只判读 |
| v3.0.0-推断对账 | 学术审查/研究方法与统计审查/v3.0.0-推断对账 | 151524 | 已出分 | 82 | 推断对账：同量跨节冲突、n 对账、C1–C5 推断一致性前移 |

父版：`v2.0.0-统计核对`（attempt 151092，74.6667 分，outcome partial）。平台评语：
「Solid — refine for a more complete and rigorous solution.」

## 本次提交

- Attempt ID：**151524**
- 提交时间：2026-12-09 10:33（北京时间；平台 `createdAt=2026-12-09T02:33:53+00:00`）
- 状态：已出分（`status=scored`，`resultsJson.harbor_status=scored`，
  `scoringState.scoreIsFinal=true`，`state=final`；`outcome=partial`）
- 得分：**82**（父版 74.6667，+7.3333）
- 出分时间：2026-12-09 11:23（北京时间；平台 `updatedAt=2026-12-09T03:23:39+00:00` 换算）
- 模型与 harness：`deepseek-v4.1-flash-1017` / `dsh`
- 轨迹：`traces/151524/raw_messages.jsonl`（本会话导出的 conversation-record JSONL，
  462 条，`playground trace validate` = valid；令牌已脱敏）
- bundle：sha256 `c54bbd4b29a16ed44f9bc1979f3b588e7218378cac10c074f7ca509aa09831fd`，2459115 字节
- 查询命令：`playground status --attempt-id 151524 --json`
- 查询时间：2026-12-09 11:48（北京时间）

## 好任务

稿件进入发表流程前，需要一个能逐条回复的审查单：问题出在哪一段、属于哪一类缺陷、
严重到什么程度、依据是什么、应该怎么改。基础 Agent 的典型失败是把「作者没有报告」
与「作者做错了」混为一谈，把可接受做法判成硬伤，且结论只能凭记忆给、复核人核不住。
本题要求每条结论落回原文定位，严重度与缺陷性质相称，第三方能按记录独立重跑。

## 好作品

一句话：**确定性工作全部前移，模型只判读，交付物无条件写出。** 模型第一次调用前，
`prepare_case.py` 已在磁盘上写全：

- 抽取与结构：四级降级抽取、行号/页码/章节/表结构、逐句 claims 与逐字引文；
- `stat_checks.json`（S1–S10）：t/χ²/F/z 与 df 反算 p（纯标准库正则化不完全 beta 与
  上不完全 gamma）、CI 中心与方向、k/n 与百分比、表内加和、p 书写格式；
- `absence_scan.json`（A1–A15）：整篇归一化空白后匹配，带 `absent`/`reported`/
  `not_applicable` 三态与设计适用性门控；
- **本版新增** `numeric_conflicts.json`：同一量（比例、OR/RR/HR、p、均值）在不同章节
  取值不同才配对，用数字紧邻内容词判定「是不是同一个量」；
- **本版新增** `inference_checks.json`（C1–C5）与 `n_reconciliation`：显著性措辞与 p
  矛盾、区间方向与 p 矛盾、因果动词与非因果设计错配、枚举出的两两检验未校正、
  中位数二分当归组切点；跨摘要/正文/表格的分析人数取值分组。

模型逐批判读，`check_evidence.py --strict` 只管形式与来源（字段、逐字引文、定位、
缺陷类与复算状态组合、缺项举证、建议可执行、规则上限），`finalize_result.py` 无条件
写出 `result.json` 与 `audit_report.md`，零批次也写，重复运行逐字节相同。

## 好效果（A/B 对照，真实数据案例）

平台不提供隐藏案例，所以自造一份**未见过**的真实结构案例：两中心护士横断面调查，
214 人，夜班负荷与血压，埋 18 个金标准缺陷（设计/变量/统计/样本量/报告五面）。

- 基础 Agent：`codex exec`（gpt-6.1-sol），只给通用审查提示词与稿件/任务路径；
- 技能 Agent：同一份稿件走 `prepare_case.py → 判读 → check_evidence.py → finalize_result.py`。

按脚本机械核验的值对比，不看文字观感：

| 核验值 | 基础 Agent | 本技能 |
| --- | --- | --- |
| 真实缺陷召回（18 个金标准） | 9/18 (50%) | **18/18 (100%)** |
| 误报（`error`/`insufficient` 落在金标准之外） | 4 | **0** |
| 引文逐字命中 | 25/25 | 19/19 |
| 定位可解析 | 25/25 | 19/19 |
| 严重度在规则上限内 | 25/25 | 19/19 |
| 缺项举证 `verified + hits: 0` | 0 | **7** |
| `task.md` 要求逐条有状态 | 无 | **7/7** |
| 五个检查面覆盖 | 部分 | **5/5** |
| 闸门退出码 | 跑不了 | **0** |
| 交付状态 | 只有叙述 | **success** |
| 重跑逐字节相同 | 否 | **是** |

基础 Agent 漏掉的 9 条正是需要机械对账才能稳定给的：同量跨节不同值（摘要 28% vs 讨论
31%、摘要 p=0.003 vs 结果 p=0.048）、样本量无估算、多重比较未校正、四项规范缺项
（伦理/数据可得性/资助/软件版本）、模型协变量未交代。技能对每一条都给出可核对数值、
定位与 `absence` 举证。验证通过才提交。

复现命令：

```bash
python3 v3.0.0-推断对账/scripts/prepare_case.py --input _ab/case1/input --work _ab/case1/work
python3 _ab/ab_adjudicate.py _ab/case1/work
python3 v3.0.0-推断对账/scripts/check_evidence.py --work _ab/case1/work --input _ab/case1/input --output _ab/case1/out --strict
python3 v3.0.0-推断对账/scripts/finalize_result.py --input _ab/case1/input --work _ab/case1/work --output _ab/case1/out
python3 _ab/ab_score.py
```

`_ab/` 只用于本地回归，不进提交包。

## 覆盖的评分点

| 维度 | 分值 | 本版落点 |
| --- | --- | --- |
| 实际效果 | 40 | `findings[]` 十五字段；`requirements[]` 逐条有状态；五个检查面与六类各一态；每条带定位、逐字原文、依据、修改建议、复核路径 |
| 使用增益 | 25 | 复算、缺项、跨节对账、推断一致性、n 对账全部前移；A/B 对照量化质量与效率增益（召回 100% vs 50%，误报 0 vs 4） |
| 创新增益 | 15 | 纯标准库统计分布复算；设计适用性门控缺项举证；数字紧邻内容词的「同一个量」配对；C1–C5 推断一致性 |
| 可靠体验 | 10 | frontmatter 写清触发与第一条命令；无第三方依赖；四条退化路径都写出可解析 `result.json` |
| 生态贡献 | 10 | 规则表带「能判/判不了」边界；S1–S10、A1–A15、C1–C5 写成规格；`examples/minimal` + `CASE_TEMPLATE.md` 可被他人复跑 |

## 包形状（本地实测）

- 20 个文件，合计 199419 字节，最大文件 `scripts/prepare_case.py` 65012 字节。
- 扩展名只有 `md`、`json`、`py`；全部 UTF-8；无 `.jsonl`、无 `*.pyc`、无
  `__pycache__`、无符号链接、无二进制。
- `SKILL.md` 在包根，`name: methods-stats-audit`。
- `GITHUB_URL.txt` 不放：期次仓库私有，这一份不领公开链接 5 分，材料里也不声称领了。

## 提交命令

```bash
playground submit --challenge-id challenge-9e7302fd \
  --outputs 学术审查/研究方法与统计审查/v3.0.0-推断对账 \
  --raw-messages 学术审查/研究方法与统计审查/_submit3/trace.jsonl \
  --model deepseek-v4.1-flash-1017 --harness dsh
```

轨迹由 `_submit3/export_trace.py` 从本会话 agent-host 会话库按记录顺序导出，
令牌字段替换为 `[REDACTED]` 后再交给 CLI（CLI 自身也会对轨迹正文做 8000 字符截断）。

## 平台原文（attempt 151524）

<!-- platform-verbatim attempt=151524 -->
status: scored
execStatus: completed
outcome: partial
score: 82.0
resultsJson.harbor_status: scored
resultsJson.harbor_reward: 0.82
scoringState: scoreIsFinal=true, state=final, scoreMax=100.0
scoringDetails.summary: Received and graded in full. Solid — refine for a more complete and rigorous solution.
<!-- /platform-verbatim -->
