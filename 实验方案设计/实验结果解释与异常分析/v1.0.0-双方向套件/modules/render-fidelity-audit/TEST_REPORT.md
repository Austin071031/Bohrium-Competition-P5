# 本地测试报告

测试环境：macOS arm64，Python 3.12.14，Matplotlib 3.11.2。所有科学数据均为明确标注的合成或构造数据。

| 测试 | 实际结果 | 证据 |
|---|---|---|
| 合成吸光度 `run` | 退出 0；`status=complete`；19 精确、1 缺失、1 上限饱和 | `outputs/synthetic-run/positive/result.json`、`render_audit.json` |
| 合成吸光度 `verify` | 退出 0；映射重算、manifest 哈希、干净重跑文本一致 | 真实命令 stdout；`render_manifest.json` |
| 独立 final bundle | 仅使用包内 scripts 与示例 input，`run/verify=0`；七个文本产物与 expected 逐字节一致 | 真实干净目录命令；`examples/synthetic/expected/` |
| 分离式正式接口 | spec 位于 `outputs/synthetic-run/work` 而非源输入目录；显式 `--case/--spec` 的 `run/verify=0` | `positive/render_manifest.json` 与复验 stdout |
| 请求 partial 保持 | 渲染审计 `pass` 且退出 0，但 spec `requested_status=partial` 时结果保持 `partial` | `outputs/synthetic-run/requested-partial/result.json` |
| PNG 目检 | 断线、空心上三角、不同线型/marker、轴单位、图例、误差类型、注释可见 | `outputs/synthetic-run/positive/figure.png` |
| 缺失 y 单位负例 | 退出 2；`status=partial`；错误明确指出单位为空 | `outputs/synthetic-run/negative-unit/result.json` |
| 非法注释目标负例 | 退出 2；`status=partial`；源行 999 匹配数为 0 | `outputs/synthetic-run/negative-annotation/result.json` |
| TSV | `run=0`、`verify=0`，2 条源映射 | `_inbox/8354c69a-render-fidelity-audit/formats/integration-results.json` |
| JSON 数组 | `run=0`、`verify=0`，2 条源映射 | 同上 |
| XLSX ZIP/XML | `run=0`、`verify=0`，2 条源映射，含稀疏第 4 行 | 同上 |
| 映射篡改 | 修改 CSV 后 `verify=2`，检测到哈希不一致 | 同上 |

开发阶段曾实际出现注释目标字段名、过滤行包装和审计投影写入顺序问题，均以非零失败暴露；修复后重新运行成功。首次篡改测试因替换字符串未匹配而没有改变文件，测试正确判为失败；改为可复现数值序列化并重新生成后，篡改检测退出 2。上述开发失败不被计入最终通过项，但最终 trace 保留摘要。

| Playground dry-run | CLI 0.1.61 打包 19 个技能文件；zip SHA-256 已核对，outputs/results 均与技能树逐字节一致 | 实际 dry-run 与逐文件比较结果 |

未测试真实平台案例，未声明平台分数或基准增益；提交包不含凭证。正式提交与 GitHub 推送在本测试文件定稿后执行。
