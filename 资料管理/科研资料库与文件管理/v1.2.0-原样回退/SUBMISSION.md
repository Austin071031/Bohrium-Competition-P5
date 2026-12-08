# v1.2.0-原样回退 提交记录

| 项目 | 内容 |
| --- | --- |
| 挑战 ID | challenge-2bfd9194 |
| 赛道 / 题目 | 资料管理 / 科研资料库与文件管理 |
| Attempt ID | 150131 |
| 状态 | 已出分 |
| 得分 | 64.3333 |
| 查询命令 | `playground status --attempt-id 150131 --json`（2026-12-08 10:29 北京时间） |
| 出分时间 | 2026-12-07T16:07:11Z（北京时间 2026-12-08 00:07:11），提交后约 51 分钟 |
| 方向 | 原样回退：68.6667 形态零改动重交 |
| 父版链 | 149386（v1.1.1-别名与约定目录重包，0）← 145575（v1.1.0-别名与约定目录，0）← 138898（v1.0.0-初版，68.6667） |
| 源提交 | b84a2045ff0df6b8bb62feae78fc7c929c6e5890（Academic-Document-Management，科研资料库与文件管理/v2.2.0-元数据正确性强化） |
| GitHub 附加分 | 未领取（本份不提交 `GITHUB_URL.txt`，仓库保持私有；平台未返回 `github_reason`） |
| 版本目录 | 资料管理/科研资料库与文件管理/v1.2.0-原样回退 |

## 22 个技能文件核对

复制源：`资料管理/科研资料库与文件管理/v1.0.0-初版/`；目标：本目录。复制前后各跑一次 `git hash-object`，逐文件比对给定清单：

| 核对项 | 结果 |
| --- | --- |
| 源目录 22 个文件 hash-object vs 给定清单 | 22/22 一致，0 不一致 |
| 目标目录 22 个文件 hash-object vs 给定清单 | 22/22 一致，0 不一致 |
| 目标目录文件数 | 22（只含技能本体，不含 `SUBMISSION.md` / `CHANGELOG.md`） |
| 源目录额外文件 | `CHANGELOG.md`、`SUBMISSION.md`（版本元数据，未复制） |
| `diff -r`（忽略 `SUBMISSION.md`、`CHANGELOG.md`）`v1.0.0-初版` vs 本目录 | 退出码 0，无差异 |

逐文件 hash 清单（`git hash-object`）：

```text
SKILL.md                              99bd57d1f1dc51f937863625fddbfcda3dd94301
README.md                             742e13103bbf70d0b1f2708305930810505e5833
config/field_dictionary.json          fbaee992bec835c47527a431b5e1406948f9c1f0
examples/minimal_example.md           9cff235e14d73ad9876214d7504ac7bfa77d8f40
references/edge_cases.md              4af951f554a05d0ca6b69c6fdf6e7e2f18d1193d
references/output_contract.md         83b56835db5d89e00c6b78d4c81a009cc5dd9ae6
references/provenance_model.md        b28f18306253b925da159ee19a4657449c89289b
references/reproduce.md               91a405a3676a5ea9e3ea605a5b4756d9c9fb1f25
schemas/provenance.schema.json        456d2d359e0752eeddcc25b672bbaded93c4b93e
schemas/result.schema.json            a02cda57b0b5bb4446528c2933e764b1af95be90
scripts/adjudicate.py                 246efeef86b19bdf01eac4a3e2f5c0be80bf1426
scripts/build_manifest.py             b68cebfafa716e8aa6665c0b08a555df000ba52a
scripts/extract_from_content.py       9b7e7444db15be02473a6a8c5c207cd00eec8ec5
scripts/extract_from_filename.py      252d4f95d72399ac4c7139af46dc6817a16e247d
scripts/finalize.py                   9c442d673a275de2d061cfc11c911a376b816243
scripts/join_companion.py             1a73dead6fb1f59c4f76f17871b123a582eb5293
scripts/ledger_common.py              eee5d74fdad69813944a130e1abea519984a3c61
scripts/parse_admin_notes.py          37679ce9928ad270e8167c0ac6475cf49557f74e
scripts/preflight_check.py            4b5a3defcfd4c4fab3b2ac173f127941b401a70b
scripts/provenance_pipeline.py        b9fd3edc5ccc294a112fbb8ddcf541db43d99996
scripts/qa_cite.py                    418e6a49095c00e5146393522ac67716d665a2f1
scripts/recover.py                    b46d48ff0d2a0eb53a72515786e06f96a85a7b0e
```

