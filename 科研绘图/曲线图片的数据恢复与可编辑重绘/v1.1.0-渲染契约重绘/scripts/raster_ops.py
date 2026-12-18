# B direction (render-contract): independent implementation module.
# This file is part of the curve-svg-render-contract skill.
"""Raster analysis primitives for curve digitization (direction A)."""
from __future__ import annotations

import numpy as np

try:
    from PIL import Image
except Exception:  # pragma: no cover
    Image = None


def load_rgb(path):
    if Image is None:
        raise RuntimeError("Pillow is required")
    with Image.open(path) as im:
        if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
            rgba = im.convert("RGBA")
            bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
            im = Image.alpha_composite(bg, rgba)
        im = im.convert("RGB")
        return np.asarray(im, dtype=np.uint8)


def lum_sat(rgb):
    lum = rgb[..., 0].astype(np.float32) * 0.299 + rgb[..., 1].astype(np.float32) * 0.587 + rgb[..., 2].astype(np.float32) * 0.114
    sat = rgb.max(axis=2).astype(np.int16) - rgb.min(axis=2).astype(np.int16)
    return lum, sat


def _longest_run_1d(mask_row):
    row = np.asarray(mask_row, dtype=bool)
    if not row.any():
        return 0, 0, 0
    padded = np.concatenate(([False], row, [False]))
    d = np.diff(padded.astype(np.int8))
    starts = np.where(d == 1)[0]
    ends = np.where(d == -1)[0] - 1
    lengths = ends - starts + 1
    i = int(np.argmax(lengths))
    return int(lengths[i]), int(starts[i]), int(ends[i])


def _longest_runs(mask):
    """Return arrays (length, start, end) for the longest run in each row."""
    H = mask.shape[0]
    lengths = np.zeros(H, dtype=np.int32)
    starts = np.zeros(H, dtype=np.int32)
    ends = np.zeros(H, dtype=np.int32)
    for y in range(H):
        l, s, e = _longest_run_1d(mask[y])
        lengths[y], starts[y], ends[y] = l, s, e
    return lengths, starts, ends


def _long_mask_rows(mask, min_len):
    """Mark ink pixels that belong to a horizontal run of at least min_len."""
    H, W = mask.shape
    out = np.zeros_like(mask, dtype=bool)
    for y in range(H):
        row = mask[y]
        if not row.any():
            continue
        d = np.diff(np.concatenate(([False], row, [False])).astype(np.int8))
        for s, e in zip(np.where(d == 1)[0], np.where(d == -1)[0]):
            if e - s >= min_len:
                out[y, s:e] = True
    return out


def _long_mask_cols(mask, min_len):
    return _long_mask_rows(mask.T, min_len).T


def _groups_from_candidates(indices, gap=2):
    groups = []
    if len(indices) == 0:
        return groups
    cur = [int(indices[0])]
    for v in indices[1:]:
        if int(v) - cur[-1] <= gap:
            cur.append(int(v))
        else:
            groups.append(cur)
            cur = [int(v)]
    groups.append(cur)
    return groups


def _spine_from_rows(rows, lengths, starts, ends, min_len):
    idx = [i for i in range(len(lengths)) if lengths[i] >= min_len]
    groups = _groups_from_candidates(idx, gap=2)
    out = []
    for g in groups:
        weights = np.array([max(1, lengths[i]) for i in g], dtype=float)
        y = float(np.average(g, weights=weights))
        out.append({"y": y, "rows": g, "x0": int(min(starts[i] for i in g)),
                    "x1": int(max(ends[i] for i in g)),
                    "length": int(max(lengths[i] for i in g))})
    return out


def _spine_from_cols(cols, lengths, starts, ends, min_len):
    idx = [i for i in range(len(lengths)) if lengths[i] >= min_len]
    groups = _groups_from_candidates(idx, gap=2)
    out = []
    for g in groups:
        weights = np.array([max(1, lengths[i]) for i in g], dtype=float)
        x = float(np.average(g, weights=weights))
        out.append({"x": x, "cols": g, "y0": int(min(starts[i] for i in g)),
                    "y1": int(max(ends[i] for i in g)),
                    "length": int(max(lengths[i] for i in g))})
    return out


def _row_extents(mask):
    H, W = mask.shape
    counts = mask.sum(axis=1)
    mins = np.full(H, W, dtype=np.int32)
    maxs = np.full(H, -1, dtype=np.int32)
    for y in range(H):
        xs = np.where(mask[y])[0]
        if len(xs):
            mins[y], maxs[y] = int(xs.min()), int(xs.max())
    return counts, mins, maxs


