#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""export_evidence.py —— 证据产物投影（v1.3.0 P4）。

只把 work/ 里已有的证据投影到 /app/output，不改主产物、不读网络、只用标准库。
产物：
  index.json        由 work/search_index.json 转存（缺失时先跑 qa_cite.py --index-only 建索引）
  conflicts.json    provenance 里 conflicts 非空的条目（胜者 + 落选来源/证据）
  permissions.json  readable=false / PermissionError / symlink 记录
  skipped.json      坏压缩包、空目录、content_unreadable、companion_unmatched、
                    压缩包被截断/跳过的条目、alias_bridge 的 ambiguous|not_found
  change_log.jsonl  work/change_log.jsonl 副本
  summary.json      文档数、可读/不可读、重复组、版本边、字段填充率、检索/恢复计数、契约履约 n/m
单文件写失败只记 stderr 并继续；退出码恒 0。
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ledger_common as lc  # noqa: E402


def _jlines(path):
    return list(lc.jlines(path) or [])


def _write_json(path, obj):
    try:
        lc.jwrite(path, obj)
        return True
    except Exception as e:  # 单文件失败不拖垮
        sys.stderr.write("[export_evidence] write %s failed: %s\n" % (path, e))
        return False


def build_index(a):
    src = os.path.join(a.work, "search_index.json")
    if not os.path.exists(src):
        try:
            subprocess.run([sys.executable, os.path.join(HERE, "qa_cite.py"),
                            "--input", a.input, "--work", a.work,
                            "--output", a.output, "--config", a.config,
                            "--index-only"],
                           capture_output=True, text=True, timeout=120)
        except Exception as e:
            sys.stderr.write("[export_evidence] qa_cite --index-only failed: %s\n" % e)
    raw = lc.jread(src, default={}) or {}
    docs = raw.get("docs") or {}
    obj = {
        "generated_at": lc.now_iso(),
        "method": "inverted index over library/ text files (latin words + CJK bigrams, unigram fallback)",
        "built_from": "library/ text files, first 1MB per file",
        "doc_count": len(docs),
        "docs": docs,
        "postings": raw.get("postings") or {},
        "tokenizer": raw.get("tokenizer"),
    }
    _write_json(os.path.join(a.output, "index.json"), obj)
    return len(docs)


def build_conflicts(a):
    rows = _jlines(os.path.join(a.work, "provenance.jsonl"))
    if not rows:
        rows = _jlines(os.path.join(a.output, "provenance.jsonl"))
    entries = []
    for r in rows:
        cf = r.get("conflicts") or []
        if not cf:
            continue
        entries.append({
            "file": r.get("file"), "field": r.get("field"),
            "winner": {"value": r.get("value"), "source": r.get("source"),
                       "evidence": r.get("evidence"),
                       "confidence": r.get("confidence")},
            "losers": cf,
            "rule": r.get("rule"),
        })
    _write_json(os.path.join(a.output, "conflicts.json"), {
        "generated_at": lc.now_iso(),
        "n_conflicts": len(entries),
        "entries": entries,
    })
    return len(entries)


def build_permissions(a):
    entries = []
    for r in _jlines(os.path.join(a.work, "files.jsonl")):
        errs = r.get("errors") or []
        reasons = []
        if not r.get("readable"):
            reasons.append("unreadable")
        if any("PermissionError" in str(e) or "无权限" in str(e) for e in errs):
            reasons.append("permission_denied")
        if any("symlink" in str(e) for e in errs):
            reasons.append("symlink")
        if reasons:
            entries.append({"file": r.get("relpath"), "reasons": reasons,
                            "errors": errs, "size": r.get("size"),
                            "sha256": r.get("sha256")})
    _write_json(os.path.join(a.output, "permissions.json"), {
        "generated_at": lc.now_iso(),
        "n_entries": len(entries),
        "entries": entries,
    })
    return len(entries)


