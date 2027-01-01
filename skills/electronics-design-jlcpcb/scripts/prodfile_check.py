"""JLCPCB's production file against the frozen upload: proof, offset, holes and their plating steps, plugged vias,
layers and copper nets, measured.

What it checks (the production-file confirmation, references/jlcpcb/after-order.md section 12)
    proof    every file of the uploaded zip(s) in the production file's `yg` folder equals the frozen file of the same
             name, byte for byte (SHA-256), and no frozen file is missing from it (--yg; otherwise "not checked")
    offset   JLCPCB writes its layers with their own origin: the offset between the lower-left corners of the two
             outlines, confirmed on the largest holes (when that fails: found from the holes alone). No offset that
             fits the holes means a file that is mirrored, turned or not this board: FAIL
    holes    every hole and slot of the frozen drill files has one in `drl` (after the offset, within --pos-tol) and
             none was added; each size step is read against the plating of its source file. As seen on one order
             (2026-12; JLCPCB publishes no table): plated vias unchanged, plated component holes +0.15 mm, non-plated
             holes about +0.05 mm (rounded up to 0.05 mm). A plated hole with the non-plated step, or the reverse, is
             FAIL; a step that fits neither is UNKNOWN. An added hole outside the board outline (rails, tooling) is
             UNKNOWN, inside it FAIL
    plugged  every via of the size named for plugging (--plug, the remark's size) has a disc in `sk`, no disc sits
             anywhere else, and no plugged via has a mask opening in `ts` or `bs`
    layers   each layer of `ok` against its source, drawn on one grid (--ppm px per mm) after the offset: what is only
             in one of them beyond --tol (0.05 mm: it absorbs the etch allowance of about 0.025 mm; new copper across
             a gap narrower than twice --tol is seen by the nets check only). Usual changes, listed but not failed: an
             isolated ring removed round a plated hole on an inner layer (its whole island of the source is gone: an
             unused via ring), a mask opening made larger at a hole, a mask-free line along the outline, a mask opening
             closed over a plugged via, silkscreen removed inside a mask opening. Anything else is FAIL (copper removed
             from a connected area included), with its place and a picture
    nets     the copper islands of every layer, joined through the plated holes, group the plated holes the same way
             in both sets: no group split (an open), none joined (a short). Islands that reach no plated hole are
             compared only as shapes (layers). Islands closer than one pixel count as one

Usage
    python -I prodfile_check.py --ok <ok folder> --source <frozen Gerber folder> --out <folder>
           [--yg <yg folder>] [--plug <via drill mm> ...] [--ppm 40] [--tol 0.05] [--pos-tol 0.05]
    --ok      the `ok` folder of the unpacked production file: JLCPCB's bare names (tl, l2, l3, bl, ts, bs, to, bo, ko,
              drl, sk, vcut) or the renamed copy (tl.gtl, l2.g2, ...); its ddw and tgz files are left out
    --source  the frozen upload folder: the Gerbers and drill files that were uploaded (any tool's names)
    --yg      the `yg` folder of the production file (the uploaded zip inside is compared with --source)
    --plug    the drill size(s) of the vias named for plugging in the PCB remark, in mm (for example 0.30; several sizes one after another)

Writes <out>/prodfile_check.md, <out>/prodfile_check.json and <out>/diff_<layer>.png (grey: in both; red: only in
JLCPCB's file; blue: only in the source; yellow boxes: the differences listed).

Exit codes
    0  PASS: every check that applies passed
    1  FAIL or UNKNOWN: the page lists each, with its place
    2  CANNOT RUN: a folder missing, no drill file or no outline in one of them, a file that cannot be read,
       numpy or Pillow missing. Never a pass.

Not checked: the paste layers (JLCPCB makes the stencil), the drill maps and the job file (no counterpart in `ok`),
V-cuts against the order, the silkscreen's words beyond their shape, impedance, JLCPCB's json record of the options
(read it by hand: after-order.md section 12).
"""

from __future__ import annotations

import sys
sys.dont_write_bytecode = True     # no __pycache__ in the skill folder, however this file is started

import argparse
import hashlib
import json
import math
import os
import re
import time
import zipfile

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import kicad_io  # noqa: E402
import pcb_common  # noqa: E402
import edge_check as gbr  # noqa: E402
import review_images as ri  # noqa: E402

# size steps as seen on one order (2026-12): (low, high) in mm, inclusive
STEP_VIA = (-0.01, 0.01)            # plated, unchanged (vias)
STEP_PTH = (0.13, 0.17)             # plated component hole
STEP_NPTH = (0.03, 0.07)            # non-plated, rounded up to 0.05 mm
BIG_HOLES = 20                      # the largest holes that confirm the offset
MIN_BLOB_MM2 = 0.01                 # smaller differences are drawing noise
OUTLINE_BAND = 0.3                  # mm: a mask difference this close to the outline is "along the outline"
HOLE_REACH = 0.15                   # mm beyond a hole's radius within which a difference is "at the hole"
MAX_LISTED = 25
MAX_ZIP_MEMBER = 200 * 1024 * 1024

OK_NAMES = {"tl": ("copper", "top"), "bl": ("copper", "bottom"), "ts": ("mask", "top"), "bs": ("mask", "bottom"),
            "to": ("silk", "top"), "bo": ("silk", "bottom"), "ko": ("outline", ""), "drl": ("drill", ""),
            "sk": ("plug", ""), "vcut": ("vcut", "")}


def _np():
    kicad_io.add_user_site()
    try:
        import numpy as np
    except ImportError:
        raise kicad_io.KicadIOError("numpy is not installed (pip install --user numpy)") from None
    return np


def in_band(v, band):
    return band[0] - 1e-9 <= v <= band[1] + 1e-9


