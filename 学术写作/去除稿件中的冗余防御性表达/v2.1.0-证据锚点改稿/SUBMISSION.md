# SUBMISSION — v2.1.0-证据锚点改稿（去除稿件中的冗余防御性表达）

| 项 | 内容 |
| --- | --- |
| 挑战 ID | `challenge-44dab433` |
| 题目 | 去除稿件中的冗余防御性表达 |
| 方向 | 证据锚点子句改稿：在证据账本（v2.0.0，66.08）之上把处置粒度推进到子句，只删防御性子句，保住统计量与科学边界 |
| 父版本 | `v2.0.0-证据账本`（attempt 162896，66.08） |
| 落点 | 提交包根 `SKILL.md`，Harbor 挂载 `/skills/weekly-skill`，入口 `python3 /skills/weekly-skill/scripts/run.py` |
| Attempt ID | `165878` |
| 状态 | scored（`scoringState.state: final`，`scoreIsFinal: true`，`harbor_status: scored`） |
| 得分 | 72.6 / 100（已出分） |
| 评语 | Received and graded in full. Solid — refine for a more complete and rigorous solution. |
| 提交时间（北京时间） | 2026-12-16 09:37 |
| 出分时间（北京时间） | 2026-12-16 10:20 |
| 查询时间（北京时间） | 2026-12-16 14:20 |
| 查询命令 | `playground status --attempt-id 165878 --json` |

# 好任务

**面向的任务**：已经写完的论文讨论里，混进了几类「多余的谨慎」——把结论先扩大到「所有情况都适用」
再否认（set-up-then-deny）、把研究记录没有报告的干扰因素说成可能推翻结果（unfounded doubt）、
以及反复削弱已有发现的空泛退让（empty caveat）。本 Skill 面向**修订阶段的冗余防御性表达去除**，
同时把真正需要的限定——数据、比较对象、阴性结果、作者报告的限制、作者的后续建议——完整留住。

- **适用对象**：拿到成稿讨论、只需把少数过度设防处改顺，又不能把科学边界一并删掉的科研作者及其 Agent。
- **典型输入**：`/input/case.json`（`case_id`、材料清单、`output_contract`）+ `/input/materials/` 下的
  研究记录、完整原稿、编辑要求（Markdown / 文本 / JSON / DOCX / PDF；英文与中文均可）。
- **期望产出**：`/app/output/discussion.md`（完整修订稿）与 `/app/output/result.json`
  （`case_id`、`result.text`、`evidence`、`changes`、`status`、`uncertainties` 以及 `output_contract` 全字段）。
- **明确不处理**：不判断研究记录里的事实是否成立；不新增实验、数据、引用或同义改写；不联网；
  对材料无法判定的句子保守保留（`unclassified`）。

**为什么值得做**：题面点名的伤害很具体——一句「本研究未测量的饮食与空气污染仍可能推翻结果」会抹掉
一个有 CI 的主发现；一句「所有人群都适用，但我们无法宣称」会把清晰结论搅浑；而简单按整句删除又容易
把同一句里的阴性结果或统计区间一起删掉。难点恰好在于：**同一句里既有必须保留的事实/边界，又有必须
删除的防御措辞**。把处置粒度做到子句、并对数字和边界做硬保护，才能同时满足 R1（多余表达处理）与
R2/R3（必要信息、科学边界与证据力度）。

# 好作品

**设计**：单入口、一条命令、确定性规则（无网络、仅标准库 Python 3.8+）。`SKILL.md` 说明用途、运行
契约、规则与失败处理；`references/defensive-taxonomy.md` 给出句子→子句切分、九类处置、双语触发词与
ground test / 保护规则；`scripts/` 是完整管线。

| 文件 | 职责 |
| --- | --- |
| `SKILL.md` | 入口：挂载点、`/input` `/app/work` `/app/output` 契约、规则、失败处理 |
| `references/defensive-taxonomy.md` | 句子/子句切分、九类处置、中英文触发词、ground test、边界保护 |
| `scripts/patterns.py` | 中英文触发词表（先立后否、无据疑虑、空泛退让） |
| `scripts/revision.py` | 切分 → 处置 → 子句级删改 → 核验 → 证据/改动记录 |
| `scripts/run.py` | 读取材料、调用引擎、写 `/app/output/discussion.md`、`result.json` 与 `/app/work/ledger.json` |
| `scripts/selfcheck.py` | 52 条断言的合成自检（中英文、干净稿、边界保留、缺稿） |
| `examples/synthetic/` | 合成示例（非官方固定案例），含 `output.sample/` |

**主要步骤与判断规则**：

1. **读取**：`case.json` / `input.json`，以及 case 声明的 `materials` 与 `materials/` 下全部文件；
   按文件名和声明区分原稿、研究记录、编辑要求。
2. **句子 → 子句**：`split_sentences` 不切断小数点、缩写（`e.g.`、`et al.`）与括号；
   `split_clauses` 在顶层转折/因果连接词处切分子句，括号内连词与分隔符不触发切分
   （`(Δ = +0.4, 95% CI -2.1 to +2.9)` 保持原子）。
3. **子句路由**：每子句先匹配三类防御触发词/结构模式，再用 ground test 与科目信号标注：
   - fact / necessary_limit / negative_result / recommendation → **保留**；
   - set_up_then_deny / unfounded_doubt / empty_caveat → **删除**；
   - 触发词未命中或材料无法判定 → `unclassified`，**保守保留**。