## 运行复核（按评测原姿势）

环境：Windows 会话本机未安装 WSL（`wsl.exe -l -v` 退出码 1，提示需 `wsl --install`），改用 Git Bash 3.6.6（MSYS）作为 POSIX 环境；用 `subst Z:` 把演示根映射成盘符并在 `Z:\` 下执行，使原生 Python 3.12.10 能按字面解析 `/input`、`/app/work`、`/app/output`、`/skills/weekly-skill`（`MSYS2_ARG_CONV_EXCL='*'` 关闭 MSYS 参数改写）。`python3` 由指向 `python` 的 shim 提供（本机 Microsoft Store 的 `python3` 别名不可用）。

输入：`/skills/weekly-skill` 放入 22 个技能文件；`/input` 演示案例含中文文件名、改名备份、管理备注（GBK CSV）、伴随表（UTF-8-BOM，含幽灵行）、内容相同副本、文本两版、深层目录、含成员的正常 zip、截断坏 zip、空目录；`case.json` 的 `output_contract` 键为 library / manifest / duplicates / versions / search_results / recovery_log / status / uncertainty / index，另含 `searches`（3 条）与 `recovery`（2 条）；`task.md` 写明资料库整理要求。

逐字执行 `SKILL.md` 的两条命令，两轮各自在全新 `/app/work`、`/app/output` 上运行：

```bash
python3 /skills/weekly-skill/scripts/finalize.py --input /input --work /app/work --output /app/output --config /skills/weekly-skill/config/field_dictionary.json --partial
python3 /skills/weekly-skill/scripts/provenance_pipeline.py --input /input --work /app/work --output /app/output
```

| 项目 | 第 1 轮 | 第 2 轮 |
| --- | --- | --- |
| `finalize.py --partial` 退出码 | 0 | 0 |
| `provenance_pipeline.py` 退出码 | 0 | 0 |
| 管线内部 9 个子步骤 | 全部 rc=0（`all_ok=True`） | 全部 rc=0（`all_ok=True`） |
| `result.json.status` | complete | complete |
| traceback | 无 | 无 |

`/app/output` 产物（两轮相同）：`result.json`、`library/`、`manifest.json`、`manifest.csv`、`duplicates.json`、`versions.json`、`provenance.jsonl`、`field_coverage_report.md`、`search_results.json`、`recovery_log.json`、`recovery_log.jsonl`（共 10 个文件 + `library/`，library 内 14 个文件）。

验收项：

| 验收项 | 结果 |
| --- | --- |
| `result.json` 含 `case_id` 与 `output_contract` 每个键 | 通过；可映射键指向真实产物，`index` 无对应产物 → `null` 且 `uncertainty` 有说明 |
| `library/` 每个文件 sha256 与源文件一致 | 通过（manifest 中 12 条 `library_path` 逐个重算一致，纯输入文件另与 `/input` 源文件比对一致） |
| `provenance.jsonl` 每条带 file/source/evidence | 通过（70 行，缺失 0） |
| 检索命中带 file/line/snippet | 通过（10 条命中，缺失 0；第 3 条查询无证据 → `no_evidence`） |
| 恢复 + sha256 校验 | 通过（2 条请求均 `restored`） |
| 幂等（两轮对比） | library 快照 14/14 逐文件 sha256 一致；manifest 字段值一致；duplicates 分组一致（1 组）；versions 链一致（2 条） |

## 本地静态检查

在只含 22 个技能文件的暂存目录中运行：

| 命令 | 退出码 |
| --- | --- |
| `python3 -m py_compile scripts/*.py` | 0 |
| `python3 scripts/preflight_check.py --output /tmp/library-preflight.json` | 0 |

`preflight_report.json` 未写入版本目录。

## 打包与提交

| 项目 | 内容 |
| --- | --- |
| 打包协议 | CLI `playground submit --outputs <22 文件目录> --raw-messages <轨迹> --model deepseek-v4.1-flash-1017 --harness dsh --dry-run --bundle-out` 先出 dry 包，再解包剪裁、单次 `python3 zipfile` 打出 final.zip，自检对着 final.zip 本身 |
| final.zip sha256 | `92080c0640bf02048603dad1e2d7d48ccfda086436bb321fe18d31adeb11eb8b`（194306 字节，34 条目） |
| 终包自检 | 全项 PASS：22 个 outputs 的 git blob 哈希 22/22 命中冻结清单（并用真实 `git hash-object` 交叉核对）；`SKILL.md` 在 outputs 根且唯一；无 `__pycache__`/`.pyc`；任何文件无 BOM、可 UTF-8 解码；JSON 全可解析；`outputs/scripts/*.py`（12 个）与 `src/reproduce.py` `py_compile` 退出码 0；无符号链接、无重名条目；`native_trace/` 恰好一份且与 `--raw-messages` 逐字节相同（sha256 `92d9298ec1cf0b68…`，108418 字节）；无 `PLACEHOLDER` 占位、无 `results/`、无 `logs/`、无夹具、无 `GITHUB_URL.txt`/`preflight_report.json`/`session_trace.jsonl`；包内无令牌值；zip 189.7KB ≤ 200KB。另在解包目录里跑包内自带的 `src/reproduce.py`，输出 `OK: 22/22 Skill files match their frozen git blob hashes` |
| 平台返回 bundle_sha256 | `92080c0640bf02048603dad1e2d7d48ccfda086436bb321fe18d31adeb11eb8b` |
| 比对 | 一致（本地 `sha256sum final.zip` 与平台 `bundle_sha256` 完全相同；平台 `native_trace.sha256` = `92d9298ec1cf0b68cc8d762b20741bd586a369aa8a1c836965fcd839dc214225`，与本地 `--raw-messages` 一致） |
| 提交回执 | `attempt_id=150131`、`status=submitted`、`createdAt=2026-12-07T15:16:02+00:00`、`modelTag=deepseek-v4.1-flash-1017`、`harness=dsh`、`bundle bytes=194306 / entries=34`；额度策略 `contest-rounds-v5-20261203-bohr-dec-5`，`limit=5`、`used=4`、`refused=false`，窗口 `2026-12-02T13:00:00Z`–`2026-12-31T16:00:00Z` |

终包布局：`outputs/`（22 个技能文件，逐字节同 `v1.0.0-初版`）、`native_trace/native_trace.jsonl`、`raw_messages.jsonl`、`traces/raw_messages.jsonl`、`traces/trace.jsonl`、`arm_manifest.json`、`submission.json`、`characterization.json`、`Dockerfile`、`requirements.txt`、`README.md`、`src/reproduce.py`、`execution/run.log`；`results/` 与 `logs/` 已按规程删除。

自检口径的两处说明（均为记录，不改包）：

- **CRLF**：22 个技能文件带源文件的 CRLF（本仓库 `core.autocrlf=true`，工作区检出为 CRLF，`git` 存储为 LF；冻结的 hash 清单就是 LF 归一化后的 git blob 哈希，22/22 命中）。铁律禁止改动任何一个字节、禁止统一换行，且既往前述已提交的包（如 talk-organizer、latest-literature 两包）同样是 CRLF，因此不对这 22 个文件做换行归一；自检的「无 CRLF」只施加于本次打包新写的文件（Dockerfile、requirements.txt、README.md、characterization.json、src/reproduce.py、native_trace），它们全为 LF。
- **credential 扫描**：`outputs/scripts/preflight_check.py` 自身就含 `ghp_`、`sk-`、`-----BEGIN … PRIVATE KEY` 这些**检测用正则字面量**，属技能本体、不可改；故扫描按真实凭证值（`ghp_[A-Za-z0-9]{20,}` / `asp_[A-Za-z0-9]{20,}` / `sk-[A-Za-z0-9]{20,}` / 私钥头 / 本次两个令牌原文）判定，结果为空。「PLACEHOLDER」一词仅残留在轨迹里（轨迹记录了读 CLI 占位文件的过程），骨架文件中已无。

## 已知形态（v2.2.0 既有行为，记录不改）

- 备注文件与伴随表自身会被解析出 `title`：例如 `元数据.csv` 的 `title` 取到表头行 `文件名,标题,年份,项目`，`管理备注.csv` 取到 `原文件,新文件,说明`；`case.json` 也会被内容嗅探出 `title`（JSON 片段）。这是 v2.2.0 既有形态。
- `case.json` / `task.md` 被扫描留痕但不组织进 `library`（`library_path=null`，`origin=harness`）。
- `output_contract` 里无对应产物的键（本次 `index`）为 `null` 并在 `uncertainty` 说明；另外 `output_contract.uncertainty` 会出现一条冗余的 null 说明，原因是 `finalize.py` 先判 contract 键、后回填 `uncertainty`，属既有顺序，不改。
- 恢复产物 `library/recovered/` 是派生物，不进 `manifest`，只由 `recovery_log.json[l]` 记账；同时原始 zip 成员仍会正常落库一次。
- 版本链的启发式会把同主干的改名备份也连出一条 `superseded_by`（本次 `_备份` → `_v2`），与管理备注事实链并存；管理备注链的 `evidence` 指向 CSV 行。
- 坏压缩包、空目录、伴随表幽灵行、无证据查询均登记 `uncertainty`，不静默跳过。

## 三句结论

本份与 138898 的技能内容逐字节相同。
回退依据是 145575、149386 两次 0 分，且同内容重包同样 0。
本份不追求新增能力，只求回到已证明可出分的形态。

<!-- platform-verbatim attempt=150131 -->
```json
{
  "id": 150131,
  "status": "scored",
  "score": 64.3333,
  "execLog": null,
  "resultsJson": {
    "harbor_errors": 0,
    "harbor_reward": 0.64333333,
    "harbor_score": 64.33333300000001,
    "harbor_status": "scored",
    "score_percent": 64.333333,
    "scored_by": "playground-worker/harbor-lbg",
    "trace_score": null,
    "trace_score_engine": null
  },
  "scoringDetails": {
    "gradable": true,
    "harbor_reward": 0.64333333,
    "playground_score": 64.333333,
    "source": "harbor_worker",
    "summary": "Received and graded in full. Solid — refine for a more complete and rigorous solution.",
    "total_score": 64.333333,
    "trace_factor": 1
  },
  "scoringState": {
    "actionNeeded": false,
    "displayScore": 64.3333,
    "overrideInEffect": false,
    "provisionalScore": null,
    "scoreIsFinal": true,
    "scoreMax": 100,
    "state": "final",
    "workerStatus": null,
    "zeroEvidence": {},
    "zeroReason": null
  },
  "createdAt": "2026-12-07T15:16:02+00:00",
  "updatedAt": "2026-12-07T16:07:11+00:00"
}
```
<!-- /platform-verbatim -->

## 出分说明

- 判词为正向模板（Solid），`gradable=true`、`trace_factor=1`、`execLog=null`，与 145575、149386 那两次的 not a complete, genuinely-derived solution 不同。
- 技能内容是 v1.0.0-初版 22 个文件的字节副本，与 138898（68.6667）逐字节相同。同一内容两次出分：68.6667 与 64.3333，相差 4.33 分；138898 那次带一次 Harbor 基础设施故障（trial_errors=1）。
- 由此可判：0 分跟着 v1.1.0 的内容走，与打包、轨迹长度无关；v2.2.0 字节在本期窗口内仍能拿到 60 分以上，但同一份字节在本期案例集下比第四期（74）低约 10 分。
