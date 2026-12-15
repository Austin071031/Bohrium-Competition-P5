# SUBMISSION — latex-compile-loop v2.0.0-编译闭环

答「学术写作 / LaTeX 写作与编译」（`product-arena-07-865de7e4`）。父版本 `v1.0.0-探针`，51 / 100。

## 好任务

题面点名四个问题：编译得通、改得对、交得可用、复现得了。基础 Agent 直接读 `.tex` 时常见的失败不是不会改，而是三类可机器判定的缺陷：
- **只看第一条报错**：TeX 日志停在第一个致命错误，真正的根因（多行 `\caption` 里少一个 `}`、4 列表格里 3 个单元格的行、缺 `\end{document}`）常被下一条级联信息盖住。
- **只看主文件**：`\input` 进来的章节、`.bib`、`.cls` 里的 `\RequirePackage` 决定哪些命令可用；只读主文件会把真缺失与假缺失混在一起。
- **没有可复核凭证**：改造没有逐文件哈希、没有引擎与模板版本、没有交叉引用解析比率，他人无法复现同一产物。

本题把这三类检查固化进一条命令。

## 好作品

一条命令：

```bash
python3 /skills/weekly-skill/scripts/run.py --input /input --work /app/work --output /app/output
```

产物写 `/app/output/`：

| 产物 | 作用 |
| --- | --- |
| `result.json` | `case_id` + 全部 `output_contract` 字段 + 状态 + 来源 + 不确定性 + `error_taxonomy` + `cross_references` + `compile` + `reproducibility_manifest` |
| `diagnostics.json` | 每条发现一个错误码、严重度、`file:line`、根因、有界修复 |
| `cross_references.json` | 标签、未解析引用与引用键、孤儿文献条目、解析比率 |
| `reproducibility.json` | 逐输入 sha256、模板类版本串、引擎路径、Python 版本、确定性标记 |
| `artifacts/` | 可编辑工程树，相对布局保留 |

关键流程：全树解析 → 跨文件审计（认 `\graphicspath`、认模板类 `\RequirePackage`）→ 仅语义安全的机械修复 → 有引擎则编译核验并把日志映射到同一套错误码 → 契约预填与交付核验。

## 好效果

同一真实工程（`main.tex` + 4 个 `\input` 章节 + `refs.bib` + `jrm.cls` + `jrm.bst` + 图）下做同条件 A/B：一个基础 Agent 臂不带 Skill，一个臂加载本 Skill。

Skill 臂实测：`status` 为诚实的 `partial`（该主机无 TeX 引擎），报出 11 个错误、5 个警告，全部带 `file:line` 与根因；`selftest.py` 全部断言通过；同输入两次运行 `result.json` 逐字节相同。

两臂对照（`ab/ab-report.txt`）：

| 维度 | Skill 臂 | 基础臂 |
| --- | --- | --- |
| 预埋 7 个缺陷发现率 | 7/7 | 7/7 |
| 交付结构（评分点字段 10 项） | 10/10 | 5/10 |
| 稳定错误分类学 | 有 | 无 |
| 交叉引用解析比率 | 有 | 无 |
| 逐输入 sha256 可复现清单 | 有 | 无 |
| 编译证据块 | 有 | 无 |

该基线 Agent 本身足以手工发现全部缺陷，因此两臂在“发现”上并列；Skill 的增益在于**可复核与可复现的交付结构**（评分表里“结果可核验性”“增益可验证性”“复现得了”三项），这是基础臂没有产出的。

## 交付物清单

```
SKILL.md                    技能入口，含 frontmatter
scripts/run.py              一条命令的六段管线
scripts/latexlib.py         静态分析器与错误分类学
scripts/selftest.py         自带夹具的断言自检
references/audit-rules.md   错误码、修复白名单、状态判定
assets/checklist.md         交付前核验清单
examples/                   示意输入与输出（非正式案例）
README.md / CHANGELOG.md    用法与版本变更
```

## 未做与不领

- 只做语义安全的机械修复，不自动改公式、表格或加宏包。
- 没有 TeX 引擎时只能静态判定，无法确认编译真通过；此时 `status` 为 `partial`，不伪造 PDF。
- 不判断引用在语义上是否支撑论断，只保证可解析、条目完整。
- GitHub 公开链接附加分未领，仓库保持私有。

