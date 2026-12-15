"""Constraint matrix: what the plan needs against what the case grants."""
from __future__ import annotations

KINDS = ("data", "compute", "time", "personnel", "access", "instrument", "other")

KIND_LABEL = {
    "data": "data", "compute": "compute", "time": "time window",
    "personnel": "personnel", "access": "access / permission",
    "instrument": "instrument", "other": "other",
}

NEED_CUES = {
    "data": ("dataset", "corpus", "samples", "records", "cohort", "labels"),
    "compute": ("gpu", "gpu-hours", "compute", "training runs", "cluster"),
    "time": ("months", "weeks", "within", "deadline", "timeline"),
    "personnel": ("annotators", "students", "postdoc", "headcount", "team of"),
    "access": ("permission", "license", "irb", "approval", "restricted"),
    "instrument": ("instrument", "sequencer", "beamline", "sensor", "apparatus"),
}

GRANT_CUES = {
    "data": ("we provide", "provided", "available", "the corpus contains",
             "the dataset contains", "records"),
    "compute": ("gpu", "cluster", "node", "cpu-hours", "allocated"),
    "time": ("window", "period", "months", "until", "deadline"),
    "personnel": ("team", "staff", "annotators", "members"),
    "access": ("permission granted", "license", "approved", "irb approved"),
    "instrument": ("instrument", "available", "installed"),
}


def _has(text, cues):
    low = text.lower()
    return any(cue in low for cue in cues)


def build(premises, rows, sources):
    """One matrix row per kind. `granted` is only true on admissible support."""
    by_id = {r["premise_id"]: r for r in rows}
    matrix = []
    for kind in KINDS:
        of_kind = [p for p in premises if p.get("kind") == kind]
        if not of_kind:
            continue
        ids = [p["premise_id"] for p in of_kind]
        states = [by_id.get(i, {}).get("verdict") for i in ids]
        support = [i for i, s in zip(ids, states) if s == "supported"]
        refute = [i for i, s in zip(ids, states) if s == "refuted"]
        rejected = [i for i, s in zip(ids, states)
                    if s in ("quote_not_verbatim", "locator_mismatch", "source_missing")]
        open_ids = [i for i, s in zip(ids, states) if s == "assumption_unverified"]

        if refute or rejected:
            status = "not_granted"
        elif support and not open_ids:
            status = "granted"
        elif support:
            status = "partially_granted"
        else:
            status = "unverified"

        evidence = []
        for pid in support + refute + rejected:
            row = by_id.get(pid) or {}
            if row.get("source"):
                evidence.append({"premise_id": pid, "source": row.get("source"),
                                 "page": row.get("page"), "line": row.get("line")})

        matrix.append({
            "kind": kind,
            "label": KIND_LABEL[kind],
            "needed": [{"premise_id": p["premise_id"], "text": p["text"]} for p in of_kind],
            "status": status,
            "granted_by": support,
            "refuted_by": refute,
            "rejected_by": rejected,
            "open_assumptions": open_ids,
            "evidence": evidence,
        })
    return matrix


def gaps(matrix):
    out = []
    for row in matrix:
        if row["status"] == "granted":
            continue
        out.append({
            "kind": row["kind"],
            "status": row["status"],
            "detail": _detail(row),
        })
    return out


def _detail(row):
    if row["status"] == "not_granted":
        if row["refuted_by"]:
            return "the material contradicts %s" % ", ".join(row["refuted_by"])
        return "the supporting quote was rejected (%s)" % ", ".join(row["rejected_by"])
    if row["status"] == "partially_granted":
        return "partly supported; still open: %s" % ", ".join(row["open_assumptions"])
    return "no passage in the material settles this"