# ---- reading --------------------------------------------------------------------------------------------------------
def read_ok(folder):
    """JLCPCB's `ok` folder: {"copper": [(n, name, Layer)], "mask": {side: Layer}, ...}, notes, skipped files."""
    out = {"copper": [], "mask": {}, "silk": {}, "outline": None, "drill": None, "plug": None, "vcut": None}
    files, notes, skipped = [], [], []
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        if not os.path.isfile(path):
            continue
        base = name.lower().split(".")[0]
        m = re.fullmatch(r"l(\d+)", base)
        role = ("copper", "inner") if m else OK_NAMES.get(base)
        if role is None:
            skipped.append(name)
            continue
        try:
            if role[0] == "drill":
                obj = gbr.read_drill(path)
            else:
                obj = gbr.read_gerber(path)
        except kicad_io.KicadIOError as e:
            notes.append(f"`{name}` cannot be read: {e}")
            files.append((name, role[0] + " (not readable)"))
            continue
        for n_ in obj.notes:
            notes.append(f"`{name}`: {n_}")
        kind, side = role
        if kind == "copper":
            n = 1 if side == "top" else 99 if side == "bottom" else int(m.group(1))
            out["copper"].append((n, name, obj))
        elif kind in ("mask", "silk"):
            out[kind][side] = obj
        else:
            out[kind] = obj
        files.append((name, f"{kind} {side}".strip()))
    out["copper"].sort(key=lambda t: t[0])
    return out, files, notes, skipped


def read_source(folder):
    L = ri.load_layers(folder)
    top, bottom = L.side["top"].get("copper"), L.side["bottom"].get("copper")
    inner = [lay for lay in L.copper.values() if lay is not top and lay is not bottom]
    copper = ([top] if top is not None else []) + inner + ([bottom] if bottom is not None else [])
    return L, copper


def outline_box(lay):
    pts = [p for path in lay.paths for p in path]
    if pts:
        return (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))
    return lay.bbox()


class Grid:
    """Points in square cells, for the nearest neighbour within a distance."""

    def __init__(self, pts, cell=1.0):
        self.pts, self.cell, self.cells = pts, cell, {}
        for i, p in enumerate(pts):
            self.cells.setdefault((int(math.floor(p[0] / cell)), int(math.floor(p[1] / cell))), []).append(i)

    def near(self, x, y, r):
        cx, cy, n = int(math.floor(x / self.cell)), int(math.floor(y / self.cell)), int(math.ceil(r / self.cell))
        for gx in range(cx - n, cx + n + 1):
            for gy in range(cy - n, cy + n + 1):
                for i in self.cells.get((gx, gy), ()):
                    p = self.pts[i]
                    d = math.hypot(p[0] - x, p[1] - y)
                    if d <= r:
                        yield d, i


# ---- proof: the uploaded zip inside yg --------------------------------------------------------------------------------
def check_proof(yg, source):
    if not yg:
        return {"result": "NOT CHECKED", "detail": "no --yg folder given"}
    if not os.path.isdir(yg):
        raise kicad_io.KicadIOError(f"no such yg folder: {yg}")
    src = {}                                        # SHA-256 -> frozen file name
    for name in sorted(os.listdir(source)):
        p = os.path.join(source, name)
        if os.path.isfile(p):
            src.setdefault(hashlib.sha256(open(p, "rb").read()).hexdigest(), name)
    zips = [os.path.join(yg, n) for n in sorted(os.listdir(yg)) if n.lower().endswith(".zip")]
    if not zips:
        return {"result": "FAIL", "detail": "the yg folder holds no zip file"}
    rows, best = [], None
    for z in zips:
        found, extra, renamed = set(), [], []
        try:
            with zipfile.ZipFile(z) as zf:
                for info in zf.infolist():
                    if info.is_dir():
                        continue
                    base = info.filename.replace("\\", "/").split("/")[-1]
                    if info.file_size > MAX_ZIP_MEMBER:
                        extra.append(base + " (too large to read)")
                        continue
                    h = hashlib.sha256(zf.read(info)).hexdigest()
                    if h in src:
                        found.add(h)
                        if src[h] != base:
                            renamed.append(f"{base} = {src[h]}")
                    else:
                        extra.append(base)
        except (zipfile.BadZipFile, OSError) as e:
            rows.append({"zip": os.path.basename(z), "error": str(e)})
            continue
        missing = sorted(src[h] for h in set(src) - found)
        row = {"zip": os.path.basename(z), "same": len(found), "not_in_source": sorted(extra),
               "missing_from_zip": missing, "other_name": sorted(renamed)}
        rows.append(row)
        if not extra and not missing and found:
            best = row
    if best:
        return {"result": "PASS", "detail": f"`{best['zip']}` holds exactly the {best['same']} frozen files, byte for byte"
                + (f" ({len(best['other_name'])} under another name)" if best["other_name"] else ""), "zips": rows}
    return {"result": "FAIL", "detail": "no zip in yg equals the frozen folder file for file (see the table)", "zips": rows}


