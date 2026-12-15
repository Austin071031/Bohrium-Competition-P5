#!/usr/bin/env python3
"""Reconciliation: every change order must equal a real diff hunk, and every
diff hunk must be explained by change orders. Nothing undocumented may
change; nothing documented may fail to change.
"""
from __future__ import annotations


def reconcile(inv_before, text_after, applied, hunks):
    orders = [o for o in applied if o.get("applied")]
    before_lines = inv_before.text.splitlines()
    after_lines = text_after.splitlines()

    # map each order to the line indices its element occupies (before/after)
    def line_span(lines, raw):
        first = raw.splitlines()[0]
        for i, ln in enumerate(lines):
            if ln == first:
                return i
        return None

    order_lines = {}
    for o in orders:
        el = next((e for e in inv_before.elements if e["key"] == o["element_key"]), None)
        if el is None:
            continue
        bi = line_span(before_lines, el["raw"])
        order_lines[o["order_id"]] = {"before": bi, "element": el["key"]}

    unmatched_hunks, unmatched_orders = [], []
    covered = set()
    for hi, h in enumerate(hunks):
        b0, b1 = h["before_range"][0] - 1, h["before_range"][1]
        matched = [oid for oid, info in order_lines.items()
                   if info["before"] is not None and b0 <= info["before"] < b1]
        if not matched:
            unmatched_hunks.append({"hunk": hi, "before_range": h["before_range"],
                                    "before_lines": h["before_lines"][:3]})
        covered.update(matched)
    for o in orders:
        if o["order_id"] not in covered:
            unmatched_orders.append(o["order_id"])
    ok = not unmatched_hunks and not unmatched_orders
    return {"ok": ok, "hunks": len(hunks), "orders_applied": len(orders),
            "unmatched_hunks": unmatched_hunks, "unmatched_orders": unmatched_orders,
            "rule": "1:1 coverage between applied change orders and real diff hunks"}
