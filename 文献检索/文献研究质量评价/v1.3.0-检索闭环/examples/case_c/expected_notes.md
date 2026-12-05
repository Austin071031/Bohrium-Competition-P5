# case_c 预期（illustrative，非官方案例）

输入：声明元数据（含一处错误年份）+ 一条无 DOI 记录 + 全文。
预期：metadata_check 有 match 与 mismatch 两类，mismatch 进状态说明.conflicts 与 adjudication；
无 DOI 记录进 missing_metadata；gap_notes 有 metadata_missing；原文句子不被覆盖。
