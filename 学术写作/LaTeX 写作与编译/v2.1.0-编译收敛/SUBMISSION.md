# LaTeX 编译闭环 2.1.0

答「学术写作 / LaTeX 写作与编译」（`product-arena-07-865de7e4`）。父版本 `v2.0.0-编译闭环`，attempt `162721`，63.6667。

## 好任务

题面要的是同一份源码树：编译得通、改得对、交得可用、复现得了。上一版已经能按文件和行号给出根因，并只做不改文意的修复。它的编译计划在有参考文献时只跑两遍 pdflatex，不跑 bibtex，引用编号不会收敛。题面点名的章节和命令也没有逐条对着 `task.md` 核对。

## 好作品

一条命令：

```bash
python3 /skills/weekly-skill/scripts/run.py --input /input --work /app/work --output /app/output
```

有 `\bibliography` 时配方是 `pdflatex`、`bibtex`、`pdflatex`、`pdflatex`，写在 `compile.recipe`。`latexmk` 和 `tectonic` 各跑一次。没有引擎就不声称 PDF，`status` 为 `partial`。`result.json` 含 `case_id` 和 `output_contract` 的全部字段。

必填项只读 `task.md` 里的 Required sections / 必填章节、Required commands / 必填命令。公式里的 `&`、未配对的 `\left`、浮动体外的标题只报告，不改写公式。

## 好效果

`examples/synthetic/` 是合成示例，不是平台案例。自检 `scripts/selftest.py` 断言：缺 Methods、equation 里的 `&`、未配对 `\left`、浮动体外标题、标题前标签，以及 bibtex 在配方的第二步。同一输入跑两次，`result.json` 逐字节相同。

## 提交登记

| 项 | 值 |
| --- | --- |
| Attempt ID | `163899` |
| 状态 | scored（已出分，`scoreIsFinal: true`，`scoringState.state: final`，`resultsJson.harbor_status: scored`） |
| 得分 | 54.6667 / 100 |
| 提交时间（北京时间） | 2026-12-15 14:35 |
| 出分时间（北京时间） | 2026-12-16 01:00（`updatedAt` 2026-12-15T17:00:05Z） |
| 查询时间（北京时间） | 2026-12-16 10:31 |
| 查询命令 | `playground status --attempt-id 163899 --json` |
| 评语 | Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution. |
| 包 | `bundle-clean.zip`，sha256 `670d019c67ee566ecebc470b8ac45b35a02476ec493f23023a29e7296952c83c`，47795 字节，27 条 |

本地合成示例 `SYNTHETIC-LATEX-01` 的真实产物在 `5th/学术写作/865de7e4__latex-compile-loop/outputs/final/`。

<!-- platform-verbatim attempt=163899 -->
```json
{
  "status": "scored",
  "outcome": "partial",
  "score": 54.6667,
  "execStatus": "completed",
  "harness": "cursor-agent",
  "modelTag": "grok-4.7",
  "detail": "Submitted by @paper2arm/playground-cli 0.1.61.",
  "createdAt": "2026-12-15T06:35:42+00:00",
  "updatedAt": "2026-12-15T17:00:05+00:00",
  "resultsJson": {
    "harbor_errors": 0,
    "harbor_reward": 0.54666667,
    "harbor_score": 54.666667000000004,
    "harbor_status": "scored",
    "score_percent": 54.666667,
    "scored_by": "playground-worker/harbor-lbg",
    "trace_score": null,
    "trace_score_engine": null
  },
  "scoringDetails": {
    "gradable": true,
    "harbor_reward": 0.54666667,
    "playground_score": 54.666667,
    "source": "harbor_worker",
    "summary": "Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution.",
    "total_score": 54.666667,
    "trace_factor": 1
  },
  "scoringState": {
    "actionNeeded": false,
    "displayScore": 54.6667,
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
