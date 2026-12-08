#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""join_companion.py —— 伴随元数据表（CSV/TSV）join。

识别伴随表：可读 csv/tsv，且满足其一：
  (a) 文件名含 元数据/metadata/伴随/companion/清单/manifest/台账/ledger；
  (b) 表头含文件名类列（文件名/file/路径/path...）且至少另有一列可映射到字段字典。
排除管理性备注表（表头含 原文件/新文件/替代/replaced 等，交给 parse_admin_notes）。
匹配方式：按文件名主干归一化（norm_key）或相对路径后缀匹配到扫描到的文件，
每行其余列经 field_aliases 映射后产出 source=companion_table 候选。
未匹配的行登记到 companion_unmatched.jsonl，不静默。

v1.3.0（P1）：--alias-pass（默认关闭；不带该参数时行为与父版逐字节相同）。
该模式只读 companion_unmatched.jsonl 里 reason=no scanned file matches 的行，按
work/facts.jsonl 的 type=alias 事实做 old↔new 传递闭包（深度≤4）后再匹配一次；
命中唯一可读文件才追加 source=companion_table 候选，并把每条
{target, mapped_to, chain, status} 写入 work/alias_bridge.jsonl。
第一遍已匹配的行一行都不重算、不覆盖；同一目标对应多个不同文件判 ambiguous，不猜。
"""
import argparse
import csv
import io
import os
import sys
from collections import defaultdict, deque

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ledger_common as lc  # noqa: E402

NAME_HINTS = ["元数据", "metadata", "伴随", "companion", "清单", "manifest",
              "台账", "ledger", "索引", "index"]
FILENAME_HEADERS = ["文件名", "文件", "file", "filename", "name", "路径", "path",
                    "relpath", "附件"]
ADMIN_HEADERS = ["原文件", "新文件", "旧文件", "替代", "replaced", "superseded",
                 "old_file", "new_file"]
ALIAS_MAX_DEPTH = 4


def detect_table(path):
    """返回 (dialect_delimiter, header, rows, encoding) 或 None。"""
    try:
        text, enc, warn = lc.read_text_head(path, limit=512 * 1024)
    except OSError:
        return None
    sample = text[:4096]
    if not sample.strip():
        return None
    delim = "\t" if sample.splitlines()[0].count("\t") > sample.splitlines()[0].count(",") else ","
    try:
        rows = list(csv.reader(io.StringIO(text), delimiter=delim))
    except csv.Error:
        return None
    rows = [r for r in rows if any(c.strip() for c in r)]
    if len(rows) < 1:
        return None
    return delim, [c.strip() for c in rows[0]], rows[1:], enc


def is_admin_table(basename, header):
    low = basename.lower() + " " + " ".join(h.lower() for h in header)
    return any(k in low for k in ADMIN_HEADERS) and not any(
        k in low for k in NAME_HINTS)


def looks_companion(basename, header):
    low = basename.lower()
    if any(k in low for k in NAME_HINTS):
        return True
    hset = {h.lower() for h in header}
    return bool(hset & {h.lower() for h in FILENAME_HEADERS}) and len(header) >= 2


def table_columns(header):
    """返回 (文件名列下标, {列下标: 字段})；与父版同一套映射规则。"""
    hlow = [h.lower() for h in header]
    fcol = None
    for cand_h in FILENAME_HEADERS:
        if cand_h.lower() in hlow:
            fcol = hlow.index(cand_h.lower())
            break
    if fcol is None:
        fcol = 0
    return fcol, hlow


def build_alias_graph(facts):
    edges = defaultdict(set)
    for fct in facts or []:
        if fct.get("type") != "alias":
            continue
        a = lc.norm_key(fct.get("old", ""))
        b = lc.norm_key(fct.get("new", ""))
        if a and b and a != b:
            edges[a].add(b)
            edges[b].add(a)
    return edges


def closure(key, edges, max_depth=ALIAS_MAX_DEPTH):
    """BFS：返回 {可达 key: 最短链}（链含起点，深度≤max_depth）。"""
    if not key:
        return {}
    seen = {key: [key]}
    q = deque([(key, 0)])
    while q:
        node, d = q.popleft()
        if d >= max_depth:
            continue
        for nxt in sorted(edges.get(node, ())):
            if nxt in seen:
                continue
            seen[nxt] = seen[node] + [nxt]
            q.append((nxt, d + 1))
    return seen


def resolve_via_alias(target, edges, by_key):
    """返回 (relpath|None, status, chain, mapped_to)。"""
    keys = closure(lc.norm_key(target), edges)
    if len(keys) <= 1:
        return None, "not_found", [], None
    hits = {}
    for k, chain in keys.items():
        for rec in by_key.get(k, []):
            hits.setdefault(rec["relpath"], chain)
    if len(hits) == 1:
        rel, chain = next(iter(hits.items()))
        return rel, "used", chain, chain[-1]
    if len(hits) > 1:
        return None, "ambiguous", [], None
    return None, "not_found", [], None


def run_alias_pass(a, files, dictionary):
    facts = list(lc.jlines(os.path.join(a.work, "facts.jsonl")) or [])
    edges = build_alias_graph(facts)
    amap = lc.alias_map(dictionary)
    by_key = defaultdict(list)
    by_rel = {}
    for r in files:
        if not r.get("readable"):
            continue
        by_rel[r["relpath"]] = r
        by_key[lc.norm_key(r["basename"])].append(r)
        by_key[lc.norm_key(r["relpath"])].append(r)

    unmatched_path = os.path.join(a.work, "companion_unmatched.jsonl")
    rows_unmatched = list(lc.jlines(unmatched_path) or [])
    targets = [u for u in rows_unmatched
               if u.get("reason") == "no scanned file matches"]

    cands, bridge = [], []
    for u in targets:
        table = u.get("table")
        ridx = u.get("row")
        target = u.get("target")
        rec = by_rel.get(table)
        if not rec or not target:
            continue
        path = rec.get("abspath") or os.path.join(a.input, rec["relpath"])
        got = detect_table(path)
        if not got:
            continue
        _delim, header, rows, enc = got
        try:
            row = rows[int(ridx) - 2]
        except (ValueError, TypeError, IndexError):
            continue
        fcol, hlow = table_columns(header)
        col_field = {}
        for i, h in enumerate(header):
            if i == fcol:
                continue
            f = amap.get(h.lower())
            if f:
                col_field[i] = f
        rel, status, chain, mapped_to = resolve_via_alias(target, edges, by_key)
        bridge.append({"target": target, "mapped_to": mapped_to,
                       "chain": chain, "status": status})
        if status != "used" or not rel:
            continue
        if rel == rec["relpath"]:
            continue
        for i, field in sorted(col_field.items()):
            if i >= len(row):
                continue
            val = row[i].strip()
            if not val:
                continue
            cands.append(lc.candidate(
                rel, field, val, "companion_table",
                "alias bridge '%s'→'%s'（admin_note type=alias 事实）; "
                "companion '%s' row %s col '%s' (encoding=%s, matched '%s')"
                % (target, mapped_to or target, rec["relpath"], ridx,
                   header[i], enc, target)))

    lc.jappend(os.path.join(a.work, "candidates.jsonl"), cands)
    lc.jappend(os.path.join(a.work, "alias_bridge.jsonl"), bridge)
    lc.log_change(a.work, "join_companion_alias_pass", "candidates.jsonl",
                  "alias closure over facts.jsonl + companion_unmatched",
                  "%d unmatched rows reprocessed, %d bridged candidates, "
                  "%d used / %d ambiguous / %d not_found"
                  % (len(targets), len(cands),
                     sum(1 for b in bridge if b["status"] == "used"),
                     sum(1 for b in bridge if b["status"] == "ambiguous"),
                     sum(1 for b in bridge if b["status"] == "not_found")))
    print("[companion:alias] unmatched=%d candidates=%d bridge=%s"
          % (len(targets), len(cands),
             {s: sum(1 for b in bridge if b["status"] == s)
              for s in ("used", "ambiguous", "not_found")}))
    return cands


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--config", required=True)
    ap.add_argument("--alias-pass", action="store_true",
                    help="P1: only reprocess unmatched rows through alias closure")
    a = ap.parse_args()

    dictionary = lc.load_dictionary(a.work, a.config)
    amap = lc.alias_map(dictionary)

    files = list(lc.jlines(os.path.join(a.work, "files.jsonl")) or [])
    if a.alias_pass:
        run_alias_pass(a, files, dictionary)
        return 0

    by_key = {}
    for r in files:
        if r.get("readable"):
            by_key.setdefault(lc.norm_key(r["basename"]), []).append(r)
            by_key.setdefault(lc.norm_key(r["relpath"]), []).append(r)

    cands, unmatched, tables = [], [], 0
    for rec in files:
        if not rec.get("readable") or rec.get("ext") not in ("csv", "tsv"):
            continue
        path = rec.get("abspath") or os.path.join(a.input, rec["relpath"])
        got = detect_table(path)
        if not got:
            continue
        delim, header, rows, enc = got
        if is_admin_table(rec["basename"], header):
            continue  # 管理备注表交给 parse_admin_notes
        if not looks_companion(rec["basename"], header):
            continue
        tables += 1
        # 找文件名类列
        hlow = [h.lower() for h in header]
        fcol = None
        for cand_h in FILENAME_HEADERS:
            if cand_h.lower() in hlow:
                fcol = hlow.index(cand_h.lower())
                break
        if fcol is None:
            fcol = 0  # 文件名提示型表默认首列
        # 其余列 -> 字段
        col_field = {}
        for i, h in enumerate(header):
            if i == fcol:
                continue
            f = amap.get(h.lower())
            if f:
                col_field[i] = f
        if not col_field:
            unmatched.append({"table": rec["relpath"], "row": "(header)",
                              "reason": "no column maps to field dictionary"})
            continue
        for ridx, row in enumerate(rows, start=2):
            if fcol >= len(row):
                continue
            target = row[fcol].strip()
            if not target:
                continue
            hits = by_key.get(lc.norm_key(target)) or []
            if not hits and "/" in target.replace("\\", "/"):
                hits = by_key.get(lc.norm_key(target.replace("\\", "/").split("/")[-1])) or []
            if not hits:
                unmatched.append({"table": rec["relpath"], "row": ridx,
                                  "target": target, "reason": "no scanned file matches"})
                continue
            for hit in hits:
                if hit["relpath"] == rec["relpath"]:
                    continue  # 表自身不注解自身
                for i, field in col_field.items():
                    if i >= len(row):
                        continue
                    val = row[i].strip()
                    if not val:
                        continue
                    cands.append(lc.candidate(
                        hit["relpath"], field, val, "companion_table",
                        "companion '%s' row %d col '%s' (encoding=%s, matched '%s')"
                        % (rec["relpath"], ridx, header[i], enc, target)))

    lc.jappend(os.path.join(a.work, "candidates.jsonl"), cands)
    lc.jappend(os.path.join(a.work, "companion_unmatched.jsonl"), unmatched)
    lc.log_change(a.work, "join_companion", "candidates.jsonl",
                  "csv/tsv header mapping + normalized-stem join",
                  "%d tables, %d candidates, %d unmatched rows"
                  % (tables, len(cands), len(unmatched)))
    print("[companion] tables=%d candidates=%d unmatched=%d" % (tables, len(cands), len(unmatched)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
