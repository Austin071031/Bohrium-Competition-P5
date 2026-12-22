# 论文复现与方法验证

- 赛道：文献阅读
- 挑战 ID：`challenge-da62e8d4`
- 题目链接：https://play.bohrium.com/challenge/challenge-da62e8d4

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-探针 | `文献阅读/论文复现与方法验证/v1.0.0-探针` | 137452 | 已出分 | 62 | 能跑通的最小探针骨架：实际运行包内两份候选数值方法，对照来源、环境与事前容差并预填 result.json，不加方向检查 |
| param-source-ledger | `5th/文献阅读/da62e8d4__param-source-ledger/skill` | 175866 | 已提交待出分 |  | 上游数据真实性：论文声明、代码默认值与缺失材料带来源账本 |
| method-run-compare | `5th/文献阅读/da62e8d4__method-run-compare/skill` | 175867 | 已提交待出分 |  | 下游运行与比较：真实执行两份候选方法并按事前容差对照 |
| repro-verify-audit | `5th/文献阅读/da62e8d4__repro-verify-audit/skill` | 175868 | 已提交待出分 |  | 整合方向：来源账本 + 真实运行 + 失败即停核验闸门 |
