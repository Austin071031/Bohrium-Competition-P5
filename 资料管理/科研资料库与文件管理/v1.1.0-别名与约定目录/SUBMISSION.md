# v1.1.0-别名与约定目录 提交记录

| 项目 | 内容 |
| --- | --- |
| 挑战 ID | challenge-2bfd9194 |
| Attempt ID | 145575 |
| 状态 | 已出分 |
| 得分 | 0 |
| 方向 | 别名归并与约定目录 |
| 父版本 | 138898（= 第四期 108118，v2.2.0-元数据正确性强化，终分 68.6667） |
| 源提交 | b84a2045ff0df6b8bb62feae78fc7c929c6e5890（科研资料库与文件管理/v2.2.0-元数据正确性强化） |
| 本地检查 | `python3 -m py_compile scripts/*.py` 退出码 0；`python3 scripts/preflight_check.py --output /tmp/library-preflight.json` 退出码 0 |
| bundle sha256 | eeb3841c572b84559e99aa16f645ffeb844f2c50bd24bcc3fe1ce05392ec2bc8（35 条目 / 181646 字节，清洗后） |
| native_trace sha256 | ba992a1ea88a793ce08d3c2a663b00cfe1ab66c2bca1ac7dee0d045ccbfd1ee6 |
| 提交时间 | 2026-12-05T11:59:07Z（北京时间 19:59:07） |
| 查询命令 | `playground status --attempt-id 145575 --json`（2026-12-07 10:50 北京时间） |
| 出分时间 | 2026-12-05T12:29:30Z（北京时间 2026-12-05 20:29:30），提交后约 30 分钟 |

## 覆盖表（行 = 本期 content 原句）

| content 原句（评分点） | 分值 | 覆盖 |
| --- | --- | --- |
| 实际效果：任务完成度 —— 管线真的复制进 library/，写出清单、版本和出处，不是只给建议；step0 就写 status=partial 的 result.json | 15 | 保持 |
| 实际效果：结果正确性 —— 文件与源文件按 sha256 对应；元数据来自裁决而不是猜测；重复按内容哈希；版本按 superseded_by 优先 | 15 | 保持 + 本份修缺口 A：点名文件的备注不再涂库，减少假字段（provenance 的 file 由 `*` 变被点名 relpath） |
| 实际效果：结果完整性 —— 不可读、无权限、坏 zip/tar、空目录、PDF 无文本层都登记，不静默跳过、不编造 | 5 | 保持 |
| 实际效果：结果可核验性 —— manifest、provenance.jsonl、duplicates.json、versions.json、change_records 能让别人复跑 | 5 | 保持 |
| 使用增益：质量增益 —— 别名能对上文件；点名了文件的备注不再涂到所有文件上；题目写明的目录模板决定 library 相对路径（改变 recovery_log 与 provenance 的 file、manifest 的 library_path） | 15 | 本份 |
| 使用增益：效率增益 —— 仍是两条命令；新行为在 provenance_pipeline.py 现有步骤内完成，不增加模型逐文件整理的步骤 | 5 | 本份 |
| 使用增益：增益可验证性 —— 证据就是哈希、出处、recovery_log、versions.json；不写 gain_report、不写前后耗时、不写自评分数 | 5 | 本份 |
| 创新增益：新增能力 —— 内容哈希去重、批量字段映射父版已有；目录模板驱动归位是题面点名的示例能力，父版没有 | 5 | 本份 |
| 创新增益：方法改进 —— 三件行为如何落到字段上（matched_by/evidence、点名 file、library_path） | 5 | 本份 |
| 创新增益：创新证据 —— 用夹具和隐藏案例上的主产物差异证明，不是一段自我评价 | 5 | 平台对照，不新做文件 |
| 可靠体验 —— 无权限、坏压缩包、空目录、重名 __N、元数据缺失 null、单条失败记账不崩溃、干净工作目录重复运行一致；本份仅在复制后哈希不符时多记一条 hash_mismatch，不新增产物、不改成功条目 | 10 | 保持 |
| 生态贡献 —— 字段字典、最小示例、边界说明；edge_cases.md 只加两小节短说明 | 10 | 保持 |
| GitHub 公开链接附加分（最高 +5，单独计） | 5 | 不领（本期不交 GITHUB_URL.txt，仓库保持私有） |

