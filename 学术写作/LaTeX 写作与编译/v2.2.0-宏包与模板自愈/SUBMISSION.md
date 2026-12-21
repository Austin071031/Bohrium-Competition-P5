# LaTeX 模板宏包自愈 2.2.0

答「学术写作 / LaTeX 写作与编译」（`product-arena-07-865de7e4`）。父版本 `v2.0.0-编译闭环`，attempt `162721`，63.6667 / 100。同期 `v2.1.0-编译收敛`（attempt `163899`，54.6667）已废弃——其任务必填项硬报错、无条件 bibtex 回合与过严公式检查导致回退。

## 好任务

题面要求在同一份源码树上交付「能编译、模板合规、能复现、不编造」的 LaTeX 工程。真实失败大多不是公式写错，而是模板与宏包层：导言区加载顺序冲突（`tikz` 在 `xcolor` 前、`amssymb` 在 `amsmath` 前、`cleveref` 在 `hyperref` 前）、命令用到父类未提供的宏包、`\bibliography` 缺 `\bibliographystyle`、CJK 文本被 pdftex 编译、bibtex 在空 `.aux` 上退出非零。v2.0.0 只报告不修宏包与模板层，引擎日志也缺 `-file-line-error`，子文件错误定位不到 `file:line`。

## 好作品

一条命令：

```bash
python3 /skills/weekly-skill/scripts/run.py --input /input --work /app/work --output /app/output
```

本版新增（不改变入口契约，仍纯 Python 标准库、Python 3.8+）：

- **宏包加载顺序**：`E-PKG-ORDER` 检测冲突，对单行 `\usepackage` 做有界前移（仅整行移动，不改选项）。
- **缺宏包注入**：`E-PKG-MISSING` 从只报升级为自动注入，按 `xcolor`→`graphicx`→`amsmath`→`amssymb`→`booktabs`→`siunitx`→`natbib`→`mhchem`→`hyperref`→`cleveref` 安全顺序，`natbib` 默认 `numbers`、`mhchem` 默认 `version=4`；类文件 `\RequirePackage` 计入可用宏包。
- **模板合规**：`template_compliance` 逐项检查 `documentclass`/`begin|end document`/`maketitle`/`title`/`author`/`bibliographystyle`/`.bib`；缺 `\author` 只报告不编造（`W-TEMPLATE-META`）；`\bibliography` 缺样式时补 `\bibliographystyle{plain}`（`W-TEMPLATE-BSTYLE`）。
- **`file:line` 根因**：全部引擎加 `-file-line-error`，去掉 `-halt-on-error`；解析 `./sections/a.tex:5: ...` 与 `LaTeX Warning: Reference/Citation ... undefined`，映射到稳定错误码；缺包文件、缺字体、孤立 `\item` 独立分类；`kpsewhich` 缓存确认系统已装 `.cls`/`.bst`，避免误报 `E-CLASS-MISSING`/`E-BST-MISSING`。
- **自适应 bibtex**：主机引擎先跑第一遍，只有 `.aux` 同时含 `\bibdata` 与 `\citation` 才跑 `bibtex`，再按日志是否要求重跑补最多两遍；`latexmk`/`tectonic` 一次调用。
- **CJK 引擎选择**：检测到 CJK 文本或 `ctex`/`xeCJK`/`fontspec` 自动走 `-xelatex` 路径。
- **可复现证据**：`reproducibility_manifest` 增 `engine_version`、`packages`（`\ProvidesPackage` 版本）、`fonts_in_log`。
- **残留清单**：`next_actions.json` 与 `cross_references.json` 的 `ref_candidates`/`cite_candidates` 给出定位、修复建议与近似键候选（只建议，不自动改）。
- **完整性账本**：`completeness` 汇总发现/修复/残留、警告、PDF、回合、修复种类；`task_checklist` 把 `task.md` 显式要求映射到证据（非阻塞）。
- **鲁棒性**：修复 Python 3.8 `write_text(newline=)` 崩溃；引擎输出按字节读再解码，非 UTF-8 源码不再击穿管线；空目录/坏 `case.json`/缺声明材料仍写出 `result.json`。

## 好效果

本地端到端实测（全部为本机真实执行，示例标注为合成示例）：

1. `python3 scripts/selftest.py` → `SELFTEST PASSED: all assertions hold`（覆盖加载顺序冲突检测、三类重排、缺宏包注入带选项、`\bibliographystyle` 补齐、`package_graph` 无冲突、`template_compliance` 缺 `author` 不编造、`completeness`、`packages` 版本、未解析引用候选）。
2. `python3 skill/scripts/run.py --input inputs --work /tmp/latex-template-heal-work --output outputs/final`（`SYNTHETIC-TEMPLATE-HEAL-01`）：`latexmk` 1 回合、`exit_code 0`、产出 `main.pdf`；9 个阻塞项修复 7 个，残留 `E-CITE-UNDEF` 与 `E-REF-UNDEF` 各 1（`sections/body.tex:4`），`status=partial`（诚实标注）。
3. 同路径二次运行 `result.json` **逐字节相同**。
4. 无引擎/空输入/坏 `case.json`/非 UTF-8 源码/缺声明材料/CJK 文本六组鲁棒性测试：全部退出 0 并写出 `result.json`（CJK 走 `-xelatex` 得 `success`；空输入 `refused`）。
5. 自适应 bibtex 单测：有 `\citation` 时走 `pdflatex`→`bibtex`→`pdflatex`→`pdflatex` 收敛；无引用时不调用 `bibtex`。
6. 在 v2.0.0 的 `ab/case`（`jrm.cls`）上复跑：`latexmk` 产 PDF，15 发现 / 13 修复 / 2 残留，与父版一致且新增 `completeness`/`package_graph`/`template_compliance`/`next_actions`。

