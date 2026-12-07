#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""parse_admin_notes.py —— 管理性版本备注（CSV/md/txt）解析器。

识别：文件名含 备注/版本/说明/notes/admin/changelog/更名/替代/作废，
或正文含 替代/已被/改名/作废/replaced/superseded/renamed。
产出两类事实写入 work/facts.jsonl：
  - superseded_by：A 已被 B 替代 / B 替代了 A / A replaced by B / CSV 原文件-新文件 行
  - alias：A 改名为 B / A renamed to B
同时把备注中的“字段: 值”行解析为 source=admin_note 的字段候选（最高优先级）。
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

# 点名行：注明本条备注针对哪个文件（如「文件: 新稿.txt」），本身不产候选，
# 但后续“字段: 值”行挂到该文件而不是涂全库（行为2，v1.1.0）
NAMED_LINE = re.compile(r"^\s*(?:文件名|文件|file|filename|path|路径)\s*[:：]\s*(.{1,120}?)\s*$",
                        re.IGNORECASE)


def clean(tok):
    return tok.strip().strip("「」\"'`（）()，。；;:：、")


def parse_text_lines(text, origin, facts, cands, amap, known_fields, files=None):
    named = None  # 当前被点名的文件 relpath；点名行之前出现的字段行仍走库级 "*"
    for ln, line in enumerate(text.splitlines(), start=1):
        s = line.strip()
        if not s or s.startswith(("#", "//")):
            continue
        nm = NAMED_LINE.match(s)
        if nm:
            # 点名行本身不产候选；能唯一 resolve 到可读文件才记录
            named = lc.unique_named_file(files or [], clean(nm.group(1)))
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
                                  named))


def parse_csv_rows(text, origin, facts, cands, amap, known_fields, files=None):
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
    # 文件名列 + 可映射字段列：该行字段挂到该文件（行为2），不挂 "*"
    fcol = None
    for cand_h in ("文件名", "文件", "file", "filename", "name", "路径", "path"):
        if cand_h in header:
            fcol = header.index(cand_h)
            break
    col_field = {}
    if fcol is not None:
        for i, h in enumerate(header):
            if i == fcol:
                continue
            f = amap.get(h)
            if f:
                col_field[i] = f
    if fcol is not None and col_field:
        for ridx, row in enumerate(rows[1:], start=2):
            if fcol >= len(row):
                continue
            target = clean(row[fcol])
            if not target:
                continue
            named = lc.unique_named_file(files or [], target)
            for i, field in col_field.items():
                if i >= len(row):
                    continue
                val = row[i].strip()
                if not val:
                    continue
                cands.append((field, val,
                              "%s csv row %d col '%s' (named file: %s)"
                              % (origin, ridx, header[i], target),
                              named))
        return
    # 无明确新旧列：退回逐行文本模式
    for ridx, row in enumerate(rows, start=1):
        parse_text_lines(", ".join(row), "%s csv row %d" % (origin, ridx),
                         facts, cands, amap, known_fields, files)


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
            parse_csv_rows(text, rec["relpath"], facts, raw_cands, amap,
                           known_fields, files)
            if rec.get("ext") == "tsv":
                parse_text_lines(text.replace("\t", ", "), rec["relpath"],
                                 facts, raw_cands, amap, known_fields, files)
        else:
            parse_text_lines(text, rec["relpath"], facts, raw_cands, amap,
                             known_fields, files)

    # “字段: 值”候选：备注点名了文件且能唯一 resolve 时挂到该文件，
    # 否则保持库级默认（file="*"，由 adjudicate 在无候选时补用、置信度 ×0.9）。
    cands = []
    for field, val, ev, named in raw_cands:
        cands.append(lc.candidate(named, field, val, "admin_note", ev)
                     if named else lc.candidate("*", field, val, "admin_note", ev))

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
                  "line patterns + csv old/new columns",
                  "%d note files, %d facts, %d admin-note field candidates"
                  % (notes_found, len(uniq), len(cands)))
    print("[admin_notes] files=%d facts=%d candidates=%d" % (notes_found, len(uniq), len(cands)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