def build_skipped(a):
    entries = []
    scan = lc.jread(os.path.join(a.work, "scan_summary.json"), default={}) or {}
    for ev in scan.get("archives") or []:
        if ev.get("status") != "ok":
            entries.append({"kind": "archive_unreadable", "object": ev.get("archive"),
                            "reason": "; ".join(ev.get("errors") or [])})
        for err in ev.get("errors") or []:
            if "skip oversized" in str(err) or "member" in str(err):
                entries.append({"kind": "archive_member_skipped",
                                "object": ev.get("archive"), "reason": str(err)})
    for d in scan.get("empty_dirs") or []:
        entries.append({"kind": "empty_dir", "object": d,
                        "reason": "空目录，已登记，无元数据可抽取"})
    for r in _jlines(os.path.join(a.work, "content_unreadable.jsonl")):
        entries.append({"kind": "content_unreadable", "object": r.get("file"),
                        "reason": "%s: %s" % (r.get("status"), r.get("reason"))})
    for r in _jlines(os.path.join(a.work, "companion_unmatched.jsonl")):
        entries.append({"kind": "companion_unmatched",
                        "object": "%s row %s (%s)" % (r.get("table"), r.get("row"),
                                                      r.get("target", "")),
                        "reason": r.get("reason")})
    for b in _jlines(os.path.join(a.work, "alias_bridge.jsonl")):
        if b.get("status") in ("ambiguous", "not_found"):
            entries.append({"kind": "alias_%s" % b.get("status"),
                            "object": b.get("target"),
                            "reason": "alias bridge %s" % b.get("status")})
    _write_json(os.path.join(a.output, "skipped.json"), {
        "generated_at": lc.now_iso(),
        "n_entries": len(entries),
        "entries": entries,
    })
    return len(entries)


def build_change_log(a):
    src = os.path.join(a.work, "change_log.jsonl")
    dst = os.path.join(a.output, "change_log.jsonl")
    try:
        data = b""
        if os.path.exists(src):
            with open(src, "rb") as f:
                data = f.read()
        with open(dst, "wb") as f:
            f.write(data)
        return True
    except OSError as e:
        sys.stderr.write("[export_evidence] copy change_log failed: %s\n" % e)
        return False


def build_summary(a):
    files = _jlines(os.path.join(a.work, "files.jsonl"))
    readable = [r for r in files if r.get("readable")]
    docs = [r for r in readable if r.get("origin") != "harness"]
    dup = lc.jread(os.path.join(a.output, "duplicates.json"), default={}) or {}
    ver = lc.jread(os.path.join(a.output, "versions.json"), default={}) or {}
    gate = lc.jread(os.path.join(a.work, "correctness_gate.json"), default={}) or {}
    qa = lc.jread(os.path.join(a.work, "qa_summary.json"), default={}) or {}
    rec = lc.jread(os.path.join(a.output, "recovery_log.json"), default={}) or {}
    # 契约履约：复用 finalize 的解析器，产物尚未 finalize 时把 provenance 视为将生成
    try:
        import finalize as fin
        case = lc.jread(os.path.join(a.input, "case.json"), default={}) or {}
        keys = list((case.get("output_contract") or {}).keys()) \
            if isinstance(case.get("output_contract"), dict) else []
        fulfilled = 0
        for k in keys:
            rel = fin.resolve_artifact(k, a.output)
            if not rel and k.lower() in ("provenance", "provenance_path"):
                if os.path.exists(os.path.join(a.work, "provenance.jsonl")):
                    rel = "provenance.jsonl"
            if rel:
                fulfilled += 1
        contract = {"fulfilled": fulfilled, "total": len(keys)}
    except Exception as e:
        sys.stderr.write("[export_evidence] contract count failed: %s\n" % e)
        contract = {"fulfilled": None, "total": None}
    rec_records = rec.get("records") or []
    obj = {
        "generated_at": lc.now_iso(),
        "documents": {
            "scan_entries": len(files),
            "readable": len(readable),
            "unreadable": len(files) - len(readable),
            "material_readable": len(docs),
        },
        "duplicate_groups": len(dup.get("groups") or []),
        "version_edges": len(ver.get("chains") or []),
        "field_fill_rates": gate.get("required_field_fill_rate") or {},
        "unresolved_conflicts": gate.get("unresolved_conflicts"),
        "low_confidence_fields": gate.get("low_confidence_fields"),
        "search": {"n_queries": qa.get("n_queries"),
                   "n_answered": qa.get("n_answered"),
                   "n_no_evidence": qa.get("n_no_evidence")},
        "recovery": {"n_requests": rec.get("n_requests"),
                     "n_restored_this_run": rec.get("n_restored_this_run"),
                     "n_failed": sum(1 for r in rec_records
                                     if r.get("action") in ("not_found", "verify_failed", "error"))},
        "contract": contract,
    }
    _write_json(os.path.join(a.output, "summary.json"), obj)
    return obj


def main():
    ap = argparse.ArgumentParser(description="证据产物投影（P4）")
    ap.add_argument("--input", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--config", required=True)
    a = ap.parse_args()
    os.makedirs(a.output, exist_ok=True)
    for fn in (build_index, build_conflicts, build_permissions, build_skipped,
               build_change_log, build_summary):
        try:
            fn(a)
        except Exception as e:  # 单件失败不拖垮整体
            sys.stderr.write("[export_evidence] %s failed: %s\n" % (fn.__name__, e))
    print("[export_evidence] projected index/conflicts/permissions/skipped/change_log/summary")
    return 0


if __name__ == "__main__":
    sys.exit(main())
