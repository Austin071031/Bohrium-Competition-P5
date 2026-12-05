# v1.2.0-结论核验

| 项 | 值 |
| --- | --- |
| 挑战 ID | challenge-ad3e9357 |
| Attempt ID | 待填 |
| 方向 | 实际效果（检索与核验内容）为主，保住使用/创新增益字段 |
| 父版本 | v1.0.0-探针（attempt 137577，终分 62.3333） |
| 代码底稿 | v1.1.0-增益补齐（attempt 141287，终分 64.3333） |
| 新增内容 | 实体解析（记录→文献→同族）、号码形态定型与全篇核心一致、同族只认共享优先权（族内边+反例审计）、状态三态+冲突+期限两条规则、权项版本/双栏/OCR 边界/claim_diff、结论层（facts/五面覆盖/A-B-C 分级/守卫）、遗漏审计 accounted、动作级 review_queue 与 efficiency、recheck.py 独立重算与 verification |
| 守成夹具退出码 | F1 minimal 0（父版本对照 0）；F2 两文本 0；F3 共享优先权 0；F4 只共享申请人/IPC 0；F5 状态三态+冲突 0；F6 期限 0；F7 WO 粘连与双栏 0；F8a 缺 case 0 / F8b 红标 0 / F8c 无命中 0 |
| 本地断言 | tests/assert_fixtures.py（本机，不进包）58 项全过；每夹具 recheck 全 PASS；两跑 documents/families/answers 逐字一致 |
| 真实著录验证 | US 8,697,359 B1（USPTO 公开著录）+ WO 2014/093622 A1（WIPO 公开著录），共享临时申请 61/736,527；本机跑通：2 文献、1 简单族、族内边带 file:line、期限 2033-10-15、recheck 17/17。来源为公开专利著录页转录，仅本机验证，不进仓库、不进包 |
| 领取 GitHub 附加分 | 否 |
| 状态 | 待提交 |
| 得分 | 待填 |
| 查询命令 | playground status --attempt-id <ID> --json |

## 说明

从 `v1.1.0-增益补齐` 整份复制，保留 `run.py` 的读入、pdftotext 路径、契约预填、`case_id`、退出码 0 与 `gains.py` 的调用位置、字段名；判定逻辑按第三次提交提示词第 6–12 节重写，新增 `entity.py`、`claims.py`、`answer.py`、`recheck.py`。脚本异常时仍写父版本形状、`status` 保持 `partial`、退出 0、`status_notes` 记 `gains_failed`。不发起 HTTP，不新增模型请求。frontmatter `name` 仍为 `patent-tech-literature-search`，一条命令仍为 `python3 /skills/weekly-skill/scripts/run.py`。

修复对照 v1.1.0 产物五处硬伤：重复候选（文献级去重）、假同族（族只认共享优先权）、号码类型不一致（形态判定+核心一致）、论文进状态表（只含专利）、检索式数字碎片（terms 过滤+查询侧定型）。详见 `docs/failure_notes.md`。

不写预计得分、不写增益对照分数。
