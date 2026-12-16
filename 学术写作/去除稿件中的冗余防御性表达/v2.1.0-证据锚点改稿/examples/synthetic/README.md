# 合成示例 SYN-44dab433-01（非官方固定案例）

本目录是为本地端到端演示而构造的**合成示例**，不是官方 C01–C03 的输入或答案，也不是任何固定案例的预制结果。
研究主题、数据与句子均为虚构，只用于验证 `scripts/run.py` 的读入、逐子句路由、边界内删改与契约输出。

## 文件

| 文件 | 角色 |
| --- | --- |
| `case.json` | 合成输入：`case_id`、材料清单、`output_contract` |
| `materials/original.txt` | 待润色的讨论原稿（含混合句、无据疑虑、先立后否、空泛退让、必要限定、阴性结果、后续建议） |
| `materials/evidence.md` | 研究记录（设计、主要/次要终点、作者报告的限制） |
| `materials/editorial_requirements.md` | 编辑要求（要删什么、要保什么；不得新增事实） |
| `output.sample/` | 对上述合成输入真实运行得到的产物：`discussion.md`、`result.json`、`ledger.json` |

## 运行

```bash
python3 ../../scripts/run.py --input . --work /tmp/w --output /tmp/o
```

## 预期与实测

- set-up-then-deny 句（"every laboratory and on every scanner ... cannot claim general applicability"）整句删除；
- 空的 "Overall, these findings should be interpreted with caution." 整句删除；
- 混合句只删 `but ... might still overturn` 无据疑虑子句，保留
  `Recall did not improve over the manual baseline (Δ = +0.4 percentage points, 95% CI -2.1 to +2.9).`；
- `Calibration slides were not randomized across operators`（非随机设计）、`91%`、`240 slides`、
  `single-site capture over eight weeks`（作者限制）、`Future work could test ...`（后续建议）原样保留；
- 无新增数字；`result.json` 含 `case_id`、`result.text`、`evidence`、`changes`、`status`、`uncertainties`
  与 `output_contract` 全部字段，实测 `status.code = success`、`changes` 3 条、`evidence` 5 条。
