#!/usr/bin/env python3
"""Package legality gate for this challenge.

Challenge rule: text files only (.md .txt .json .yaml .yml .toml .csv .tex .py
.sh .js .html .css .svg, or an extension-less LICENSE). A single .docx/.pdf/.png
makes the whole submission score 0. Harbor limits: <=50 UTF-8 text files,
<=500 KB each, <=2 MB total, no symlinks.

Run: python3 scripts/preflight.py [package_dir]
"""
from __future__ import annotations

import sys
from pathlib import Path

OK_SUFFIX = {".md", ".txt", ".json", ".yaml", ".yml", ".toml", ".csv", ".tex",
             ".py", ".sh", ".js", ".html", ".css", ".svg"}
MAX_FILES, MAX_EACH, MAX_TOTAL = 50, 500 * 1024, 2 * 1024 * 1024
BANNED_TEXT = ("asp_", "ghp_", "PLAYGROUND_TOKEN", "GITHUB_TOKEN", "API_KEY", "password")
SELF = "preflight.py"


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent)
    problems: list[str] = []
    files = [p for p in root.rglob("*")
             if p.is_file() and ".git" not in p.parts and "__pycache__" not in p.parts]
    total = 0

    for p in files:
        rel = p.relative_to(root)
        if p.is_symlink():
            problems.append(f"symlink: {rel}")
        if p.suffix.lower() not in OK_SUFFIX and p.name != "LICENSE":
            problems.append(f"illegal type: {rel} ({p.suffix or 'no suffix'})")
        size = p.stat().st_size
        total += size
        if size > MAX_EACH:
            problems.append(f"too large: {rel} ({size} B > {MAX_EACH})")
        if p.suffix.lower() in OK_SUFFIX:
            try:
                text = p.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                problems.append(f"not UTF-8: {rel}")
                continue
            # This checker names the patterns it forbids, so exempt itself.
            if p.name != SELF:
                for needle in BANNED_TEXT:
                    if needle in text:
                        problems.append(f"credential-like string {needle!r} in {rel}")

    if len(files) > MAX_FILES:
        problems.append(f"file count {len(files)} > {MAX_FILES}")
    if total > MAX_TOTAL:
        problems.append(f"total size {total} B > {MAX_TOTAL}")

    entry = root / "SKILL.md"
    if not entry.is_file():
        problems.append("missing SKILL.md at package root")
    else:
        head = entry.read_text(encoding="utf-8")[:400]
        if not head.startswith("---") or "name:" not in head or "description:" not in head:
            problems.append("SKILL.md frontmatter missing name/description")

    print(f"files={len(files)} total={total} B")
    for p in problems:
        print("FAIL", p)
    print("PASS" if not problems else f"{len(problems)} PROBLEM(S)")
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