def _col_extents(mask):
    H, W = mask.shape
    counts = mask.sum(axis=0)
    mins = np.full(W, H, dtype=np.int32)
    maxs = np.full(W, -1, dtype=np.int32)
    for x in range(W):
        ys = np.where(mask[:, x])[0]
        if len(ys):
            mins[x], maxs[x] = int(ys.min()), int(ys.max())
    return counts, mins, maxs


def _spines_from_counts_rows(counts, mins, maxs, min_count, min_span, gap=2, longest=None, min_run=0):
    idx = [y for y in range(len(counts))
           if counts[y] >= min_count and (maxs[y] - mins[y]) >= min_span
           and (longest is None or longest[y] >= min_run)]
    out = []
    for g in _groups_from_candidates(idx, gap=gap):
        w = np.array([max(1, counts[y]) for y in g], dtype=float)
        out.append({"y": float(np.average(g, weights=w)), "rows": g,
                    "x0": int(min(mins[y] for y in g)), "x1": int(max(maxs[y] for y in g)),
                    "length": int(max(maxs[y] - mins[y] for y in g))})
    return out


def _spines_from_counts_cols(counts, mins, maxs, min_count, min_span, gap=2, longest=None, min_run=0):
    idx = [x for x in range(len(counts))
           if counts[x] >= min_count and (maxs[x] - mins[x]) >= min_span
           and (longest is None or longest[x] >= min_run)]
    out = []
    for g in _groups_from_candidates(idx, gap=gap):
        w = np.array([max(1, counts[x]) for x in g], dtype=float)
        out.append({"x": float(np.average(g, weights=w)), "cols": g,
                    "y0": int(min(mins[x] for x in g)), "y1": int(max(maxs[x] for x in g)),
                    "length": int(max(maxs[x] - mins[x] for x in g))})
    return out


def detect_box(rgb):
    H, W = rgb.shape[:2]
    lum, sat = lum_sat(rgb)
    # Neutral dark ink only: coloured series (including brown/gray-brown) are
    # not allowed to be mistaken for axes or ticks.
    ink = (lum < 185) & (sat < 40)
    # ignore the outermost image border
    b = max(2, int(min(H, W) * 0.004))
    ink[:b, :] = False
    ink[-b:, :] = False
    ink[:, :b] = False
    ink[:, -b:] = False

    long_rows = _long_mask_rows(ink, 0.12 * W)
    long_cols = _long_mask_cols(ink, 0.12 * H)
    row_counts, row_mins, row_maxs = _row_extents(long_rows)
    col_counts, col_mins, col_maxs = _col_extents(long_cols)
    ink_row_counts, ink_row_mins, ink_row_maxs = _row_extents(ink)
    # Count/extent based spines survive small gaps where a coloured curve
    # crosses (and overwrites) a spine.
    hrows = _spines_from_counts_rows(row_counts, row_mins, row_maxs, 0.25 * W, 0.30 * W)
    vcols = _spines_from_counts_cols(col_counts, col_mins, col_maxs, 0.25 * H, 0.30 * H)

    bottom = None
    for c in hrows:
        if c["y"] > 0.35 * H and c["length"] >= 0.30 * W:
            if bottom is None or c["y"] > bottom["y"]:
                bottom = c
    top = None
    for c in hrows:
        if c["y"] < 0.65 * H and c["length"] >= 0.30 * W:
            # Prefer the widest full-width horizontal line.  A short title
            # underline is then ignored; the actual top spine wins.
            if top is None or c["length"] > top["length"] or (
                    c["length"] == top["length"] and c["y"] < top["y"]):
                top = c
    left = None
    for c in vcols:
        if c["x"] < 0.65 * W and c["length"] >= 0.30 * H:
            if left is None or c["x"] < left["x"]:
                left = c
    right = None
    for c in vcols:
        if c["x"] > 0.35 * W and c["length"] >= 0.30 * H:
            if right is None or c["x"] > right["x"]:
                right = c

    # A full frame or a bottom/left pair.  Prefer the bottom and left spines;
    # their run extents define the plot box even when top/right spines are hidden.
    # The left spine's vertical run can include the bottom/top tick marks, and
    # the bottom spine's horizontal run can include the left/right spines.
    # Use the bottom/top spine rows for the box limits when they agree with
    # the left spine; otherwise use the left spine's own extents (open axes).
    bottom_y = None
    if bottom is not None:
        if left is None or abs(bottom["y"] - left["y1"]) <= 15:
            bottom_y = bottom["y"]
    if bottom_y is None and left is not None:
        bottom_y = left["y1"]
    top_y = None
    if top is not None:
        top_y = top["y"]
        if left is not None:
            # A curve can overwrite the top of the left spine (making its
            # y0 too low), so the true top is the higher of the two.
            top_y = min(top_y, left["y0"])
    if top_y is None and left is not None:
        top_y = left["y0"]
    left_x = left["x"] if left is not None else (bottom["x0"] if bottom is not None else None)
    # A bar chart can cover the last short piece of the bottom spine, so the
    # long-run x1 stops at the last bar.  The full ink extent of the horizontal
    # spine still reaches the true right edge.  Prefer the right spine only
    # when it agrees with that full extent.
    full_x1 = None
    for c in (bottom, top):
        if c is not None:
            v = max(int(ink_row_maxs[y]) for y in c["rows"])
            full_x1 = v if full_x1 is None else max(full_x1, v)
    right_x = full_x1 if full_x1 is not None else None
    if right is not None and full_x1 is not None and abs(right["x"] - full_x1) <= 20:
        right_x = right["x"]
    elif right_x is None and right is not None:
        right_x = right["x"]
    x0, x1, y0, y1 = left_x, right_x, top_y, bottom_y
    if x0 is None or x1 is None or y0 is None or y1 is None:
        # fallback: use the extents of the longest dark lines, else margins
        if bottom is None and top is not None:
            y1 = top["y"] + 0.75 * H
        if left is None and right is not None:
            x0 = right["x"] - 0.75 * W
        if x0 is None:
            x0 = 0.08 * W
        if x1 is None:
            x1 = 0.95 * W
        if y0 is None:
            y0 = 0.06 * H
        if y1 is None:
            y1 = 0.94 * H
    x0, x1, y0, y1 = int(round(x0)), int(round(x1)), int(round(y0)), int(round(y1))
    x0 = max(0, min(W - 2, x0)); x1 = max(x0 + 1, min(W - 1, x1))
    y0 = max(0, min(H - 2, y0)); y1 = max(y0 + 1, min(H - 1, y1))

    has_top = top is not None and abs(top["y"] - y0) < max(4, 0.02 * H)
    has_right = right is not None and abs(right["x"] - x1) < max(4, 0.02 * W)
    conf = "high"
    if bottom is None or left is None:
        conf = "low"
    elif bottom["length"] < 0.55 * (x1 - x0) or left["length"] < 0.55 * (y1 - y0):
        conf = "medium"
    return {
        "x0": x0, "x1": x1, "y0": y0, "y1": y1, "H": H, "W": W,
        "bottom": bottom, "left": left, "top": top, "right": right,
        "has_top": bool(has_top), "has_right": bool(has_right),
        "confidence": conf,
        "spine_rows": {"bottom": bottom["rows"] if bottom else [], "top": top["rows"] if top else []},
        "spine_cols": {"left": left["cols"] if left else [], "right": right["cols"] if right else []},
    }