## 失败夹具四个槽的前后值（本份 vs 父版，合成示例）

夹具内容：新稿.txt（含「样品温度 25 C」）、内容相同副本、说明.txt（无标题候选）、文本两版、备注（旧稿.txt 改名为 新稿.txt／旧稿.txt 已被 新稿.txt 替代／文件: 新稿.txt／title: 热稳定性／year: 2024／project: Alpha／doc_type: 实验记录）、伴随表 元数据.csv（旧稿.txt 行）、空目录、截断坏 zip；case.json 含 searches=样品温度、recovery=旧稿.txt、layout={project}/{year}/{doc_type}。

| 槽 | 父版 | 本份 |
| --- | --- | --- |
| recovery_log.jsonl action / matched_by / sha256 | not_found | restored / matched_by=alias / sha256_actual==sha256_expected，evidence 带来源行「备注.txt line 1: '旧稿.txt 改名为 新稿.txt'」 |
| 说明.txt 的 title | 热稳定性（admin 备注涂全库） | null（无候选，字段未涂到未点名文件） |
| 旧稿.txt 是否还在 companion_unmatched | 在（no scanned file matches） | 不在（join 经别名命中 新稿.txt，候选 evidence 标注 via alias） |
| 新稿.txt 的 library_path（manifest） | library/Alpha/2024/新稿.txt | library/Alpha/2024/实验记录/新稿.txt（doc_type 按备注） |

四个槽相对父版全部发生变化；另附带：本份新稿.txt title=热稳定性（admin_note 命中点名文件）、说明.txt 不再收到 year/project/doc_type 的库级涂抹。

## 守成夹具（与父版一致性）

同字节文件，备注只有「year: 2020」，case.json 无 layout/recovery/旧名，task.md 无模板行：library_path 逐项、库级 year 值、duplicates 分组与父版一致（差异 0）。反例：task.md 放两行模板 → 本份走父版路径（library_path 差异 0），result.json.uncertainty 留有原因（template_not_adopted）。两次干净运行幂等一致。

- 解决的科研问题是把混着改名、别名和管理备注的资料落成带哈希、字段出处和约定目录的库。
- 怎么运行是先 `finalize.py --partial`，再 `provenance_pipeline.py`。
- 输入是 `/input/case.json`、`task.md` 和资料文件。
- 输出是 `/app/output` 的 `result.json`、`library/`、manifest、`provenance.jsonl` 和 `recovery_log`。
- 相对手工完成，少做的一步是凭别名找回文件、把备注填到被点名的那一份、并按题目给出的目录模板归位。

<!-- platform-verbatim attempt=145575 -->
```json
{
  "id": 145575,
  "status": "scored",
  "score": 0,
  "execLog": null,
  "resultsJson": {
    "harbor_errors": 0,
    "harbor_reward": 0,
    "harbor_score": 0,
    "harbor_status": "scored",
    "score_percent": 0,
    "scored_by": "playground-worker/harbor-lbg",
    "trace_score": null,
    "trace_score_engine": null
  },
  "scoringDetails": {
    "gradable": true,
    "harbor_reward": 0,
    "playground_score": 0,
    "source": "harbor_worker",
    "summary": "Received and graded in full. The grader did not find a complete, genuinely-derived solution — have your agent work the problem through and verify its result before resubmitting.",
    "total_score": 0,
    "trace_factor": 1
  },
  "scoringState": {
    "actionNeeded": false,
    "displayScore": 0,
    "overrideInEffect": false,
    "provisionalScore": null,
    "scoreIsFinal": true,
    "scoreMax": 100,
    "state": "final",
    "workerStatus": null,
    "zeroEvidence": {},
    "zeroReason": null
  },
  "createdAt": "2026-12-05T11:59:07+00:00",
  "updatedAt": "2026-12-05T12:29:30+00:00",
  "bundlePath": null
}
```
<!-- /platform-verbatim -->