4. **有界改稿**：
   - 纯防御句整句删除；
   - 混合句只删防御性子句，保留被保护子句；若幸存子句以从属连词开头（`although`、`虽然`、`由于`），
     剥掉连词并修整定性，避免残句；
   - 防御措辞与数字或材料内限制同处一个不可分子句时，**整句原样保留**，标 `unresolved_defensive`，
     状态降为 `partial`，原因写入 `uncertainties`；
   - 若幸存子句会变成残句（以 `which` / `and` 开头等），同样原样保留并记 `partial`。
5. **改后核验**：所有被保护子句必须在修订稿中存活；修订稿不得出现材料中不存在的数字。
6. **契约输出**：`result.json` 含全部契约字段并镜像 `output_contract`；`changes` 记录每处改动的
   `action`、`material_id`、`before`、`after`、`reason`；`evidence` 将保留主张映射到 `case.json`
   声明的材料编号；状态诚实使用 `success` / `partial` / `failed`。

**复用**：输入契约只有 `case.json + materials/`。换研究材料、换语言（中/英自动识别）、换案例都不改
代码；无研究记录时退化为仅凭原稿与编辑要求判断并在 `uncertainties` 说明。

# 好效果

**实际做过的验证**（只写做过的）：

- 合成示例 `examples/synthetic`（检出器精度评价，英文，标注为合成示例、非官方案例）：
  `python3 scripts/run.py --input examples/synthetic` 退出码 0，产出 `discussion.md` 与 `result.json`
  （`status.code = success`，`changes` 3 条，`evidence` 5 条）。
  - set-up-then-deny 句与空泛退让句被整句删除；
  - 混合句只删无据疑虑子句，保留 `Recall did not improve over the manual baseline (Δ = +0.4, 95% CI -2.1 to +2.9)`；
  - `Calibration slides were not randomized...`、`single-site capture over eight weeks`、
    `Future work could test...` 原样保留；无新增数字。
- `python3 scripts/selfcheck.py` → **PASS 52 checks，退出码 0**。断言覆盖：契约字段齐全、`status.code` 合法、
  `result.text` 与 `discussion.md` 一致、中英文两类稿件的三类多余措辞路由、混合句子句级删改、
  括号内 CI/Δ 保护、无杜撰数字、证据 `material_id` 合法、原稿已干净时原样返回且 `changes = []`、
  可分子句边界保护（`鉴于本研究为单中心设计，结果应谨慎解读` → 保留 `本研究为单中心设计。`）、
  不可分子句边界保护（原样保留且 `status.code = partial` 并写入 `uncertainties`）、
  缺稿时仍写出 `status.code = failed` 的 `result.json`。
- 中文合成稿：主发现 `18米（95% CI 4–32）`、阴性结果 `住院率未降低（RR 1.02，95% CI 0.81–1.28）`、
  限制 `单中心入组、随访12周`、建议 `未来工作可以检验...` 全部保留；三类防御句删除。
- 缺稿输入：`result.json` 仍生成，`status.code = failed`，五个契约字段齐全。

**仍会失败或有限制**：

- 规则判「措辞归属」，不判事实真伪：它证明一句话在材料内且强度一致，不证明研究正确。
- 触发词表之外的同义改写会落入 `unclassified` 保守保留，可能漏删个别防御表达。
- 防御措辞与受保护边界融合在同一不可分子句内时不拆分子句，原样保留并报 `partial`（宁留不错删）。
- 不生成更顺滑的同义改写，只做删除与连接词修整；幸存句可能仍略显生硬。
- 没有在官方固定案例 C01–C03 上运行或报分；`examples/` 是合成示例，`output.sample/` 不是正式成绩。

<!-- platform-verbatim attempt=165878 -->
```json
{
  "id": 165878,
  "status": "scored",
  "execStatus": "completed",
  "score": 72.6,
  "outcome": "partial",
  "resultsJson": {
    "harbor_errors": 0,
    "harbor_reward": 0.726,
    "harbor_score": 72.6,
    "harbor_status": "scored",
    "score_percent": 72.6,
    "scored_by": "playground-worker/harbor-lbg",
    "trace_score": null,
    "trace_score_engine": null
  },
  "scoringDetails": {
    "gradable": true,
    "harbor_reward": 0.726,
    "playground_score": 72.6,
    "source": "harbor_worker",
    "summary": "Received and graded in full. Solid — refine for a more complete and rigorous solution.",
    "total_score": 72.6,
    "trace_factor": 1
  },
  "scoringState": {
    "actionNeeded": false,
    "displayScore": 72.6,
    "overrideInEffect": false,
    "provisionalScore": null,
    "scoreIsFinal": true,
    "scoreMax": 100,
    "state": "final",
    "workerStatus": null,
    "zeroEvidence": {},
    "zeroReason": null
  },
  "createdAt": "2026-12-16T01:37:34+00:00",
  "updatedAt": "2026-12-16T02:20:25+00:00",
  "harness": "harbor-lbg",
  "modelTag": "unknown",
  "detail": "Submitted by @paper2arm/playground-cli 0.1.61.",
  "author_name": "A0516",
  "authorId": "a0516",
  "challengeId": "challenge-44dab433",
  "bundlePath": null,
  "bundleStatus": null,
  "execLog": null
}
```
<!-- /platform-verbatim -->