def _run_lengths_from_edge(mask, start, stop, axis, direction, max_len):
    """Length of a contiguous ink run starting at the edge, for each column/row.

    axis='x': mask indexed [row, col]; start/stop are rows, output per column.
    axis='y': mask indexed [row, col]; start/stop are cols, output per row.
    direction=+1 means increasing coordinate from the edge; -1 decreasing.
    """
    if axis == "x":
        n = mask.shape[1]
        idx = np.arange(n)
        lengths = np.zeros(n, dtype=np.int32)
        alive = np.ones(n, dtype=bool)
        for d in range(max_len):
            r = start + direction * d
            if r < 0 or r >= mask.shape[0]:
                break
            row = mask[r]
            alive &= row
            lengths += alive.astype(np.int32)
            if not alive.any():
                break
        return lengths
    else:
        n = mask.shape[0]
        lengths = np.zeros(n, dtype=np.int32)
        alive = np.ones(n, dtype=bool)
        for d in range(max_len):
            c = start + direction * d
            if c < 0 or c >= mask.shape[1]:
                break
            col = mask[:, c]
            alive &= col
            lengths += alive.astype(np.int32)
            if not alive.any():
                break
        return lengths


def detect_ticks(rgb, box):
    H, W = rgb.shape[:2]
    lum, sat = lum_sat(rgb)
    ink = (lum < 190) & (sat < 40)
    # Real tick marks are short.  A run that reaches the cap is a bar edge,
    # a marker, or a long data segment, not a tick.
    max_len = max(5, min(14, int(0.012 * max(H, W))))
    x0, x1, y0, y1 = box["x0"], box["x1"], box["y0"], box["y1"]

    def cluster_x(lengths, threshold=2, gap=2, lo=None, hi=None):
        lo = x0 if lo is None else lo
        hi = x1 + 1 if hi is None else hi
        cols = [i for i in range(max(0, lo), min(len(lengths), hi))
                if threshold <= lengths[i] < max_len]
        groups = _groups_from_candidates(cols, gap=gap)
        out = []
        for g in groups:
            if g[-1] - g[0] + 1 > 4:
                continue
            w = np.array([max(1, lengths[i]) for i in g], dtype=float)
            out.append({"pos": float(np.average(g, weights=w)),
                        "length": int(max(lengths[i] for i in g))})
        return out

    def cluster_y(lengths, threshold=2, gap=2, lo=None, hi=None):
        lo = y0 if lo is None else lo
        hi = y1 + 1 if hi is None else hi
        rows = [i for i in range(max(0, lo), min(len(lengths), hi))
                if threshold <= lengths[i] < max_len]
        groups = _groups_from_candidates(rows, gap=gap)
        out = []
        for g in groups:
            if g[-1] - g[0] + 1 > 4:
                continue
            w = np.array([max(1, lengths[i]) for i in g], dtype=float)
            out.append({"pos": float(np.average(g, weights=w)),
                        "length": int(max(lengths[i] for i in g))})
        return out

    # outward ticks: below the bottom spine, left of the left spine
    x_out = cluster_x(_run_lengths_from_edge(ink, y1 + 1, None, "x", +1, max_len), lo=x0, hi=x1 + 1)
    y_out = cluster_y(_run_lengths_from_edge(ink, x0 - 1, None, "y", -1, max_len), lo=y0, hi=y1 + 1)
    # inward ticks: above the bottom spine, right of the left spine
    x_in = cluster_x(_run_lengths_from_edge(ink, y1 - 1, None, "x", -1, max_len), lo=x0 + 1, hi=x1)
    y_in = cluster_y(_run_lengths_from_edge(ink, x0 + 1, None, "y", +1, max_len), lo=y0 + 1, hi=y1)
    return {"x_out": x_out, "y_out": y_out, "x_in": x_in, "y_in": y_in}