# ---- offset ---------------------------------------------------------------------------------------------------------
def find_offset(src_box, ok_box, src_holes, ok_holes):
    """(dx, dy, how, residual): add (dx, dy) to a point of the ok files to get the source frame."""
    big = sorted(src_holes, key=lambda h: -h[2])[:BIG_HOLES]
    g = Grid([(h[0], h[1]) for h in ok_holes])

    def score(dx, dy, tol):
        res = []
        for x, y, d, *_ in big:
            best = min(g.near(x - dx, y - dy, tol), default=None)
            if best:
                p = ok_holes[best[1]]
                res.append((p[0] + dx - x, p[1] + dy - y))
        return res

    cands = []
    if src_box and ok_box:
        cands.append(("outline corners", src_box[0] - ok_box[0], src_box[1] - ok_box[1]))
    for how, dx, dy in cands:
        res = score(dx, dy, 0.2)
        if len(res) >= max(1, int(0.8 * len(big))):
            mx = sorted(r[0] for r in res)[len(res) // 2]
            my = sorted(r[1] for r in res)[len(res) // 2]
            dx, dy = dx - mx, dy - my
            fin = score(dx, dy, 0.05)
            resid = max([math.hypot(*r) for r in fin] or [0.0])
            if len(fin) >= max(1, int(0.8 * len(big))):
                return dx, dy, how + ", confirmed on the largest holes", resid
    if not big or not ok_holes:
        return None
    x0, y0, d0 = big[0][:3]                         # from the holes alone: the largest hole on every similar hole
    best = None
    for p in ok_holes:
        if abs(p[2] - d0) > 0.25:
            continue
        dx, dy = x0 - p[0], y0 - p[1]
        res = score(dx, dy, 0.1)
        if best is None or len(res) > best[0]:
            best = (len(res), dx, dy, res)
    if best and best[0] >= max(1, int(0.8 * len(big))):
        n, dx, dy, res = best
        mx = sorted(r[0] for r in res)[len(res) // 2]
        my = sorted(r[1] for r in res)[len(res) // 2]
        dx, dy = dx - mx, dy - my
        resid = max([math.hypot(*r) for r in score(dx, dy, 0.05)] or [0.0])
        return dx, dy, "the holes alone (the outlines did not give it)", resid
    return None


# ---- holes ----------------------------------------------------------------------------------------------------------
def judge(plated, step):
    if plated is True:
        if in_band(step, STEP_VIA):
            return "ok", "plated, unchanged (via)"
        if in_band(step, STEP_PTH):
            return "ok", "plated, +0.15 mm"
        if in_band(step, STEP_NPTH):
            return "FAIL", "a plated hole with the non-plated step: built non-plated?"
        return "UNKNOWN", "a step that fits no plating seen"
    if plated is False:
        if in_band(step, STEP_NPTH):
            return "ok", "non-plated, about +0.05 mm"
        if in_band(step, STEP_PTH):
            return "FAIL", "a non-plated hole with the plated step: built plated?"
        return "UNKNOWN", "a step that fits no plating seen"
    return "UNKNOWN", "the source file does not say whether it is plated"


def check_holes(src_drills, ok_drill, off, src_outline, pos_tol):
    dx, dy = off
    src = []                                        # (x, y, d, plated, file, kind)
    for d in src_drills:
        for x, y, dia in d.holes:
            src.append((x, y, dia, d.plated, d.name, "hole", None))
        for ax, ay, bx, by, dia in d.slots:
            src.append(((ax + bx) / 2, (ay + by) / 2, dia, d.plated, d.name, "slot", (ax, ay, bx, by)))
    okh = [(x + dx, y + dy, dia, "hole", None) for x, y, dia in ok_drill.holes]
    okh += [((ax + bx) / 2 + dx, (ay + by) / 2 + dy, dia, "slot", (ax + dx, ay + dy, bx + dx, by + dy))
            for ax, ay, bx, by, dia in ok_drill.slots]
    g = Grid([(h[0], h[1]) for h in okh])
    pairs = []
    for i, s in enumerate(src):
        for dist, j in g.near(s[0], s[1], pos_tol):
            if okh[j][3] == s[5]:
                pairs.append((dist, i, j))
    pairs.sort()
    used_s, used_o, match = set(), set(), {}
    for dist, i, j in pairs:
        if i in used_s or j in used_o:
            continue
        if src[i][5] == "slot":                     # both ends, either way round
            a, b = src[i][6], okh[j][4]
            e1 = max(math.hypot(a[0] - b[0], a[1] - b[1]), math.hypot(a[2] - b[2], a[3] - b[3]))
            e2 = max(math.hypot(a[0] - b[2], a[1] - b[3]), math.hypot(a[2] - b[0], a[3] - b[1]))
            if min(e1, e2) > pos_tol:
                continue
        used_s.add(i)
        used_o.add(j)
        match[i] = (j, dist)
    groups, findings, worst = {}, [], 0.0
    for i, s in enumerate(src):
        if i not in match:
            findings.append(("FAIL", f"{s[5]} {s[2]:.3f} mm ({s[4]}) at ({s[0]:.3f}, {s[1]:.3f}) has no counterpart in drl"))
            continue
        j, dist = match[i]
        worst = max(worst, dist)
        step = okh[j][2] - s[2]
        verdict, why = judge(s[3], step)
        key = (s[5], round(s[2], 3), s[3], round(okh[j][2], 3))
        row = groups.setdefault(key, {"kind": s[5], "source_mm": round(s[2], 3), "plated": s[3], "ok_mm": round(okh[j][2], 3),
                                      "step_mm": round(step, 3), "count": 0, "verdict": verdict, "why": why, "file": s[4]})
        row["count"] += 1
        if verdict != "ok":
            findings.append((verdict, f"{s[5]} {s[2]:.3f} mm ({s[4]}) at ({s[0]:.3f}, {s[1]:.3f}) became {okh[j][2]:.3f} mm: {why}"))
    outl = gbr.Outline(src_outline) if src_outline is not None else None
    for j, h in enumerate(okh):
        if j in used_o:
            continue
        on = outl.on_board(h[0], h[1]) if outl and outl.closed else True
        findings.append(("FAIL" if on else "UNKNOWN",
                         f"{h[3]} {h[2]:.3f} mm in drl at ({h[0]:.3f}, {h[1]:.3f}) (source frame) has no counterpart in the "
                         + ("source" if on else "source; it is outside the board outline (rails or tooling holes?)")))
    matched = [(src[i], okh[j]) for i, (j, _) in match.items()]
    return {"source": len(src), "ok": len(okh), "matched": len(match), "worst_mm": round(worst, 4),
            "groups": sorted(groups.values(), key=lambda r: (r["kind"], r["source_mm"], str(r["plated"]))),
            "findings": findings}, matched


# ---- plugged vias ---------------------------------------------------------------------------------------------------
def covers(it, x, y):
    if it[0] == "circ":
        return math.hypot(x - it[1], y - it[2]) <= it[3]
    if it[0] == "seg":
        return pcb_common.pt_seg(x, y, it[1], it[2], it[3], it[4]) <= it[5]
    return pcb_common.inside(x, y, it[1])


def opened(layer, x, y):
    """Is the point inside what the layer draws (the last item over it decides: dark or clear)?"""
    state = False
    for it, b in zip(layer.items, ri._boxes(layer)):
        if b[0] <= x <= b[2] and b[1] <= y <= b[3] and covers(it, x, y):
            state = bool(it[-1])
    return state


def check_plug(ok, matched, off, plug, pos_tol):
    dx, dy = off
    sk = ok["plug"]
    plated = [(s, o) for s, o in matched if s[3] is True and s[5] == "hole"]
    if sk is None:
        if plug:
            return {"result": "FAIL", "detail": f"--plug {' '.join(f'{v:g}' for v in plug)} was given but the production file has no `sk` layer"}
        return {"result": "NOT APPLICABLE", "detail": "no `sk` layer and no --plug"}
    discs = []
    for it in sk.items:
        if not it[-1]:
            continue
        if it[0] == "circ":
            discs.append((it[1] + dx, it[2] + dy, 2 * it[3]))
        else:
            b = ri._boxes(sk)[sk.items.index(it)]
            discs.append(((b[0] + b[2]) / 2 + dx, (b[1] + b[3]) / 2 + dy, max(b[2] - b[0], b[3] - b[1])))
    g = Grid([(s[0], s[1]) for s, _ in plated])
    disc_on = {}
    stray = []
    for k, (x, y, dd) in enumerate(discs):
        best = min(g.near(x, y, pos_tol), default=None)
        if best is None:
            stray.append(f"disc {dd:.2f} mm at ({x:.3f}, {y:.3f}) sits on no plated hole")
        else:
            disc_on[best[1]] = dd
    sizes = sorted({round(plated[i][0][2], 3) for i in disc_on})
    targets = [i for i, (s, _) in enumerate(plated)
               if (any(abs(s[2] - v) <= 0.006 for v in plug) if plug else round(s[2], 3) in sizes)]
    without = [i for i in targets if i not in disc_on]
    other = [i for i in disc_on if i not in targets]
    masked = []
    for i in targets:
        if i not in disc_on:
            continue
        s = plated[i][0]
        for side in ("top", "bottom"):
            m = ok["mask"].get(side)
            if m is not None and opened(m, s[0] - dx, s[1] - dy):
                masked.append(f"via {s[2]:.3f} mm at ({s[0]:.3f}, {s[1]:.3f}) has a mask opening on the {side} side")
    fails = [f"via {plated[i][0][2]:.3f} mm at ({plated[i][0][0]:.3f}, {plated[i][0][1]:.3f}) has no disc in sk"
             for i in without] + [f"disc on a plated hole of {plated[i][0][2]:.3f} mm at ({plated[i][0][0]:.3f}, "
                                  f"{plated[i][0][1]:.3f}), not of the size named" for i in other] + stray + masked
    res = "FAIL" if fails else ("PASS" if plug else "UNKNOWN")
    detail = (f"{len(discs)} discs in sk; {len(targets)} vias of {', '.join(f'{v:.3f}' for v in plug)} mm named for plugging, "
              f"{len(targets) - len(without)} "
              f"with a disc" if plug else f"{len(discs)} discs in sk, on plated holes of {', '.join(f'{v:.3f}' for v in sizes) or 'no'} "
              f"mm; every hole of those sizes with a disc: {not without}. The size named in the remark was not given (--plug): "
              "compare it by hand")
    return {"result": res, "detail": detail, "findings": fails, "discs": len(discs),
            "disc_size_mm": sorted({round(d[2], 3) for d in discs}),
            "plugged_at": [(plated[i][0][0], plated[i][0][1]) for i in disc_on]}


# ---- rasters: layers and nets ---------------------------------------------------------------------------------------
def dilate(np, a, k):
    if k <= 0:
        return a
    b = a.copy()
    for s in range(1, k + 1):
        b[:, s:] |= a[:, :-s]
        b[:, :-s] |= a[:, s:]
    c = b.copy()
    for s in range(1, k + 1):
        c[s:, :] |= b[:-s, :]
        c[:-s, :] |= b[s:, :]
    return c


def label(np, mask):
    """4-connected islands of a bool image: (label image, {label: [pixels, c0, r0, c1, r1]})."""
    h, w = mask.shape
    lab = np.zeros((h, w), np.int32)
    parent = [0]

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    runs, prev = [], []
    rows = np.flatnonzero(mask.any(axis=1))
    last = -2
    for y in rows.tolist():
        row = mask[y].astype(np.int8)
        d = np.diff(np.concatenate(([0], row, [0])))
        starts, ends = np.flatnonzero(d == 1).tolist(), np.flatnonzero(d == -1).tolist()
        if y != last + 1:
            prev = []
        cur, j = [], 0
        for s, e in zip(starts, ends):
            rid = None
            while j < len(prev) and prev[j][1] <= s:
                j += 1
            k = j
            while k < len(prev) and prev[k][0] < e:
                pid = find(prev[k][2])
                if rid is None:
                    rid = pid
                elif pid != rid:
                    parent[max(pid, rid)] = min(pid, rid)
                    rid = min(pid, rid)
                k += 1
            if rid is None:
                parent.append(len(parent))
                rid = len(parent) - 1
            cur.append((s, e, rid))
            runs.append((y, s, e, rid))
        prev, last = cur, y
    stats = {}
    for y, s, e, rid in runs:
        r = find(rid)
        lab[y, s:e] = r
        st = stats.get(r)
        if st is None:
            stats[r] = [e - s, s, y, e - 1, y]
        else:
            st[0] += e - s
            st[1], st[2], st[3], st[4] = min(st[1], s), min(st[2], y), max(st[3], e - 1), max(st[4], y)
    return lab, stats


class Frame:
    def __init__(self, view, ppm):
        self.view, self.ppm = view, ppm
        self.w = max(1, int(round((view[2] - view[0]) * ppm)))
        self.h = max(1, int(round((view[3] - view[1]) * ppm)))

    def px(self, x, y):
        return int((x - self.view[0]) * self.ppm), int((self.view[3] - y) * self.ppm)

    def mm(self, c, r):
        return self.view[0] + (c + 0.5) / self.ppm, self.view[3] - (r + 0.5) / self.ppm


def draw(np, lay, fr, off=(0.0, 0.0)):
    v = fr.view
    im = ri.layer_mask(lay, (v[0] - off[0], v[1] - off[1], v[2] - off[0], v[3] - off[1]), fr.ppm, False, 1.0)
    a = np.asarray(im) > 127
    if a.shape != (fr.h, fr.w):                      # rounding of the width: pad or cut to the frame
        b = np.zeros((fr.h, fr.w), bool)
        hh, ww = min(fr.h, a.shape[0]), min(fr.w, a.shape[1])
        b[:hh, :ww] = a[:hh, :ww]
        a = b
    return a


def compare_layer(np, name, kind, inner, A, B, fr, k, holes, outline_band, ok_mask_same_side, plugged, out, pics,
                  lab_a=None, st_a=None):
    """One layer pair on one grid. Each difference beyond the tolerance is "usual" or FAIL, by kind and place."""
    only_ok = B & ~dilate(np, A, k)
    only_src = A & ~dilate(np, B, k)
    if kind == "silk" and ok_mask_same_side is not None:
        only_src &= ~ok_mask_same_side              # silkscreen cut away inside a mask opening is normal
    minpx = MIN_BLOB_MM2 * fr.ppm * fr.ppm
    hg = Grid([(h[0], h[1]) for h in holes])
    pg = Grid(plugged)
    items, noise = [], 0
    for which, m in (("only in JLCPCB's file", only_ok), ("only in the source", only_src)):
        if not m.any():
            continue
        lab, st = label(np, m)
        cnt = None
        if outline_band is not None and kind == "mask":
            cnt = np.bincount(lab[outline_band & m], minlength=int(lab.max()) + 1)
        for lid, (n, c0, r0, c1, r1) in st.items():
            if n < minpx:
                noise += 1
                continue
            x0, y1 = fr.mm(c0, r0)
            x1, y0 = fr.mm(c1, r1)
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            size = max(x1 - x0, y1 - y0) + 1 / fr.ppm
            hole = None
            for dist, i in sorted(hg.near(cx, cy, size / 2 + 3.0)):
                h = holes[i]
                if dist <= h[2] / 2 + HOLE_REACH + size / 2 and size <= h[2] + 2.0:
                    hole = h
                    break
            along = cnt is not None and cnt[lid] >= 0.9 * n
            at = ""
            if hole is not None:
                pl = {True: "plated ", False: "non-plated "}.get(hole[3], "")
                at = f", at a {pl}hole of {hole[2]:.2f} mm"
            plug = hole is not None and min(pg.near(hole[0], hole[1], 0.01), default=None) is not None
            src_side = which == "only in the source"
            alone = False
            if kind == "copper" and inner and src_side and hole is not None and hole[3] is True and lab_a is not None:
                ids = lab_a[r0:r1 + 1, c0:c1 + 1][lab[r0:r1 + 1, c0:c1 + 1] == lid]
                ids = ids[ids > 0]
                if ids.size:
                    u, c = np.unique(ids, return_counts=True)
                    alone = st_a[int(u[c.argmax()])][0] <= 1.5 * n      # the whole island of the source is gone
            if alone:
                cat, what = "usual", f"an isolated ring removed round a plated hole of {hole[2]:.2f} mm (an unused via ring)"
            elif kind == "copper" and src_side and hole is not None and hole[3] is True and inner:
                cat, what = "FAIL", f"copper removed from a connected area round a plated hole of {hole[2]:.2f} mm"
            elif kind == "mask" and not src_side and hole is not None:
                cat, what = "usual", f"mask opening larger{at}"
            elif kind == "mask" and not src_side and along:
                cat, what = "usual", "mask-free line along the outline"
            elif kind == "mask" and src_side and plug:
                cat, what = "usual", f"mask opening closed over a plugged via of {hole[2]:.2f} mm"
            else:
                cat, what = "FAIL", f"{which}{at}" + (", along the outline" if along else "")
            items.append({"cat": cat, "what": what, "at": [round(cx, 3), round(cy, 3)], "mm2": round(n / fr.ppm / fr.ppm, 3),
                          "across_mm": round(size, 3), "box": [x0, y0, x1, y1]})
    if pics:
        picture(np, name, A, B, only_ok, only_src, fr, [it["box"] for it in items], out)
    for it in items:
        del it["box"]
    fails = [it for it in items if it["cat"] == "FAIL"]
    usual = {}
    for it in items:
        if it["cat"] == "usual":
            usual.setdefault(it["what"], []).append(it["at"])
    return {"layer": name, "result": "FAIL" if fails else "PASS",
            "only_ok_mm2": round(float(only_ok.sum()) / fr.ppm / fr.ppm, 3),
            "only_source_mm2": round(float(only_src.sum()) / fr.ppm / fr.ppm, 3),
            "fails": [f"{it['what']}: {it['mm2']:.3f} mm2 at ({it['at'][0]:.2f}, {it['at'][1]:.2f}), {it['across_mm']:.2f} mm across"
                      for it in fails],
            "usual": [{"what": w, "count": len(v), "at": v} for w, v in usual.items()], "noise": noise}


def picture(np, name, A, B, only_ok, only_src, fr, boxes, out):
    Image, ImageDraw, _ = ri._pil()
    step = max(1, int(math.ceil(max(fr.w, fr.h) / 2400)))
    a, b = A[::step, ::step], B[::step, ::step]
    img = np.zeros(a.shape + (3,), np.uint8)
    img[a | b] = (110, 110, 110)
    img[dilate(np, only_ok[::step, ::step], 1)] = (235, 60, 60)
    img[dilate(np, only_src[::step, ::step], 1)] = (70, 120, 240)
    im = Image.fromarray(img, "RGB")
    dr = ImageDraw.Draw(im)
    for x0, y0, x1, y1 in boxes:
        c0, r0 = fr.px(x0, y1)
        c1, r1 = fr.px(x1, y0)
        dr.rectangle((c0 // step - 6, r0 // step - 6, c1 // step + 6, r1 // step + 6), outline=(255, 230, 40), width=2)
    im.save(os.path.join(out, f"diff_{ri.safe_name(name)}.png"))


# ---- the report -----------------------------------------------------------------------------------------------------
def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="JLCPCB's production file against the frozen upload: proof, offset, holes, "
                                             "plugged vias, layers, nets.",
                                 epilog="Exit codes: 0 PASS, 1 FAIL or UNKNOWN, 2 could not run.")
    ap.add_argument("--ok", required=True, help="the ok folder of the unpacked production file")
    ap.add_argument("--source", required=True, help="the frozen upload folder (Gerbers and drill files)")
    ap.add_argument("--out", required=True, help="folder for prodfile_check.md / .json and the pictures")
    ap.add_argument("--yg", help="the yg folder of the production file (the uploaded zip)")
    ap.add_argument("--plug", type=float, nargs="+", help="drill size(s) in mm of the vias named for plugging in the PCB remark")
    ap.add_argument("--ppm", type=float, default=40.0, help="pixels per mm of the layer comparison (default 40)")
    ap.add_argument("--tol", type=float, default=0.05, help="mm a shape may differ without a finding (default 0.05)")
    ap.add_argument("--pos-tol", type=float, default=0.05, dest="pos_tol", help="mm a hole may be off (default 0.05)")
    ap.add_argument("--no-pictures", action="store_true", dest="no_pictures", help="no diff pictures")
    a = ap.parse_args(argv)
    t0 = time.monotonic()
    okdir, srcdir, out = os.path.abspath(a.ok), os.path.abspath(a.source), os.path.abspath(a.out)
    for d, what in ((okdir, "ok"), (srcdir, "source")):
        if not os.path.isdir(d):
            raise kicad_io.KicadIOError(f"no such {what} folder: {d}")
    if a.ppm <= 0 or a.tol < 0 or a.pos_tol <= 0:
        raise kicad_io.KicadIOError("--ppm and --pos-tol must be positive, --tol not negative")
    np = _np()
    ri._pil()
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(out):
        if re.fullmatch(r"diff_.*\.png", f):
            os.remove(os.path.join(out, f))
    ok, ok_files, ok_notes, skipped = read_ok(okdir)
    L, src_copper = read_source(srcdir)
    if ok["drill"] is None:
        raise kicad_io.KicadIOError(f"{okdir}: no readable drill file (drl)")
    if not L.drills:
        raise kicad_io.KicadIOError(f"{srcdir}: no readable drill file")
    if ok["outline"] is None and L.outline is None:
        raise kicad_io.KicadIOError("no outline in either folder")
    problems = [("UNKNOWN", n) for n in ok_notes] + [("UNKNOWN", f"source: {n}") for n in L.notes]

    src_holes = [(x, y, d, dr.plated) for dr in L.drills for x, y, d in dr.holes]
    ok_holes = list(ok["drill"].holes)
    off = find_offset(outline_box(L.outline) if L.outline else None, outline_box(ok["outline"]) if ok["outline"] else None,
                      src_holes, ok_holes)
    res = {"script": "prodfile_check.py", "ok_files": [{"file": n, "role": r} for n, r in ok_files], "skipped": skipped}
    res["proof"] = check_proof(os.path.abspath(a.yg) if a.yg else None, srcdir)
    if off is None:
        res["offset"] = None
        res["result"] = "FAIL"
        msg = ("no offset makes the holes of the two sets meet: JLCPCB's file is mirrored, turned, scaled or not this "
               "board. Nothing else was compared.")
        problems.append(("FAIL", msg))
        return finish(res, problems, out, t0, [])
    dx, dy, how, resid = off
    res["offset"] = {"dx_mm": round(dx, 4), "dy_mm": round(dy, 4), "how": how, "residual_mm": round(resid, 4)}

    holes, matched = check_holes(L.drills, ok["drill"], (dx, dy), L.outline, a.pos_tol)
    res["holes"] = holes
    problems += holes["findings"]
    res["plugged"] = check_plug(ok, matched, (dx, dy), a.plug, a.pos_tol)
    plugged_at = res["plugged"].pop("plugged_at", [])
    if res["plugged"]["result"] in ("FAIL", "UNKNOWN"):
        problems += [(res["plugged"]["result"], f) for f in res["plugged"].get("findings", [])] or \
            [(res["plugged"]["result"], res["plugged"]["detail"])]

    # layers
    box = outline_box(L.outline) if L.outline else pcb_common.box_union([lay.bbox() for lay in src_copper if lay.bbox()])
    fr = Frame((box[0] - 1.0, box[1] - 1.0, box[2] + 1.0, box[3] + 1.0), a.ppm)
    k = int(round(a.tol * a.ppm))
    holes_all = [(s[0], s[1], s[2], s[3]) for s, _ in matched]
    band = None
    if L.outline is not None:
        band = draw(np, L.outline, fr)
        band = dilate(np, band, int(round(OUTLINE_BAND * a.ppm)))
    pairs = []
    okc = ok["copper"]
    if len(okc) != len(src_copper):
        problems.append(("FAIL", f"copper layers: {len(okc)} in JLCPCB's file, {len(src_copper)} in the source"))
    names = ["top"] + [f"inner {i}" for i in range(1, len(src_copper) - 1)] + ["bottom"] if len(src_copper) > 1 else ["top"]
    for i, (lay_s, (n, fname, lay_o)) in enumerate(zip(src_copper, okc)):
        pairs.append((f"copper {names[i]} ({fname})", "copper", 0 < i < len(src_copper) - 1, lay_s, lay_o, None))
    for side in ("top", "bottom"):
        if L.side[side].get("mask") is not None and ok["mask"].get(side) is not None:
            pairs.append((f"mask {side}", "mask", False, L.side[side]["mask"], ok["mask"][side], None))
        elif (L.side[side].get("mask") is None) != (ok["mask"].get(side) is None):
            problems.append(("FAIL", f"mask {side}: present in only one of the two sets"))
        if L.side[side].get("silk") is not None and ok["silk"].get(side) is not None:
            pairs.append((f"silk {side}", "silk", False, L.side[side]["silk"], ok["silk"][side], side))
        elif (L.side[side].get("silk") is None) != (ok["silk"].get(side) is None):
            problems.append(("FAIL", f"silkscreen {side}: present in only one of the two sets"))
    if L.outline is not None and ok["outline"] is not None:
        pairs.append(("outline", "outline", False, L.outline, ok["outline"], None))
    res["layers"] = []
    plated_anchor = [(s, o) for s, o in matched if s[3] is True]
    anchors = [fr.px(s[0], s[1]) for s, _ in plated_anchor]
    lab_s, lab_o = [], []
    for name, kind, inner, lay_s, lay_o, silk_side in pairs:
        A, B = draw(np, lay_s, fr), draw(np, lay_o, fr, (dx, dy))
        okmask = None
        if kind == "silk" and ok["mask"].get(silk_side) is not None:
            okmask = dilate(np, draw(np, ok["mask"][silk_side], fr, (dx, dy)), k)
        ls = sts = None
        if kind == "copper":
            ls, sts = label(np, A)
        r = compare_layer(np, name, kind, inner, A, B, fr, k, holes_all, band, okmask, plugged_at, out, not a.no_pictures,
                          ls, sts)
        res["layers"].append(r)
        problems += [("FAIL", f"{name}: {f}") for f in r["fails"]]
        if kind == "copper":
            lo, _ = label(np, B)
            lab_s.append(np.array([ls[rr, cc] if 0 <= rr < fr.h and 0 <= cc < fr.w else 0 for cc, rr in anchors], np.int64))
            lab_o.append(np.array([lo[rr, cc] if 0 <= rr < fr.h and 0 <= cc < fr.w else 0 for cc, rr in anchors], np.int64))
            del ls, lo
    # nets
    if anchors and lab_s and len(okc) == len(src_copper):
        gs = groups_from(lab_s, len(anchors))
        go = groups_from(lab_o, len(anchors))
        s2o, o2s = {}, {}
        for i in range(len(anchors)):
            s2o.setdefault(gs[i], set()).add(go[i])
            o2s.setdefault(go[i], set()).add(gs[i])
        splits = [g for g, v in s2o.items() if len(v) > 1]
        joins = [g for g, v in o2s.items() if len(v) > 1]
        ex = []
        for g in splits[:MAX_LISTED]:
            hs = [plated_anchor[i][0] for i in range(len(anchors)) if gs[i] == g][:4]
            ex.append("split (an open): the holes at " + ", ".join(f"({h[0]:.2f}, {h[1]:.2f})" for h in hs)
                      + " are joined in the source, not all in JLCPCB's file")
        for g in joins[:MAX_LISTED]:
            hs = [plated_anchor[i][0] for i in range(len(anchors)) if go[i] == g][:4]
            ex.append("joined (a short): the holes at " + ", ".join(f"({h[0]:.2f}, {h[1]:.2f})" for h in hs)
                      + " are apart in the source, together in JLCPCB's file")
        res["nets"] = {"result": "FAIL" if ex else "PASS", "plated_holes": len(anchors),
                       "groups_source": len(s2o), "groups_ok": len(o2s), "splits": len(splits), "joins": len(joins),
                       "findings": ex}
        problems += [("FAIL", f) for f in ex]
    else:
        res["nets"] = {"result": "UNKNOWN", "findings": ["not compared: no plated hole, or the copper layer counts differ"]}
        problems.append(("UNKNOWN", "nets: not compared (no plated hole, or the copper layer counts differ)"))
    if res["proof"]["result"] == "FAIL":
        problems.append(("FAIL", "proof: " + res["proof"]["detail"]))
    return finish(res, problems, out, t0, res["layers"])


def groups_from(labs, n):
    parent = {}

    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for li, arr in enumerate(labs):
        for i in range(n):
            v = int(arr[i])
            if v:
                x, y = find(("h", i)), find(("l", li, v))
                if x != y:
                    parent[x] = y
    return [find(("h", i)) for i in range(n)]


def finish(res, problems, out, t0, layers) -> int:
    fails = [p for v, p in problems if v == "FAIL"]
    unknown = [p for v, p in problems if v == "UNKNOWN"]
    result = "FAIL" if fails else "UNKNOWN" if unknown else "PASS"
    res["result"] = result
    res["fails"], res["unknown"] = fails, unknown
    md = ["# Production file against the frozen upload", "",
          "Script `prodfile_check.py` (references/jlcpcb/after-order.md section 12). Coordinates: the source files' frame, "
          "mm, y up. The size steps it expects are those seen on one order (2026-12); JLCPCB publishes none.", "",
          f"**Result: {result}**" + ("" if result == "PASS" else " (a FAIL or UNKNOWN item is not a pass)"), "",
          "## Files of JLCPCB's file", "", "| File | Read as |", "|---|---|"]
    md += [f"| `{f['file']}` | {f['role']} |" for f in res["ok_files"]]
    if res.get("skipped"):
        md += ["", "Left out: " + ", ".join(f"`{s}`" for s in res["skipped"])]
    md += ["", "## Proof: the uploaded zip inside yg", "", f"{res['proof']['result']}: {res['proof']['detail']}"]
    for z in res["proof"].get("zips", []):
        md.append(f"- `{z.get('zip')}`: " + (z["error"] if "error" in z else
                  f"{z['same']} equal to a frozen file; not in the source: {z['not_in_source'] or 'none'}; "
                  f"missing from the zip: {z['missing_from_zip'] or 'none'}"
                  + (f"; under another name: {len(z['other_name'])}" if z["other_name"] else "")))
    o = res.get("offset")
    md += ["", "## Offset", ""]
    md.append(f"JLCPCB's file + ({o['dx_mm']:.4f}, {o['dy_mm']:.4f}) mm = the source frame; found from {o['how']}; largest "
              f"remaining error on the largest holes {o['residual_mm']:.4f} mm." if o else "Not found: see the findings.")
    h = res.get("holes")
    if h:
        md += ["", "## Holes and slots", "", f"{h['matched']} of {h['source']} in the source have their counterpart in drl "
               f"({h['ok']} there); largest position error {h['worst_mm']:.4f} mm.", "",
               "| Kind | Source mm | Plated (source file) | JLCPCB mm | Step mm | Count | Verdict |", "|---|---|---|---|---|---|---|"]
        md += [f"| {g['kind']} | {g['source_mm']:.3f} | {g['plated']} | {g['ok_mm']:.3f} | {g['step_mm']:+.3f} | {g['count']} | "
               f"{g['verdict']}: {g['why']} |" for g in h["groups"]]
    p = res.get("plugged")
    if p:
        md += ["", "## Plugged vias (sk)", "", f"{p['result']}: {p['detail']}"]
        md += [f"- {f}" for f in p.get("findings", [])[:MAX_LISTED]]
    if layers:
        md += ["", "## Layers (after the offset, beyond the tolerance)", "",
               "| Layer | Result | Only in JLCPCB's file (mm2) | Only in the source (mm2) | Usual changes | Picture |", "|---|---|---|---|---|---|"]
        for r in layers:
            md.append(f"| {r['layer']} | {r['result']} | {r['only_ok_mm2']:.3f} | {r['only_source_mm2']:.3f} | "
                      f"{sum(u['count'] for u in r['usual'])} | `diff_{ri.safe_name(r['layer'])}.png` |")
        for r in layers:
            if r["fails"] or r["usual"]:
                md += ["", f"### {r['layer']}", ""]
                md += [f"- FAIL: {f}" for f in r["fails"][:MAX_LISTED]]
                if len(r["fails"]) > MAX_LISTED:
                    md.append(f"- ... and {len(r['fails']) - MAX_LISTED} more FAIL in prodfile_check.json")
                for u in r["usual"]:
                    first = ", ".join(f"({x:.2f}, {y:.2f})" for x, y in u["at"][:3])
                    md.append(f"- usual, {u['count']} x: {u['what']}; first at {first}")
    n = res.get("nets")
    if n:
        md += ["", "## Copper nets through the plated holes", ""]
        md.append(f"{n['result']}: {n.get('plated_holes', 0)} plated holes; groups {n.get('groups_source', '-')} in the source, "
                  f"{n.get('groups_ok', '-')} in JLCPCB's file; splits {n.get('splits', '-')}, joins {n.get('joins', '-')}."
                  if "plated_holes" in n else f"{n['result']}: " + "; ".join(n["findings"]))
        md += [f"- {f}" for f in n.get("findings", [])[:MAX_LISTED] if "plated_holes" in n]
    md += ["", "## FAIL and UNKNOWN items", ""]
    md += [f"- FAIL: {f}" for f in fails[:3 * MAX_LISTED]] + [f"- UNKNOWN: {u}" for u in unknown[:MAX_LISTED]]
    if not fails and not unknown:
        md.append("None.")
    md += ["", "Not checked here: the paste layers, the drill maps and the job file (no counterpart in ok), V-cuts against "
           "the order, the silkscreen's words, JLCPCB's json record of the options (read it by hand).", "",
           f"Done in {time.monotonic() - t0:.0f} s."]
    kicad_io.atomic_write(os.path.join(out, "prodfile_check.md"), pcb_common.scrub("\n".join(md) + "\n"))
    kicad_io.atomic_write(os.path.join(out, "prodfile_check.json"), json.dumps(pcb_common.scrub(res), indent=1) + "\n")
    print(f"{result}: {len(fails)} FAIL, {len(unknown)} UNKNOWN -> {os.path.join(out, 'prodfile_check.md')}")
    for f in (fails + unknown)[:15]:
        print("  ", f[:200])
    return 0 if result == "PASS" else 1


if __name__ == "__main__":
    sys.exit(kicad_io.run_main(main))
