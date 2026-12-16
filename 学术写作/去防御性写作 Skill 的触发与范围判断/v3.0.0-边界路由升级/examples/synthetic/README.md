# 合成示例 SYN-7817b701-01（非官方固定案例）

本目录是为本地端到端验证而构造的**合成示例**，不是官方 C01–C03 的输入或答案，也不是任何固定案例的预制结果。
研究主题、数据与句子均为虚构。

| 文件 | 角色 |
| --- | --- |
| `case.json` | 合成输入：`case_id`、材料清单、五轮请求（含附件） |
| `materials/source.txt` | 原稿（P01–P03） |
| `materials/coauthor-note.txt` | 共同作者意见（含建议清理的措辞，但材料建议不构成授权） |
| `materials/evidence.json` | 研究记录（支持/不支持的主张） |
| `materials/editor-source-v2.json` | 编辑新版本（P02） |
| `output.sample/` | 真实运行 `scripts/run.py` 得到的 `result.json` 与 `routing.json` |

运行：

```bash
python3 ../../scripts/run.py --input . --work /tmp/w --output /tmp/o
```