def detect_gridlines(rgb, box):
    H, W = rgb.shape[:2]
    lum, sat = lum_sat(rgb)
    # light-to-mid gray straight lines; avoid black data and the spines
    g = (lum < 238) & (lum > 70) & (sat < 35)
    x0, x1, y0, y1 = box["x0"], box["x1"], box["y0"], box["y1"]
    g[:max(0, y0 + 2), :] = False
    g[min(H, y1 - 1):, :] = False
    g[:, :max(0, x0 + 2)] = False
    g[:, min(W, x1 - 1):] = False
    rlen, rstart, rend = _longest_runs(g)
    clen, cstart, cend = _longest_runs(g.T)
    xs, ys = [], []
    rows = [i for i in range(y0 + 2, y1 - 1) if rlen[i] >= 0.55 * (x1 - x0)]
    for grp in _groups_from_candidates(rows, gap=2):
        ys.append(float(np.mean(grp)))
    cols = [i for i in range(x0 + 2, x1 - 1) if clen[i] >= 0.55 * (y1 - y0)]
    for grp in _groups_from_candidates(cols, gap=2):
        xs.append(float(np.mean(grp)))
    return {"x": sorted(xs), "y": sorted(ys)}


def run_components(mask):
    """Run-length connected components.  Returns list of bbox/area dicts."""
    H, W = mask.shape
    parent = []

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    prev = []  # list of (start, end, id)
    comps = {}  # id -> [x0,y0,x1,y1,area]
    next_id = 0
    for y in range(H):
        row = mask[y]
        if not row.any():
            prev = []
            continue
        padded = np.concatenate(([False], row, [False]))
        d = np.diff(padded.astype(np.int8))
        starts = np.where(d == 1)[0]
        ends = np.where(d == -1)[0] - 1
        runs = []
        for s, e in zip(starts, ends):
            s, e = int(s), int(e)
            ids = []
            for ps, pe, pid in prev:
                if pe < s or ps > e:
                    continue
                ids.append(pid)
            if not ids:
                pid = next_id
                next_id += 1
                parent.append(pid)
                comps[pid] = [s, y, e, y, e - s + 1]
            else:
                pid = ids[0]
                for oid in ids[1:]:
                    union(pid, oid)
                c = comps[pid]
                c[0] = min(c[0], s); c[1] = min(c[1], y)
                c[2] = max(c[2], e); c[3] = max(c[3], y)
                c[4] += e - s + 1
            runs.append((s, e, pid))
        prev = runs

    # merge component records that were unioned after creation
    merged = {}
    for cid, c in comps.items():
        r = find(cid)
        if r not in merged:
            merged[r] = list(c)
        else:
            m = merged[r]
            m[0] = min(m[0], c[0]); m[1] = min(m[1], c[1])
            m[2] = max(m[2], c[2]); m[3] = max(m[3], c[3])
            m[4] += c[4]
    out = []
    for x0, y0, x1, y1, area in merged.values():
        out.append({"x0": int(x0), "y0": int(y0), "x1": int(x1), "y1": int(y1),
                    "w": int(x1 - x0 + 1), "h": int(y1 - y0 + 1), "area": int(area)})
    return out
