# v1.0.0-探针

本版是能跑通的最小骨架，不加方向检查。

- 一条命令 `scripts/run_case.py`，五段职责收在这一次运行里：分类输入材料、从已提供的出版商 XML / MathML 做有界机械抽出与符号修复、交付核验、按案例 `output_contract` 预填、写出 `/app/output/result.json`。
- 抽出带来源 ID 的结构 LaTeX、只采用原文里出现的变量定义、有推导句才记步骤、有原文数值才做四则核验。证据统一为 `file:line`。确定不了的字段写实测事实并标 `draft`，不留 FILL。
- 没有公式对象的快照报告 `insufficient_evidence` 或部分完成，不反推公式，不用 0 填空。
- `SKILL.md` 为英文；本目录 README 与本变更说明为中文。父版本：无。
