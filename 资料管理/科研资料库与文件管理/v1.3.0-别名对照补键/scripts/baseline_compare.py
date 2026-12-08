#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""baseline_compare.py —— 同输入朴素基线复算与前后对照（v1.3.0 P5）。

只做文件名与哈希级操作，不复制大文件内容、不读网络、只用标准库、不 import 本技能
任何脚本。基线定义写死：
  - 字段只从文件名抽（4 位年份、项目取相对路径首段），不读伴随表/管理备注、不做别名；
  - 按 <project>/<year>/<原名> 落库（只计算目标路径，不真正复制），缺值用 未分类/未知；
  - 同名文件直接覆盖（题面点名的覆盖故障）；
  - 不做哈希去重、不做版本链、不写 provenance、不写 uncertainty。
对照对象是本技能已经产出的 manifest/duplicates/versions/provenance 与 library/。
输出 comparison.json + comparison.md；文档头三句固定写明这是本地朴素基线复算。
"""
import argparse
import hashlib
import json
import os
import re
import sys

YEAR_RE = re.compile(r"((?:19|20)\d{2})")


def now_iso():
    import datetime
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def jread(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def jlines(path):
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except ValueError:
                continue


def jwrite(path, obj):
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(256 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def scan_material(input_root):
    """返回 [(relpath, basename, readable)]，跳过根上的 case.json / task.md。"""
    out = []
    for dirpath, _dirs, filenames in os.walk(input_root):
        for name in filenames:
            ap = os.path.join(dirpath, name)
            rel = os.path.relpath(ap, input_root)
            if os.path.dirname(rel) == "" and name.lower() in ("case.json", "task.md"):
                continue
            readable = True
            try:
                with open(ap, "rb") as f:
                    f.read(1)
            except OSError:
                readable = False
            out.append((rel, name, readable))
    out.sort()
    return out


def main():
    ap = argparse.ArgumentParser(description="同输入朴素基线复算（P5）")
    ap.add_argument("--input", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--config", required=True)
    a = ap.parse_args()

    dictionary = jread(os.path.join(a.work, "field_dictionary.json"),
                       default=None) or jread(a.config, default={}) or {}
    fields = list((dictionary.get("fields") or {}).keys())
    material = scan_material(a.input)
    n_total = len(material)
    n_readable = sum(1 for _, _, r in material if r)

    # ---- 朴素基线：只从文件名抽 year/project，只算目标路径，同名覆盖 ----
    base_filled = {f: 0 for f in fields}
    dest_owner = {}
    overwritten = 0
    for rel, name, readable in material:
        if not readable:
            continue
        year_m = YEAR_RE.search(os.path.splitext(name)[0])
        year = year_m.group(1) if year_m else "未知"
        parts = rel.replace("\\", "/").split("/")[:-1]
        project = parts[0] if parts else "未分类"
        if year != "未知":
            base_filled["year"] += 1
        if project != "未分类":
            base_filled["project"] += 1
        dest = "%s/%s/%s" % (project, year, name)
        if dest in dest_owner:
            overwritten += 1
        dest_owner[dest] = rel

    base = {
        "documents": n_total,
        "readable": n_readable,
        "filed": len(dest_owner),
        "overwritten_loss": overwritten,
        "duplicate_groups": 0,
        "version_edges": 0,
        "has_provenance": False,
        "has_uncertainty": False,
        "field_fill": {f: (base_filled.get(f, 0), n_readable) for f in fields},
        "one_to_one_rate": None,
        "verifiable_rate": None,
    }

    # ---- 本技能产物 ----
    manifest = jread(os.path.join(a.output, "manifest.json"), default={}) or {}
    entries = [e for e in (manifest.get("entries") or [])
               if e.get("readable") and e.get("origin") != "harness"]
    n_mat = len(entries)
    dup = jread(os.path.join(a.output, "duplicates.json"), default={}) or {}
    ver = jread(os.path.join(a.output, "versions.json"), default={}) or {}
    prov = list(jlines(os.path.join(a.output, "provenance.jsonl")))
    prov_by_file = {}
    for r in prov:
        prov_by_file.setdefault(r.get("file"), []).append(r)

    skill_filled = {}
    for f in fields:
        skill_filled[f] = sum(1 for e in entries
                              if (e.get("fields") or {}).get(f) not in (None, ""))
    lib_entries = [e for e in entries if e.get("library_path")]
    matched = 0
    for e in lib_entries:
        p = os.path.join(a.output, e["library_path"])
        try:
            if e.get("sha256") and os.path.isfile(p) and sha256_file(p) == e["sha256"]:
                matched += 1
        except OSError:
            pass
    verifiable = 0
    for e in entries:
        recs = prov_by_file.get(e.get("relpath")) or []
        if e.get("sha256") and any(r.get("source") and r.get("evidence") for r in recs):
            verifiable += 1
    skill = {
        "documents": n_total,
        "readable": n_readable,
        "filed": len(lib_entries),
        "overwritten_loss": 0,
        "duplicate_groups": len(dup.get("groups") or []),
        "version_edges": len(ver.get("chains") or []),
        "has_provenance": bool(prov),
        "has_uncertainty": os.path.exists(os.path.join(a.output, "result.json")),
        "field_fill": {f: (skill_filled.get(f, 0), n_mat) for f in fields},
        "one_to_one_rate": (round(matched / len(lib_entries), 4)
                            if lib_entries else None),
        "verifiable_rate": (round(verifiable / n_mat, 4) if n_mat else None),
    }

    delta = {
        "filed": skill["filed"] - base["filed"],
        "overwritten_loss": skill["overwritten_loss"] - base["overwritten_loss"],
        "duplicate_groups": skill["duplicate_groups"] - base["duplicate_groups"],
        "version_edges": skill["version_edges"] - base["version_edges"],
        "field_fill": {f: {"baseline": base["field_fill"][f][0],
                           "skill": skill["field_fill"][f][0],
                           "delta": skill["field_fill"][f][0] - base["field_fill"][f][0]}
                       for f in fields},
    }

    obj = {
        "generated_at": now_iso(),
        "method": "local naive baseline recompute over the same /input, same permissions, same batch",
        "baseline_definition": (
            "fields only from filename (4-digit year, project=first relpath segment); "
            "no companion table, no admin notes, no alias; <project>/<year>/<name>; "
            "same-name overwrite; no hash dedup, no version chain, no provenance, no uncertainty"),
        "baseline": base,
        "skill": skill,
        "delta": delta,
        "notes": [
            "这是同一 /input、同一权限、同批次的本地朴素基线复算。",
            "平台的白板对照由平台生成，本文件不是平台对照、不含任何平台分数。",
            "示例输出已标注为示例（本地自建批次）。",
        ],
    }
    jwrite(os.path.join(a.output, "comparison.json"), obj)

    # ---- comparison.md ----
    lines = [
        "# 同输入朴素基线对照（本地复算，示例）",
        "",
        "> 这是同一 `/input`、同一权限、同批次的**本地朴素基线复算**。",
        "> 平台的白板对照由平台生成；本文件不含任何平台分数。",
        "> 示例输出已标注为示例（本地自建批次）。",
        "",
        "## 总览",
        "",
        "| 指标 | 朴素基线 | 本技能 | 差值 |",
        "| --- | --- | --- | --- |",
        "| 落库文件数 | %d | %d | %+d |" % (base["filed"], skill["filed"], delta["filed"]),
        "| 同名覆盖丢失 | %d | %d | %+d |" % (base["overwritten_loss"], skill["overwritten_loss"],
                                               delta["overwritten_loss"]),
        "| 重复组数（按内容哈希） | %d | %d | %+d |" % (base["duplicate_groups"],
                                                         skill["duplicate_groups"],
                                                         delta["duplicate_groups"]),
        "| 版本边数 | %d | %d | %+d |" % (base["version_edges"], skill["version_edges"],
                                           delta["version_edges"]),
        "| 与源文件一一对应率 | n/a | %s | — |" % (
            "%.1f%%" % (100.0 * skill["one_to_one_rate"]) if skill["one_to_one_rate"] is not None else "n/a"),
        "| 可核验条目占比（有 sha256+出处+证据） | 0.0%% | %s | — |" % (
            "%.1f%%" % (100.0 * skill["verifiable_rate"]) if skill["verifiable_rate"] is not None else "n/a"),
        "| 有 provenance 台账 | 否 | %s | — |" % ("是" if skill["has_provenance"] else "否"),
        "",
        "## 逐字段填充数（可读文档 %d）" % n_readable,
        "",
        "| 字段 | 朴素基线 | 本技能 | 差值 |",
        "| --- | --- | --- | --- |",
    ]
    for f in fields:
        lines.append("| %s | %d | %d | %+d |" % (
            f, base["field_fill"][f][0], skill["field_fill"][f][0],
            delta["field_fill"][f]["delta"]))
    lines += ["", "基线不读伴随表与管理备注、不做别名映射，因此 project/year 之外的字段为 0；"
                  "本技能按 `admin_note > companion_table > content > filename` 裁决并逐字段留证。"]
    with open(os.path.join(a.output, "comparison.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print("[baseline_compare] baseline filed=%d overwritten=%d | skill filed=%d dup=%d ver=%d"
          % (base["filed"], overwritten, skill["filed"],
             skill["duplicate_groups"], skill["version_edges"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