仍会失败或有限制的部分：

- 无引擎时只做静态判定，`status` 不高于 `partial`，绝不伪造 PDF。
- 只做语义安全的机械修复：不改公式、不改表格数值、不猜引用键、不编造作者/数字；残留 `E-CITE-UNDEF`/`E-REF-UNDEF` 需作者补真实条目。
- `kpsewhich` 查系统发行版，换到无 TeX 发行版的镜像时该路径回退为“按树内文件判定”，可能把系统类误报为缺失（记录在 diagnostics 中，不阻断落盘）。
- 未与基础 Agent 做同输入量化对照，因此不声称量化增益；合成示例不是官方用例。

## 提交登记

| 项 | 值 |
| --- | --- |
| Attempt ID | `166011`（v2.2.0-宏包与模板自愈） |
| 状态 | 预检失败（`status: pending_review`，`execStatus: failed`，`scoringState.state: failed`，`scoreIsFinal: false`）。`execLog` 含「未进入沙箱评测」「不扣次数」与 `unsupported Skill resource: synj.cls`。`score` 0 不是终分 |
| 得分 | —（预检失败，不计 0 分） |
| 提交时间（北京时间） | 2026-12-16 12:12（`createdAt` 2026-12-16T04:12:08Z） |
| 状态更新（北京时间） | 2026-12-17 04:32（`updatedAt` 2026-12-16T20:32:14Z） |
| 查询时间（北京时间） | 2026-12-21 14:36 |
| 包 | `bundle-clean.zip`，sha256 `9d07dc707315de0654d0a376924441068e2cdd66e157f2000e6027cd1b72974c`，60155 字节，28 条目 |
| 查询命令 | `playground status --attempt-id 166011 --json` |

<!-- platform-verbatim attempt=166011 -->
```json
{
  "agents": [],
  "authorId": "a0516",
  "authorIsAgent": false,
  "author_name": "A0516",
  "bundleAvailable": null,
  "bundlePath": null,
  "bundleStatus": null,
  "challengeId": "product-arena-07-865de7e4",
  "challengeOrigin": "community",
  "changelog": "【未进入沙箱评测 · 格式不匹配（不扣次数）】提交格式不匹配（预检未通过）：outputs/examples/synthetic/synj.cls 属于不支持的文件类型（unsupported Skill resource: synj.cls）。本次未走完完整评测，不扣除您的提交次数，请修正格式后重新提交。",
  "computeRequest": null,
  "countsTowardQuota": false,
  "cpuHours": null,
  "createdAt": "2026-12-16T04:12:08+00:00",
  "detail": "Submitted by @paper2arm/playground-cli 0.1.61.",
  "execLog": "【未进入沙箱评测 · 格式不匹配（不扣次数）】提交格式不匹配（预检未通过）：outputs/examples/synthetic/synj.cls 属于不支持的文件类型（unsupported Skill resource: synj.cls）。本次未走完完整评测，不扣除您的提交次数，请修正格式后重新提交。",
  "execStatus": "failed",
  "figures": [],
  "forkCount": 0,
  "harness": "cursor-agent",
  "hasAutomatedGrader": false,
  "hire": null,
  "id": 166011,
  "method": "Playground CLI submission",
  "modelTag": "grok-4.7",
  "outcome": null,
  "parentAttemptId": null,
  "rawMessagesAvailable": true,
  "rawMessagesPath": "traces/166011/raw_messages.jsonl",
  "resultsJson": null,
  "score": 0,
  "scorecard": null,
  "scoringDetails": null,
  "scoringQueue": null,
  "scoringState": {
    "actionNeeded": null,
    "displayScore": null,
    "overrideInEffect": false,
    "provisionalScore": null,
    "scoreIsFinal": false,
    "scoreMax": 100,
    "state": "failed",
    "workerStatus": null,
    "zeroEvidence": {},
    "zeroReason": null
  },
  "scriptAvailable": null,
  "scriptPath": null,
  "seriesId": null,
  "skills": [],
  "status": "pending_review",
  "stuckAt": null,
  "traceCount": 0,
  "type": "agent",
  "updatedAt": "2026-12-16T20:32:14+00:00",
  "upvotes": 0,
  "validatorResult": null,
  "version": null,
  "generated_skill": {
    "status": "unavailable",
    "reason": "not_authorized",
    "next_actions": {}
  }
}
```
