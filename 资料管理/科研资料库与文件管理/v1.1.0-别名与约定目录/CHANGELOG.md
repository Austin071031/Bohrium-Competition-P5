# CHANGELOG

## v1.1.0-别名与约定目录（12 月赛第二次提交，父版 = v2.2.0-元数据正确性强化 / attempt 138898 = 第四期 108118）

只列相对父版**新写进主产物**的行为；父版 22 文件、两条命令、溯源管线结构与裁决规则一律保持。

1. **文件别名归并（行为1，缺口 B + 编排缺陷）**
   - `ledger_common.py` 新增纯函数 `resolve_alias(facts, files, name)`：先把名字按 basename/relpath 的 norm_key 命中；命不中再看 facts.jsonl 里 `type=alias` 的显式记录（“A 改名为 B”），old/new 有一边唯一落到可读文件时另一边指向该文件；一边对应多个不同 sha256 的文件返回空并带 ambiguous 说明（不猜）。新增 `unique_named_file`（供行为2 点名行 resolve）。
   - `recover.py` find_candidates 查找顺序改为 sha256 → 别名函数 → 现有文件名逻辑；别名命中时 recovery_log 记录带 `matched_by="alias"` 与带来源行（备注文件行号原文）的 `evidence`；歧义写 not_found + ambiguous 原因。
   - `build_manifest.py` 版本名 resolve 在现有两次查找失败后回退别名函数。
   - `join_companion.py` by_key 两次查找失败后回退别名函数；命中的行不再进 companion_unmatched，候选 evidence 标注 `via alias 'old' -> 'new'` 与事实来源行；歧义行以 ambiguous 原因登记 unmatched。
   - `provenance_pipeline.py` STEPS 仅把 parse_admin_notes.py 移到 join_companion.py 紧前面（别名事实在伴随表匹配开始时已就绪）。
2. **点名文件的备注只落到该文件（行为2，缺口 A）**
   - `parse_admin_notes.py`：识别点名行（“文件: 新稿.txt”等，本身不产候选）；同一份备注中点名行之后能唯一 resolve 到可读文件的“字段: 值”候选挂到该 relpath，resolve 不到保持 `file="*"`（库级默认逻辑仍在 adjudicate.py，未改）。CSV 备注有文件名列 + 可映射字段列时逐行挂到该列文件。不再把一条备注涂进整个目录。
   - 效果：provenance.jsonl 中该字段的 file 从 `*`（库级默认，涂全库）变为被点名的 relpath；无关文件该字段为 null。
3. **目录模板驱动归位（行为3，缺口 C）**
   - `build_manifest.py`：`library_path` 由固定 `library/<project|未标注项目>/<year|未知年份>/<原名>` 变为可选模板驱动。模板须整串匹配 `{字段}(/{字段})*`、字段名全在字段字典、段数 1–6；来源按序为 case.json 的 layout/directory_template/library_layout 字符串，否则 task.md 中恰好一行、去空白后整行即模板。两行都像模板或含字典外字段 → 走父版路径并在 uncertainty 写明原因（复用 finalize 已在读取的 content_unreadable 渠道登记，去重、幂等、不新增产物）。缺值：project→未标注项目、year→未知年份、其他字段→未标注+字段名。复制后重算 sha256，与源不一致才在该条目 errors 追加 hash_mismatch 并经 finalize 已有 uncertainty 渠道可见；成功条目不加新键，复制失败的 OSError 记录保持原样。

### 自查（本会话实跑，合成夹具，详见 README §7）

失败夹具四槽相对父版全部变化（recovery restored/matched_by=alias；说明.txt title 由库级涂抹变 null；旧稿.txt 不再 unmatched；新稿 library_path 变 library/Alpha/2024/实验记录/新稿.txt）；守成夹具 library_path、year、duplicates 分组与父版一致；task.md 两行模板反例走父版路径且 uncertainty 留原因；py_compile 与 preflight 退出码 0。