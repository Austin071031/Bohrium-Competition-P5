# SUBMISSION — v2.2.0-证据锚点增强（去除稿件中的冗余防御性表达）

| 项 | 内容 |
| --- | --- |
| 挑战 ID | `challenge-44dab433` |
| 题目 | 去除稿件中的冗余防御性表达 |
| 方向 | 证据锚点改稿（子句级 + 附着剥离 / 状语搜救 / 过渡修复） |
| 父版本 | `v2.1.0-证据锚点改稿`（attempt 165878，72.6；承接 `v2.0.0-证据账本` 66.08） |
| 落点 | 提交包根 `SKILL.md`，Harbor 挂载 `/skills/weekly-skill`，入口 `python3 /skills/weekly-skill/scripts/run.py` |
| Attempt ID | `166270` |
| 状态 | scored（`scoringState.state: final`，`scoreIsFinal: true`，`harbor_status: scored`） |
| 得分 | 66.33 / 100（已出分） |
| 评语 | Received and graded in full. Solid — refine for a more complete and rigorous solution. |
| 提交时间（北京时间） | 2026-12-16 15:21 |
| 出分时间（北京时间） | 2026-12-16 16:29 |
| 查询时间（北京时间） | 2026-12-21 16:13 |
| 查询命令 | `playground status --attempt-id 166270 --json` |

# 好任务

**面向的任务**：已经写完的论文讨论里混进了三类「多余的谨慎」——把结论先扩大到「所有情况都适用」再否认
（set-up-then-deny）、把研究记录没有报告的干扰因素说成可能推翻结果（unfounded doubt）、以及反复削弱
已有发现的空泛退让（empty caveat）。本 Skill 面向**修订阶段的冗余防御性表达去除**，同时把真正需要的
限定——数据、比较对象、阴性结果、作者报告的限制、作者的后续建议——完整留住。

- **适用对象**：拿到成稿讨论、只需把少数过度设防处改顺，又不能把科学边界一并删掉的科研作者及其 Agent。
- **典型输入**：`/input/case.json`（`case_id`、材料清单、`output_contract`）+ `/input/materials/` 下的
  研究记录、完整原稿、编辑要求（Markdown / 文本 / JSON / DOCX / PDF；英文与中文均可）。
- **期望产出**：`/app/output/discussion.md`（完整修订稿）与 `/app/output/result.json`
  （`case_id`、`result.text`、`evidence`、`changes`、`status`、`uncertainties` 以及 `output_contract` 全字段）。
- **明确不处理**：不判断研究记录里的事实是否成立；不新增实验、数据、引用或同义改写；不联网；
  对材料无法判定的句子保守保留（`unclassified`）。

**为什么值得做**：难点恰好在于**同一句里既有必须保留的事实/边界，又有必须删除的防御措辞**。
一句「本研究未测量的饮食与空气污染仍可能推翻结果」会抹掉一个有 CI 的主发现；按整句删除又会把同一句的
阴性结果或统计区间一起删掉。把处置粒度做到子句、并对数字和边界做硬保护，才能同时满足 R1（多余表达处理）
与 R2/R3（必要信息、科学边界与证据力度）。

# 好作品

**设计**：单入口、一条命令、确定性规则（无网络、仅标准库 Python 3.8+）。`SKILL.md` 说明用途、运行
契约、规则与失败处理；`references/defensive-taxonomy.md` 给出句子→子句切分、处置类别、双语触发词、
附着/搜救/过渡规则与 ground test；`scripts/` 是完整管线。

| 文件 | 职责 |
| --- | --- |
| `SKILL.md` | 入口：挂载点、`/input` `/app/work` `/app/output` 契约、规则、失败处理 |
| `references/defensive-taxonomy.md` | 句子/子句切分、处置、双语触发词、附着/搜救/过渡、ground test、边界保护 |
| `scripts/patterns.py` | 中英文触发词表（先立后否、无据疑虑、空泛退让） |
| `scripts/revision.py` | 切分 → 处置 → 子句级删改 → 核验 → 证据/改动记录 |
| `scripts/run.py` | 读取材料、调用引擎、写 `/app/output/discussion.md`、`result.json` 与 `/app/work/ledger.json` |
| `scripts/selfcheck.py` | 65 条断言的合成自检（中英文、干净稿、边界保留、缺稿、v2.2 新增行为） |
| `examples/synthetic/` | 合成示例（非官方固定案例），含 `output.sample/` |

**主要步骤与判断规则**：

1. **读取**：`case.json` / `input.json`，以及 case 声明的 `materials` 与 `materials/` 下全部文件；
   按文件名和声明区分原稿、研究记录、编辑要求。
2. **句子 → 子句**：`split_sentences` 不切断小数点、缩写（`e.g.`、`et al.`）与括号；
   `split_clauses` 在顶层转折/因果连接词处切分子句，括号内连词与分隔符不触发切分；
   `since <年份>`、`because of`、`cannot help but` 作为固定结构不误切。
3. **子句路由**：每子句先匹配三类防御触发词/结构模式，再用 ground test 与科目信号标注：
   - fact / necessary_limit / negative_result / recommendation → **保留**；
   - set_up_then_deny / unfounded_doubt / empty_caveat → **删除**；
   - 触发词未命中或材料无法判定 → `unclassified`，**保守保留**。
