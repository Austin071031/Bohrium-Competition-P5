# 变更

## 3.0.0

- 按来源子句拼装替换稿：锁定片段原样复制，重复句删除，闭合套话前缀删除，一条带数字且无否定无引文的子句可移到段首。
- 新词、丢失的数字或丢失的引文会退回原段。
- `result.json` 写出 `case_id`、`result`、`evidence`、`status`、`uncertainties` 和案例里的 `output_contract` 字段。
- Word 批注只记入 `evidence`。未编号段不改。
