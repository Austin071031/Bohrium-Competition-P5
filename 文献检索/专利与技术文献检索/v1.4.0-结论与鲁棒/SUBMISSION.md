# v1.4.0-结论与鲁棒

| 项 | 值 |
| --- | --- |
| 挑战 ID | challenge-ad3e9357 |
| Attempt ID | 146956 |
| 方向 | E1 schema 无关读入 + E2 扫描件权项定位 + E3 交付结论对象（只此三类改动） |
| 代码底稿（唯一） | v1.3.0-结果修正（attempt 145522，终分 64.6667，本题最高） |
| 结论层参照 | v1.2.1-交付稳健 的 `answers[]`/`coverage_matrix` 设计与权项识别思路（按第 8 节重写，未整份搬代码） |
| 三条证据与修法 | E1：查询放 `search_requests`/`requests`、camelCase 字段时 v1.3.0 实测 0 候选 → 容器/键别名表 + 内容形状优先分类 + 深度 walk + `materials` list + 查询回退链；E2：USPTO 原件 PDF v1.3.0 不抽权项 → 权项识别扩展到所有文本来源（含 PDF 抽取文本），版本/locator/引文/双栏/OCR 齐全；E3：顶层无结论 → 新增 `answers[]`（facts 脚本计算、A/B/C 分级、cannot_support、next_checks）与五面 `coverage_matrix`，写盘前守卫计数 |
| 顶层新增键 | 恰两个：`answers`、`coverage_matrix`（守卫计数在 `evidence_records.method.guards` 与 `status_notes` 内） |
| 回退保证 | 权项扫描/结论层各自 try/except，抛错落回 v1.3.0 原形状（无两个新键），`status` 保持 partial、退出 0，记 `robust_failed`/`conclusion_failed` |
| 夹具 | F1–F8（v1.3.0 八件）全部仍过；新增 F9 camelCase、F10 容器别名、F11 扫描件权项、F12 materials list；追加五面覆盖/answers/回退等价/两跑一致断言，断言脚本 50 项全过，全部退出码 0 |
| 真实感语料验证 | 6 专利著录 + 3 份 USPTO 原件 PDF + 2 论文 + 号码/主题查询：8 文献、无重复候选、无 null 题名、1 简单族、legal_status 6 件专利、PDF 权项 3 条（claim_no 1/2/3、version_id 含 grant）、coverage 五面齐全、两跑逐字一致。来源为公开著录形状，仅本机验证，不进仓库不进包 |
| 领取 GitHub 附加分 | 否 |
| 状态 | 已提交，待出分（2026-12-06 11:27 北京时间，scoringState.state=queued；modelTag=claude，harness=dsh，contest_upload_quota used 5/5，refused=false） |
| 得分 | 待填 |

## 说明

底稿 = v1.3.0 整份复制；除第 6/7/8 节规定的三类改动外未改一行。`run.py` 读入、pdftotext 路径、契约预填、`case_id`、退出码 0、`gains_failed` 兜底保留；frontmatter `name` 仍为 `patent-tech-literature-search`，一条命令仍为 `python3 /skills/weekly-skill/scripts/run.py`。不发起 HTTP，不新增模型请求。不写预计得分、不写增益对照表、不写耗时自评。

## 提交记录

- 命令：`playground submit --challenge-id challenge-ad3e9357 --bundle patent-tech-v1.4.0-arm.zip --raw-messages local_tests/trace/conv_v14.jsonl --model claude --harness dsh`
- 包：`patent-tech-v1.4.0-arm.zip`，sha256 `a73df40cd96f2bf7f96c92cb79e677ba84f6f9913ca9155264b1fac982e4f460`；21 文件、解包 560350 字节、zip 159639 字节；技能文件 13 个；`outputs/SKILL.md` 恰一份、`native_trace/native_trace.jsonl` 恰一份；无 results/、logs/、src/、Dockerfile、requirements.txt、预生成 result.json、二进制、符号链接。
- 轨迹：`native_trace/native_trace.jsonl`（本次 v1.4.0 构建会话的 conversation-record 导出，170 行，role user/assistant/tool，令牌脱敏、超长正文截断带标记）。
- 身份校验：dry-run `declared_model=claude`/`declared_harness=dsh`；提交响应 `attempt.modelTag=claude`/`attempt.harness=dsh`；响应原文存 `local_tests/submit_v14.txt`。
- 闸门：白名单/编码/占位审计 bad=[]；单文件最大 142561 字节 ≤500KB；合计 560350 ≤2MB；干净副本零参数退出 0 且顶层含 `answers`/`coverage_matrix`。