4. **有界改稿**：
   - 纯防御句整句删除；混合句只删防御性子句，保留被保护子句；
   - 幸存子句以从属连词开头（`although`、`虽然`、`由于`）时剥掉连词，避免残句；
   - 句尾/句首纯谨慎谓语（`... should be interpreted with caution`、`... 应谨慎解读`）从不可分子句剥离，
     带统计量的事实核心保留；无动词结果短语补中性系动词（`The observed improvement was 18 m (95% CI 4 to 32)`）；
   - 仅剩接地的设计/结果状语（`Given the single-center design`、`Despite promising results across 240 slides`、
     `在单中心设计下`）提升为中性独立句，且要求内容词在记录中 overlap ≥ 0.6；未接地时原样保留并报 `partial`；
   - 纯填充子句（`It is important to note`）随防御子句一起删除；删句后悬空的句首连接词（`However,`、`然而，`）
     剥离并在 `changes` 记 `edit_transition`；
   - 具体设计限制优先于泛化退让；空泛「存在一定局限性」判定为退让；
   - 防御措辞与数字或材料内限制同处不可拆分且无法安全分离的子句时，**整句原样保留**，标 `unresolved_defensive`，
     状态降为 `partial`，原因写入 `uncertainties`。
5. **改后核验**：所有被保护子句必须在修订稿中存活；修订稿不得出现材料中不存在的数字。
6. **契约输出**：`result.json` 含全部契约字段并镜像 `output_contract`；`changes` 记录每处改动的
   `action`、`material_id`、`before`、`after`、`reason`；`evidence` 将保留主张映射到 `case.json`
   声明的材料编号；状态诚实使用 `success` / `partial` / `failed`。

**复用**：输入契约只有 `case.json + materials/`。换研究材料、换语言（中/英自动识别）、换案例都不改代码；
无研究记录时退化为仅凭原稿与编辑要求判断并在 `uncertainties` 说明。

# 好效果

**实际做过的验证**（只写做过的）：

- 合成示例 `examples/synthetic`（标注为合成示例、非官方固定案例）：
  `python3 scripts/run.py --input examples/synthetic --work /tmp/w --output /tmp/o` 退出码 0，产出
  `discussion.md` 与 `result.json`（`status.code = success`，`changes` 6 条，`evidence` 7 条）：
  - set-up-then-deny 句、空泛退让句、`It is important to note, however, ...` 句整句删除；
  - 混合句只删无据疑虑子句，保留 `Recall did not improve over the manual baseline (Δ = +0.4 percentage points, 95% CI -2.1 to +2.9)`；
  - 句尾 `... should be interpreted with caution` 被剥离，保留 `The observed precision was 91% on the held-out set of 240 slides`；
  - `Given the prospective design, ...` 提升为 `The study had a prospective design.`；
  - 非随机设计、单中心限制、future work 原样保留；无新增数字。
- `python3 scripts/selfcheck.py` → **PASS 65 checks，退出码 0**。覆盖：契约字段齐全、`status.code` 合法、
  `result.text` 与 `discussion.md` 一致、中英文三类多余措辞路由、混合句子句级删改、括号内 CI/Δ 保护、
  无杜撰数字、证据 `material_id` 合法、干净稿原样返回且 `changes = []`、可/不可分子句边界保护、
  附着剥离、状语搜救及未接地时的诚实 `partial`、填充子句丢弃、过渡修复记录、具体限制优先、缺稿仍写
  `status.code = failed` 的 `result.json`。
- 另用 `v2.0.0-证据账本/examples/example-c01` 夹具回归：`18 m (95% CI 4 to 32)`、`RR 1.02 (0.81 to 1.28)`、
  单中心限制与 future work 均保留，退出码 0。

**仍会失败或有限制**：

- 规则判「措辞归属」，不判事实真伪：它证明一句话在材料内且强度一致，不证明研究正确。
- 触发词表之外的同义改写会落入 `unclassified` 保守保留，可能漏删个别防御表达。
- 防御措辞与受保护边界融合在同一不可分子句内且无法安全分离时不拆分子句，原样保留并报 `partial`（宁留不错删）。
- 不生成更顺滑的同义改写，只做删除、连接词修整与受控的中性补全；幸存句可能仍略显生硬。
- 没有在官方固定案例 C01–C03 上运行或报分；`examples/` 是合成示例，`output.sample/` 不是正式成绩。

<!-- platform-verbatim attempt=166270 -->
```json
{
  "id": 166270,
  "status": "scored",
  "execStatus": "completed",
  "score": 66.33,
  "outcome": "partial",
  "resultsJson": {
    "harbor_errors": 0,
    "harbor_reward": 0.6633,
    "harbor_score": 66.33,
    "harbor_status": "scored",
    "score_percent": 66.33,
    "scored_by": "playground-worker/harbor-lbg",
    "trace_score": null,
    "trace_score_engine": null
  },
  "scoringDetails": {
    "gradable": true,
    "harbor_reward": 0.6633,
    "playground_score": 66.33,
    "source": "harbor_worker",
    "summary": "Received and graded in full. Solid — refine for a more complete and rigorous solution.",
    "total_score": 66.33,
    "trace_factor": 1
  },
  "scoringState": {
    "actionNeeded": false,
    "displayScore": 66.33,
    "overrideInEffect": false,
    "provisionalScore": null,
    "scoreIsFinal": true,
    "scoreMax": 100,
    "state": "final",
    "workerStatus": null,
    "zeroEvidence": {},
    "zeroReason": null
  },
  "createdAt": "2026-12-16T07:21:30+00:00",
  "updatedAt": "2026-12-16T08:29:40+00:00",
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
