#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""parse_admin_notes.py —— 管理性版本备注（CSV/md/txt）解析器。

识别：文件名含 备注/版本/说明/notes/admin/changelog/更名/替代/作废，
或正文含 替代/已被/改名/作废/replaced/superseded/renamed。
产出两类事实写入 work/facts.jsonl：
  - superseded_by：A 已被 B 替代 / B 替代了 A / A replaced by B / CSV 原文件-新文件 行
  - alias：A 改名为 B / A renamed to B
同时把备注中的“字段: 值”行解析为 source=admin_note 的字段候选（最高优先级）。

v1.3.0（P2）：备注作用域。解析“字段: 值”时，先把备注文件名主干剥掉
备注/说明/版本/notes/note/admin/changelog/更名/改名/替代/作废/readme 这些词，
再在 files.jsonl 里按 lc.norm_key 找同主干可读文件；命中恰好一个时，额外产出一条
file=<该 relpath> 的 admin_note 候选，同时保留原来的 "*" 候选；命中 0 个或多个时
只产出 "*"，与父版逐字节一致。
"""
import argparse
import csv
import io
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ledger_common as lc  # noqa: E402

NOTE_NAME_HINTS = ["备注", "版本", "说明", "notes", "note", "admin", "changelog",
                   "更名", "改名", "替代", "作废", "readme"]
NOTE_TEXT_HINTS = ["替代", "已被", "改名", "更名", "作废", "replaced", "superseded",
                   "renamed", "deprecated"]

# P2：备注文件名里可剥掉的作用域提示词（长词先剥，避免 "notes" 被 "note" 截断）
SCOPE_HINTS = ["changelog", "替代", "备注", "说明", "版本", "更名", "改名", "作废",
               "notes", "note", "admin", "readme"]

# 文本行模式：尽量宽松，token 允许中文/特殊字符文件名
LINE_PATTERNS = [
    ("superseded_by", re.compile(
        r"[「\"'`]?([^「」\"'`\s，。；;:：]+?)[」\"'`]?\s*已被\s*[「\"'`]?([^「」\"'`\s，。；;]+?)[」\"'`]?\s*替代")),
    ("superseded_by", re.compile(
        r"[「\"'`]?([^「」\"'`\s，。；;:：]+?)[」\"'`]?\s*替代了?\s*[「\"'`]?([^「」\"'`\s，。；;]+?)[」\"'`]?",
        0), "reverse"),  # new 替代 old
    ("superseded_by", re.compile(
        r"([^\s,;]+?)\s+(?:is\s+)?(?:replaced|superseded)\s+by\s+([^\s,;]+)", re.IGNORECASE)),
    ("superseded_by", re.compile(
        r"([^\s,;]+?)\s+(?:replaces|supersedes)\s+([^\s,;]+)", re.IGNORECASE), "reverse"),
    ("alias", re.compile(
        r"[「\"'`]?([^「」\"'`\s，。；;:：]+?)[」\"'`]?\s*(?:改名|更名)为?\s*[「\"'`]?([^「」\"'`\s，。；;]+?)[」\"'`]?$")),
    ("alias", re.compile(
        r"([^\s,;]+?)\s+renamed\s+to\s+([^\s,;]+)", re.IGNORECASE)),
]

FIELD_LINE = re.compile(r"^\s*([一-龥A-Za-z_]{1,12})\s*[:：]\s*(.{1,120}?)\s*$")


def clean(tok):
    return tok.strip().strip("「」\"'`（）()，。；;:：、")


def parse_text_lines(text, origin, facts, cands, amap, known_fields, scope_origin=None):
    """cands 收 (field, value, evidence, scope_origin)。scope_origin 为真实备注文件 relpath。"""
    scope_origin = scope_origin or origin
    for ln, line in enumerate(text.splitlines(), start=1):
        s = line.strip()
        if not s or s.startswith(("#", "//")):
            continue
        for pat in LINE_PATTERNS:
            kind, rx = pat[0], pat[1]
            reverse = len(pat) > 2 and pat[2] == "reverse"
            m = rx.search(s)
            if not m:
                continue
            a_, b_ = clean(m.group(1)), clean(m.group(2))
            if not a_ or not b_ or a_ == b_:
                continue
            old, new = (b_, a_) if reverse else (a_, b_)
            facts.append({
                "type": kind, "old": old, "new": new,
                "source": "admin_note",
                "evidence": "%s line %d: '%s'" % (origin, ln, s[:120]),
                "ts": lc.now_iso(),
            })
            break
        else:
            m = FIELD_LINE.match(s)
            if m:
                f = amap.get(m.group(1).lower())
                if f and (not known_fields or f in known_fields):
                    cands.append((f, m.group(2).strip(),
                                  "%s line %d: '%s'" % (origin, ln, s[:120]),
                                  scope_origin))


def parse_csv_rows(text, origin, facts, cands, amap, known_fields):
    try:
        rows = list(csv.reader(io.StringIO(text)))
    except csv.Error:
        return
    rows = [r for r in rows if any(c.strip() for c in r)]
    if not rows:
        return
    header = [h.strip().lower() for h in rows[0]]
    old_i = new_i = None
    for i, h in enumerate(header):
        if h in ("原文件", "旧文件", "old_file", "old", "被替代文件"):
            old_i = i
        if h in ("新文件", "替代文件", "new_file", "new", "replacement"):
            new_i = i
    if old_i is not None and new_i is not None:
        for ridx, row in enumerate(rows[1:], start=2):
            if max(old_i, new_i) >= len(row):
                continue
            old, new = clean(row[old_i]), clean(row[new_i])
            if old and new and old != new:
                facts.append({
                    "type": "superseded_by", "old": old, "new": new,
                    "source": "admin_note",
                    "evidence": "%s csv row %d (%s -> %s)" % (origin, ridx, old, new),
                    "ts": lc.now_iso(),
                })
        return
    # 无明确新旧列：退回逐行文本模式
    for ridx, row in enumerate(rows, start=1):
        parse_text_lines(", ".join(row), "%s csv row %d" % (origin, ridx),
                         facts, cands, amap, known_fields, scope_origin=origin)


def scope_key(origin):
    """备注文件名主干剥掉作用域提示词后的 norm_key；无提示词时与父版同主干。"""
    stem = lc.stem_of(os.path.basename(str(origin)))
    for h in SCOPE_HINTS:
        stem = re.sub(re.escape(h), "", stem, flags=re.IGNORECASE)
    return lc.norm_key(stem)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--config", required=True)
    a = ap.parse_args()

    dictionary = lc.load_dictionary(a.work, a.config)
    amap = lc.alias_map(dictionary)
    known_fields = set((dictionary.get("fields") or {}).keys())

    files = list(lc.jlines(os.path.join(a.work, "files.jsonl")) or [])
    by_key = {}
    for r in files:
        if r.get("readable"):
            by_key.setdefault(lc.norm_key(r["basename"]), []).append(r)

    facts, raw_cands, notes_found = [], [], 0
    for rec in files:
        if not rec.get("readable") or rec.get("ext") not in ("csv", "md", "txt", "tsv", ""):
            continue
        path = rec.get("abspath") or os.path.join(a.input, rec["relpath"])
        try:
            text, enc, warn = lc.read_text_head(path, limit=512 * 1024)
        except OSError:
            continue
        name_hit = any(k in rec["basename"].lower() for k in NOTE_NAME_HINTS)
        text_hit = any(k in text for k in NOTE_TEXT_HINTS)
        if not (name_hit or text_hit):
            continue
        notes_found += 1
        if rec.get("ext") in ("csv", "tsv"):
            parse_csv_rows(text, rec["relpath"], facts, raw_cands, amap, known_fields)
            if rec.get("ext") == "tsv":
                parse_text_lines(text.replace("\t", ", "), rec["relpath"],
                                 facts, raw_cands, amap, known_fields,
                                 scope_origin=rec["relpath"])
        else:
            parse_text_lines(text, rec["relpath"], facts, raw_cands, amap, known_fields,
                             scope_origin=rec["relpath"])

    # 备注中的“字段: 值”候选：先按父版挂全局 "*"（顺序不变，保证无作用域命中时逐字节一致）；
    # 再对“备注主干 -> 恰好一个可读同主干文件”的条目追加 file 级候选（P2）。
    cands = []
    for field, val, ev, _scope in raw_cands:
        cands.append(lc.candidate("*", field, val, "admin_note", ev))
    for field, val, ev, scope_origin in raw_cands:
        key = scope_key(scope_origin)
        if not key:
            continue
        hits = [r for r in by_key.get(key, [])
                if r.get("relpath") != scope_origin]
        if len(hits) == 1:
            cands.append(lc.candidate(hits[0]["relpath"], field, val,
                                      "admin_note", ev))

    # 事实去重
    seen, uniq = set(), []
    for f in facts:
        k = (f["type"], lc.norm_key(f["old"]), lc.norm_key(f["new"]))
        if k not in seen:
            seen.add(k)
            uniq.append(f)

    lc.jappend(os.path.join(a.work, "facts.jsonl"), uniq)
    lc.jappend(os.path.join(a.work, "candidates.jsonl"), cands)
    lc.log_change(a.work, "parse_admin_notes", "facts.jsonl",
                  "line patterns + csv old/new columns + note scope (P2)",
                  "%d note files, %d facts, %d admin-note field candidates"
                  % (notes_found, len(uniq), len(cands)))
    print("[admin_notes] files=%d facts=%d candidates=%d" % (notes_found, len(uniq), len(cands)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
