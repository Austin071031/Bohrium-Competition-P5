#!/usr/bin/env python3
"""Export this challenge session's conversation into a redacted
conversation-record JSONL accepted by `playground submit --trace`.

Records live in the agent-host session store as agentKv blobs; their rowid order
is the creation order, so ordering by rowid reconstructs the transcript.

shortcut: single-session export keyed on the challenge banner; upgrade if the
store schema changes.
"""
import json
import re
import shutil
import sqlite3
import os
import sys
import tempfile
from pathlib import Path

SESSIONS = Path.home() / ".grok/agent-host-daemon/sessions"
OUT = Path(__file__).resolve().parent / "trace.jsonl"
MAX_CHARS = 6000  # mirror the CLI's own per-record body cap

# Real token values are NOT stored here (they were previously hard-coded and
# have been removed). When the environment provides them they are redacted
# literally; the generic patterns below redact any token shape regardless.
SECRETS = [v for v in (os.environ.get("PLAYGROUND_TOKEN"),
                       os.environ.get("GITHUB_TOKEN")) if v]


def redact(text: str) -> str:
    for s in SECRETS:
        text = text.replace(s, "[REDACTED]")
    text = re.sub(r"(PLAYGROUND_TOKEN\s*[:：=]\s*)\S+", r"\1[REDACTED]", text)
    text = re.sub(r"(GITHUB_TOKEN\s*[:：=]\s*)\S+", r"\1[REDACTED]", text)
    text = re.sub(r"\b(?:ghp_|asp_)[A-Za-z0-9]+", "[REDACTED]", text)
    return text


def cap(text: str) -> str:
    if len(text) <= MAX_CHARS:
        return text
    return text[:MAX_CHARS] + f"\n[... truncated {len(text) - MAX_CHARS} chars ...]"


def text_of(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for x in content:
            if not isinstance(x, dict):
                continue
            ty = x.get("type")
            if ty == "text":
                parts.append(x.get("text", ""))
            elif ty == "tool-call":
                args = json.dumps(x.get("args", {}), ensure_ascii=False)
                parts.append(f"[tool: {x.get('toolName')}] {args}")
        return "\n".join(parts)
    return ""


def tool_result_of(rec) -> str:
    po = rec.get("providerOptions")
    if not isinstance(po, dict):
        return ""
    hl = po.get("cursor", {}).get("highLevelToolCallResult") if isinstance(po.get("cursor"), dict) else None
    if not isinstance(hl, dict):
        return ""
    out = hl.get("output")
    if not isinstance(out, dict):
        return ""
    for key in ("success", "error"):
        v = out.get(key)
        if isinstance(v, dict):
            bits = []
            for f in ("command", "stdout", "stderr", "content", "path"):
                if v.get(f):
                    bits.append(str(v[f]))
            if bits:
                return "\n".join(bits)
            return json.dumps(v, ensure_ascii=False)
        if isinstance(v, str):
            return v
    return ""


def load_session(db: Path):
    # copy db+wal+shm so the live WAL store can be read safely
    tmp = Path(tempfile.mkdtemp()) / "s.db"
    for suffix in ("", "-wal", "-shm"):
        src = Path(str(db) + suffix)
        if src.exists():
            shutil.copy2(src, str(tmp) + suffix)
    con = sqlite3.connect(tmp)
    con.text_factory = bytes
    rows = con.execute(
        "SELECT rowid, value FROM cursorDiskKV WHERE key LIKE '%:blob:%' ORDER BY rowid"
    ).fetchall()
    out = []
    for _, blob in rows:
        try:
            obj = json.loads(bytes(blob).decode("utf-8"))
        except Exception:
            continue
        if not isinstance(obj, dict):
            continue
        if obj.get("role") not in ("system", "user", "assistant", "tool"):
            continue
        out.append(obj)
    return out


def main() -> int:
    dbs = sorted(SESSIONS.glob("*/session.sqlite"))
    # pick the session whose transcript mentions the challenge banner
    chosen = None
    for db in dbs:
        recs = load_session(db)
        if any("challenge-9e7302fd" in text_of(r.get("content")) for r in recs):
            chosen = (db, recs)
            break
    if not chosen:
        print("no session matched the challenge banner", file=sys.stderr)
        return 1
    db, recs = chosen

    msgs = []
    for r in recs:
        role = r["role"]
        if role == "tool":
            body = cap(redact(tool_result_of(r))).strip()
            if body:
                msgs.append({"role": "user", "content": f"[tool result]\n{body}"})
            continue
        body = cap(redact(text_of(r.get("content")))).strip()
        if not body:
            continue
        msgs.append({"role": role, "content": body})

    OUT.write_text(
        "\n".join(json.dumps(m, ensure_ascii=False) for m in msgs) + "\n",
        encoding="utf-8",
    )
    print(f"{db}")
    print(f"wrote {OUT} : {len(msgs)} messages, {OUT.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
