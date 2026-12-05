# v1.2.0-结论核验

| 项 | 值 |
| --- | --- |
| 挑战 ID | challenge-ad3e9357 |
| Attempt ID | 144698 |
| 方向 | 实际效果（检索与核验内容）为主，保住使用/创新增益字段 |
| 父版本 | v1.0.0-探针（attempt 137577，终分 62.3333） |
| 代码底稿 | v1.1.0-增益补齐（attempt 141287，终分 64.3333） |
| 新增内容 | 实体解析（记录→文献→同族）、号码形态定型与全篇核心一致、同族只认共享优先权（族内边+反例审计）、状态三态+冲突+期限两条规则、权项版本/双栏/OCR 边界/claim_diff、结论层（facts/五面覆盖/A-B-C 分级/守卫）、遗漏审计 accounted、动作级 review_queue 与 efficiency、recheck.py 独立重算与 verification |
| 守成夹具退出码 | F1 minimal 0（父版本对照 0）；F2 两文本 0；F3 共享优先权 0；F4 只共享申请人/IPC 0；F5 状态三态+冲突 0；F6 期限 0；F7 WO 粘连与双栏 0；F8a 缺 case 0 / F8b 红标 0 / F8c 无命中 0 |
| 本地断言 | tests/assert_fixtures.py（本机，不进包）58 项全过；每夹具 recheck 全 PASS；两跑 documents/families/answers 逐字一致 |
| 真实著录验证 | US 8,697,359 B1（USPTO 公开著录）+ WO 2014/093622 A1（WIPO 公开著录），共享临时申请 61/736,527；本机跑通：2 文献、1 简单族、族内边带 file:line、期限 2033-10-15、recheck 17/17。来源为公开专利著录页转录，仅本机验证，不进仓库、不进包 |
| 领取 GitHub 附加分 | 否 |
| 状态 | 已出分（2026-12-05 16:38 北京时间查询，scoringState.state=final，scoreIsFinal=true，harbor_status=scored） |
| 得分 | 0 |
| 查询命令 | playground status --attempt-id 144698 --json |
| 提交包 | patent-tech-v1.2.0-arm.zip（sha256 e6b9dfad21b0e7f106769735d781606067109d15d51061ccffa0884e648806e3，316032 字节，31 文件，解包 1322675 字节）；CLI dry-run 官方打包后清洗：删 results/ 与 logs/ 镜像、替换占位 Dockerfile/requirements.txt/src/reproduce.py 与 characterization pending 项、声明 model=qwen4-max harness=deepseek-harness |
| 轨迹 | native_trace/native_trace.jsonl（本次 DSH 会话真实导出，452 步，令牌脱敏、长正文截断并带 body_truncated 标记）；--raw-messages 同一文件 |
| 配额 | contest_upload_quota：limit 5，used 3，refused false（本账号本题第 3 次上传，剩 2 次） |
| 打包闸门 | 白名单/编码审计 bad=[]；单文件最大 491070 字节 ≤500KB；总量 ≤2MB；无 pyc/__pycache__/.git/符号链接；outputs/SKILL.md 恰好一份在根；native_trace 恰好一份；无 results/、logs/、GITHUB_URL.txt、session_trace.jsonl、二进制；干净副本零参数退出 0、不写缓存；src/reproduce.py 在解包副本上复跑 recheck 17/17。文件数 31（硬上限 50 内；30 的目标因 ARM 脚手架多 1 个文件） |

## 说明

从 `v1.1.0-增益补齐` 整份复制，保留 `run.py` 的读入、pdftotext 路径、契约预填、`case_id`、退出码 0 与 `gains.py` 的调用位置、字段名；判定逻辑按第三次提交提示词第 6–12 节重写，新增 `entity.py`、`claims.py`、`answer.py`、`recheck.py`。脚本异常时仍写父版本形状、`status` 保持 `partial`、退出 0、`status_notes` 记 `gains_failed`。不发起 HTTP，不新增模型请求。frontmatter `name` 仍为 `patent-tech-literature-search`，一条命令仍为 `python3 /skills/weekly-skill/scripts/run.py`。

修复对照 v1.1.0 产物五处硬伤：重复候选（文献级去重）、假同族（族只认共享优先权）、号码类型不一致（形态判定+核心一致）、论文进状态表（只含专利）、检索式数字碎片（terms 过滤+查询侧定型）。详见 `docs/failure_notes.md`。

不写预计得分、不写增益对照分数。

## 出分结果与失败分析（ attempt 144698，终分 0）

平台返回：status=scored，resultsJson.harbor_status=scored，harbor_reward=0，harbor_errors=0，harbor_replay_executed=1，trace_factor=1，gradable=true，outcome=failed，execLog=null，changelog=null。scoringDetails.summary（原文）："Received and graded in full. The grader did not find a complete, genuinely-derived solution — have your agent work the problem through and verify its result before resubmitting."

这不是预检失败（包被完整接收并评测），是评测后 0 分。评测运行日志不对外（scoring-log 403），以下为本机可复现的缺陷排查，按证据强度排序：

1. **已证实的致命缺陷：交付断言把语料词当占位符。** `run.py` 末尾 `assert "FILL" not in text` 是全文子串检查；v1.2.0 又把 `text_full`（整篇 facsimile 文本）放进了 `result.json` 的 `records[]`。真实 USPTO 全文里出现 FULFILLING/FILLING 一类词时断言崩溃、进程退出 1（result.json 虽已写盘，但执行失败）。本机用含 "FULFILLING" 的夹具复现：v1.2.0 退出 1（AssertionError），与平台 outcome=failed 一致。v1.1.0 只交付 2000 字符摘录与短引文，暴露面小得多，这解释了为何父版本能得 64.3333 而本版 0。
2. **已证实的形状缺陷：顶层 `records` 被契约别名映射成 retrieval_results 字典。** gains 返回的 records 没有放进 extra/values，`alias_get` 沿 ALIASES 的 retrieval_results 组（含 "records"）取了字典。评审看到的 `records` 不是记录列表。
3. 以上两处均在 `v1.2.1-交付稳健` 修复并通过全部夹具（含新增 F9 词面夹具）：精确占位符值检查、交付检查非致命化（记 status_notes，退出码恒 0）、records 显式入 values、text_full 不出现在交付 records、未捕获异常兜底写诚实 partial。v1.2.1 本会话不提交（提示词规定只提交一次）。

<!-- platform-verbatim attempt=144698 -->
评语（原文）：scoringDetails.summary = "Received and graded in full. The grader did not find a complete, genuinely-derived solution — have your agent work the problem through and verify its result before resubmitting."
resultsJson：harbor_errors 0 / harbor_reward 0 / harbor_score 0 / harbor_status scored / score_percent 0 / scored_by playground-worker/harbor-lbg / trace_score null
scorecard：harbor_replay_executed 1 / harbor_reward 0 / harbor_score 0 / trace_score null
execLog：null；changelog：null；zeroReason：null；zeroEvidence：{}
<!-- /platform-verbatim attempt=144698 -->