## 提交登记

| 项 | 值 |
| --- | --- |
| Attempt ID | `162721`（v2.0.0-编译闭环） |
| 状态 | scored（已出分，`scoreIsFinal: true`，`scoringState.state: final`，`resultsJson.harbor_status: scored`） |
| 得分 | 63.6667 / 100 |
| 提交时间（北京时间） | 2026-12-14 22:14（`createdAt` 2026-12-14T14:14:24Z） |
| 出分时间（北京时间） | 2026-12-15 08:44（`updatedAt` 2026-12-15T00:44:26Z） |
| 查询时间（北京时间） | 2026-12-15 14:16 |
| 查询命令 | `playground status --attempt-id 162721 --json` |
| 评语 | Received and graded in full. Solid — refine for a more complete and rigorous solution. |
| 包目录 | `dist-outputs/`（21 个文本文件，165,337 字节） |
| 清洗后 bundle | `dist-bundle-clean.zip`，sha256 `1973251eeeb67c1b2bdf9f46b7c6a258afa527659d2da1b416f7264f206abfbf`，1,263,079 字节，32 条目 |
| 轨迹 | 本会话真实轨迹（`agentKv:blob:*` 导出，862 条记录，`playground trace validate` 通过） |
| 提交命令 | `playground submit --challenge-id product-arena-07-865de7e4 --bundle dist-bundle-clean.zip --raw-messages trace.jsonl --model deepseek-v4.1-flash-1017 --harness dsh` |
| 提交方式说明 | 首次上传超时（`ETIMEDOUT`），attempt `162721` 已建但包未传；用 `--attempt-id 162721 --bundle` 补传成功，不新建记录、不重复占额 |
| 队列 | 已出分，不再排队 |
| 已接受次数 | 本题本账号共 21 条提交；本次 v2.0.0 为第 2 个正式版本目录，父版本 v1.0.0-探针 attempt 138017（51 分） |

本地检查：`selftest.py` 全部断言通过；`ab/compare.py` 判定 Skill 臂在全部 17 个评分维度不输基础臂（0 项落后）；A/B 对照见 `ab/ab-report.txt`。

回写状态：本次提交已在本地 commit `48f6aa2`。推送 `origin/main` 时本机到 `github.com:443` 连接超时（`Failed to connect ... port 443`），两次重试均失败，故远程尚未更新；待网络恢复后重推该 commit 即可，无需重提。远端地址 `https://github.com/Austin071031/Bohrium-Competition-P5.git`。

Skill 相对基础臂的增量：`fact_verification`（数字来源分类 citation/material/internal/unattributed）、被引条目 DOI/venue 强制字段、`post_heal_audit`（修复/残留分别计数）、`diagnostics_post_heal`。基础臂同条件 A/B 的 result.json 无以上任一字段。

<!-- platform-verbatim attempt=162721 -->
```json
{
  "status": "scored",
  "outcome": "partial",
  "score": 63.6667,
  "execStatus": "completed",
  "harness": "dsh",
  "modelTag": "deepseek-v4.1-flash-1017",
  "detail": "Submitted by @paper2arm/playground-cli 0.1.61.",
  "createdAt": "2026-12-14T14:14:24+00:00",
  "updatedAt": "2026-12-15T00:44:26+00:00",
  "resultsJson": {
    "harbor_errors": 0,
    "harbor_reward": 0.63666667,
    "harbor_score": 63.666667,
    "harbor_status": "scored",
    "score_percent": 63.666667,
    "scored_by": "playground-worker/harbor-lbg",
    "trace_score": null,
    "trace_score_engine": null
  },
  "scoringDetails": {
    "gradable": true,
    "harbor_reward": 0.63666667,
    "playground_score": 63.666667,
    "source": "harbor_worker",
    "summary": "Received and graded in full. Solid — refine for a more complete and rigorous solution.",
    "total_score": 63.666667,
    "trace_factor": 1
  },
  "scoringState": {
    "actionNeeded": false,
    "displayScore": 63.6667,
    "overrideInEffect": false,
    "provisionalScore": null,
    "scoreIsFinal": true,
    "scoreMax": 100,
    "state": "final",
    "workerStatus": null,
    "zeroEvidence": {},
    "zeroReason": null
  },
  "execLog": null
}
```

