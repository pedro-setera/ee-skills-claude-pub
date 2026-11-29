"""Corners of the copper on the SAVED board: acute corners of the bare board at the tracks, and doubled tracks.

What it checks (every copper layer, every net; on the saved board, after the last copper change and the refill)
    acute corners  The copper of one net on one layer (tracks, arcs, vias, pads and the zone fill, merged into one
                   outline) leaves bare board around it. Every corner of that bare board sharper than the limit,
                   where a track's edge takes part, is a FAIL: a narrow wedge or slot where etchant and dirt
                   collect, a sliver. Measured on the real copper shapes, track widths and round ends included, so
                   a wedge that a pad, another track or the pour fills is no finding, and the corner such copper
                   leaves at its own edge is measured instead. A corner's sides are measured over 0.05 mm, about
                   the copper's thickness: finer detail does not survive etching, so a small round end that curves
                   away opens its corner, while a wedge cut off a few micrometres from its tip stays a wedge.
                   Limits: min_angle (90 degrees) where two tracks meet; entry_min (45 degrees) where a track meets
                   the edge of a pad or of the pour (a 45-degree fan-out is common and harmless with today's
                   etching; under 45 it is a sliver).
    via rings      a bare corner between a track and a via ring is listed, not failed: the round ring opens away
                   from the track, routers leave one at nearly every fan-out jog, and teardrops fill them.
    doubled        a track drawn twice (two tracks of one net with the same two ends: a duplicate), or two track
                   ends that meet at 0 degrees with one running back along the other (a fold-back). The merged
                   outline cannot show these, so they are found from the track list. Always a FAIL, pour or not:
                   router debris that hides how the net is really joined and can hide a stub. KiCad's Edit >
                   Cleanup Tracks & Vias removes most of it.
    covered        an acute corner between tracks and pads that the zone fill of its own net fills is reported as
                   filled by the pour (with its place and angle) and does not fail.
    centre lines   the angles where track centre lines meet are counted per layer (straight 180, mitre 135, right
                   angle 90, other obtuse, acute). A centre-line angle under the limit that leaves no acute bare
                   corner (its tip lies inside a pad, another track or the pour) is listed with what fills it, so
                   the result can be compared with a scan of centre lines.

Why it exists (real failures, told without names)
    A finished board passed every check at the end of the layout: rule check clean with schematic parity, fill
    check, return-path check, and the designer had looked at every review image, the copper plots of every layer
    among them. It still had acute or doubled track corners: tracks drawn twice at different widths, acute
    corners on supplies and outputs, and a pocket of bare board closed in by two supply tracks and a row of pads.
    The rule asks for them to be found and removed after routing; nothing measured them. A sub-millimetre corner
    cannot be judged on a whole-board picture, the clean-up script after the router does not look at angles, and
    the project's own rebuild script ran after the router stage and never cleaned anything. A number on the check
    page closes that gap: this script, run after the LAST copper change.

What 90-degree corners are (a sentence for a user who asks)
    Harmless below RF and very fast edges, and not an etching problem with today's processes; they are counted,
    not failed. The acute ones (under 90 degrees) are the real defect: a narrow wedge of bare board where etchant
    and dirt collect, a sliver, a hidden stub. RF lines have their own rules on corners (`references/pcb-rules/rf.md`).

Usage
    python -I corner_check.py --project <board folder>              results in <project>/out/corner_check.md
    python -I corner_check.py <board.kicad_pcb> --out <folder>      a board without a board folder
    It runs in KiCad's Python (started for you), on a private copy of the board. Results: corner_check.md and
    corner_check.json. The zone fills are read as saved: refill and save before the check.

board.toml keys (all optional; without them the defaults apply and are printed)
    [corners]
    min_angle = 90.0          # degrees: a bare corner between two tracks under this is a FAIL
    entry_min = 45.0          # degrees: a bare corner where a track meets a pad's or the pour's edge, under this
    tolerance_deg = 2.0       # degrees: a measured 88.5 is a right angle, 133.5 a mitre (drawing grid, round
                              # ends measured on polygons)
    join_mm = 0.001           # mm: track ends closer than this meet at one point
    layers = ["F.Cu"]         # copper layers to check (default: every copper layer)

Exit codes
    0  PASS: no acute bare corner at a track and no doubled track
    1  FAIL: at least one (listed with kind, net, layer, position and angle)
    2  CANNOT RUN: KiCad's Python not found, unreadable board, a layer of board.toml that is not on the board

Not checked here: corners of the bare board where no track takes part (between pads, or at the edge of the pour
alone: KiCad's minimum width and fill settings handle those); RF corner rules; whether a 90-degree corner should
be a mitre (a style choice); acute gaps between copper of different nets (the clearance rule of the rule check
covers those). Fix each FAIL by hand or by script, save, refill, and run this check again: the result counts
only for the board it names by checksum.
"""

from __future__ import annotations

import sys
sys.dont_write_bytecode = True     # no __pycache__ in the skill folder, however this file is started

import math
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import kicad_io  # noqa: E402
import pcb_common  # noqa: E402

DEFAULTS = {"min_angle": 90.0, "entry_min": 45.0, "tolerance_deg": 2.0, "join_mm": 0.001, "layers": []}
MAX_LISTED = 200
DOUBLED_DEG = 1.0          # two tracks closer than this in direction lie along each other: doubled, not a wedge
SHAPE_ERR_MM = 0.00001     # round ends and pad corners as polygons: at most 10 nm inside the true curve
EDGE_MM = 0.05             # a corner's sides are measured over this length, about the copper's thickness: finer
                           # detail does not survive etching, so a small round end that curves away opens its corner
ON_MM = 0.002              # a corner lies on the edge of an item when it is this close to it
PROBE_MM = 0.001           # inside the corner, along its bisector, to tell bare board from copper
NEAR_MM = 1.0              # a centre-line corner this close to a bare corner is named in its note


# ---- plane geometry, in mm ---------------------------------------------------------------------------------------
def _unit(dx: float, dy: float):
    n = math.hypot(dx, dy)
    return (dx / n, dy / n) if n > 1e-12 else None


def _ang(u, v) -> float:
    """Angle in degrees, 0..180, between two unit vectors."""
    c = max(-1.0, min(1.0, u[0] * v[0] + u[1] * v[1]))
    return math.degrees(math.acos(c))


def _heading(u) -> float:
    return math.degrees(math.atan2(u[1], u[0])) % 360.0


def _neg(u):
    return (-u[0], -u[1])


def _circle(ax, ay, bx, by, cx, cy):
    """Centre of the circle through three points, or None when they are in a line."""
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < 1e-12:
        return None
    ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / d
    uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / d
    return ux, uy


def _arc_points(s, m, e, n=24):
    c = _circle(s[0], s[1], m[0], m[1], e[0], e[1])
    if c is None:
        return [s, e]
    r = math.hypot(s[0] - c[0], s[1] - c[1])
    a0 = math.atan2(s[1] - c[1], s[0] - c[0])
    am = math.atan2(m[1] - c[1], m[0] - c[0])
    a1 = math.atan2(e[1] - c[1], e[0] - c[0])
    span = (a1 - a0) % (2 * math.pi)
    if not ((am - a0) % (2 * math.pi) <= span):          # the arc runs the other way round
        span -= 2 * math.pi
    return [(c[0] + r * math.cos(a0 + span * i / n), c[1] + r * math.sin(a0 + span * i / n)) for i in range(n + 1)]


def _seg_dist(p, a, b) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    if L2 < 1e-18:
        return math.hypot(p[0] - a[0], p[1] - a[1])
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def _line_dist(p, pts) -> float:
    return min(_seg_dist(p, pts[k], pts[k + 1]) for k in range(len(pts) - 1))


def _perp_toward(u, v):
    """The unit normal of u on the side of v."""
    n = (-u[1], u[0])
    return n if n[0] * v[0] + n[1] * v[1] >= 0 else (u[1], -u[0])


def _meet(p, u, q, v):
    """Where the lines p + s*u and q + t*v meet, or None when they are parallel."""
    den = u[0] * v[1] - u[1] * v[0]
    if abs(den) < 1e-12:
        return None
    s = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / den
    return p[0] + s * u[0], p[1] + s * u[1]


def _tip(v, u1, w1, u2, w2):
    """Tip of the wedge between two tracks that leave the point v in the directions u1 and u2 (widths w1, w2):
    where their inner edges meet."""
    n1, n2 = _perp_toward(u1, u2), _perp_toward(u2, u1)
    m = _meet((v[0] + n1[0] * w1 / 2, v[1] + n1[1] * w1 / 2), u1, (v[0] + n2[0] * w2 / 2, v[1] + n2[1] * w2 / 2), u2)
    return m or v


def _past(tip, u1, u2, d):
    bis = _unit(u1[0] + u2[0], u1[1] + u2[1])
    return tip if bis is None else (tip[0] + bis[0] * d, tip[1] + bis[1] * d)


# ---- the board ---------------------------------------------------------------------------------------------------
class Copper:
    """The tracks, pads, vias and zone fills of one board, read through pcbnew, in mm."""

    def __init__(self, board):
        import pcbnew
        self.p = pcbnew
        self.board = board                  # keep the board alive: the items and fills below belong to it
        mm = pcbnew.ToMM
        self.err = pcbnew.FromMM(SHAPE_ERR_MM)
        self.cu = list(board.GetEnabledLayers().CuStack())
        self.name = {lid: str(board.GetLayerName(lid)) for lid in self.cu}
        self.lid = {n: lid for lid, n in self.name.items()}
        self.alias = {str(pcbnew.LayerName(lid)): self.name[lid] for lid in self.cu}
        self.tracks, self.vias, self.pads = [], [], []
        for t in board.GetTracks():
            cls = t.GetClass()
            net = str(t.GetNetname())
            if cls == "PCB_VIA":
                q = t.GetPosition()
                try:
                    d = mm(t.GetWidth(pcbnew.F_Cu))
                except TypeError:
                    d = mm(t.GetWidth())
                self.vias.append({"x": mm(q.x), "y": mm(q.y), "r": d / 2, "net": net, "obj": t,
                                  "layers": [self.name[lid] for lid in self.cu if t.IsOnLayer(lid)]})
                continue
            lid = t.GetLayer()
            if lid not in self.name:
                continue
            s, e = t.GetStart(), t.GetEnd()
            S, E = (mm(s.x), mm(s.y)), (mm(e.x), mm(e.y))
            centre = None
            if cls == "PCB_ARC":
                m = t.GetMid()
                M = (mm(m.x), mm(m.y))
                pts = _arc_points(S, M, E)
                centre = _circle(S[0], S[1], M[0], M[1], E[0], E[1])
            else:
                pts = [S, E]
            if len(pts) == 2 and math.hypot(E[0] - S[0], E[1] - S[1]) < 1e-6:
                continue
            self.tracks.append({"i": len(self.tracks), "net": net, "layer": self.name[lid], "w": mm(t.GetWidth()),
                                "pts": pts, "arc": cls == "PCB_ARC", "c": centre, "obj": t, "lid": lid})
        self.by_nl: dict[tuple, list] = {}
        for t in self.tracks:
            self.by_nl.setdefault((t["net"], t["layer"]), []).append(t)
        for f in board.GetFootprints():
            for pad in f.Pads():
                for lid in self.cu:
                    if not pad.IsOnLayer(lid):
                        continue
                    ps = pcbnew.SHAPE_POLY_SET()
                    pad.TransformShapeToPolygon(ps, lid, 0, self.err, pcbnew.ERROR_INSIDE)
                    if ps.OutlineCount():
                        self.pads.append({"ref": str(f.GetReference()), "num": str(pad.GetNumber()),
                                          "net": str(pad.GetNetname()), "layer": self.name[lid], "poly": ps})
        self.fills: dict[tuple, list] = {}
        for z in board.Zones():
            if z.GetIsRuleArea():
                continue
            net = str(z.GetNetname())
            for lid in self.cu:
                if z.IsOnLayer(lid):
                    fp = z.GetFilledPolysList(lid)
                    if fp.OutlineCount():
                        self.fills.setdefault((net, self.name[lid]), []).append(fp)

    def layer_name(self, name: str):
        return name if name in self.lid else self.alias.get(name)

    def _v(self, x, y):
        return self.p.VECTOR2I(self.p.FromMM(x), self.p.FromMM(y))

    def union(self, net: str, layer: str, with_fill: bool):
        """All copper of the net on the layer as one polygon set."""
        pcbnew, lid = self.p, self.lid[layer]
        u = pcbnew.SHAPE_POLY_SET()
        for t in self.by_nl.get((net, layer), []):
            t["obj"].TransformShapeToPolygon(u, lid, 0, self.err, pcbnew.ERROR_INSIDE)
        for q in self.vias:
            if q["net"] == net and layer in q["layers"]:
                q["obj"].TransformShapeToPolygon(u, lid, 0, self.err, pcbnew.ERROR_INSIDE)
        for p in self.pads:
            if p["net"] == net and p["layer"] == layer:
                u.Append(p["poly"])
        if with_fill:
            for fp in self.fills.get((net, layer), []):
                u.Append(fp)
        out = pcbnew.SHAPE_POLY_SET()
        out.BooleanAdd(u)                   # merged: overlaps gone, one outline per island, holes kept
        return out

    def at(self, net: str, layer: str, x: float, y: float) -> dict:
        """What copper of the net has its edge at the point (the point lies on the merged outline)."""
        acc = self.p.FromMM(ON_MM)
        v = self._v(x, y)
        tracks = [t for t in self.by_nl.get((net, layer), []) if _line_dist((x, y), t["pts"]) <= t["w"] / 2 + ON_MM]
        vias = [q for q in self.vias if q["net"] == net and layer in q["layers"]
                and math.hypot(x - q["x"], y - q["y"]) <= q["r"] + ON_MM]
        pads = [p for p in self.pads if p["net"] == net and p["layer"] == layer and p["poly"].Contains(v, -1, acc)]
        pour = any(fp.Contains(v, -1, acc) for fp in self.fills.get((net, layer), []))
        return {"tracks": tracks, "vias": vias, "pads": pads, "pour": pour}

    def covered_by(self, net: str, layer: str, x: float, y: float, skip=()) -> str:
        """'' unless the point lies inside copper of the net on the layer (other than the tracks in skip)."""
        v = self._v(x, y)
        for fp in self.fills.get((net, layer), []):
            if fp.Contains(v):
                return "the pour"
        for p in self.pads:
            if p["net"] == net and p["layer"] == layer and p["poly"].Contains(v):
                return f"pad {p['ref']}.{p['num']}"
        for q in self.vias:
            if q["net"] == net and layer in q["layers"] and math.hypot(x - q["x"], y - q["y"]) < q["r"]:
                return "a via"
        for t in self.by_nl.get((net, layer), []):
            if t["i"] not in skip and _line_dist((x, y), t["pts"]) < t["w"] / 2:
                return "another track"
        return ""


def bare_corners(U, limit: float):
    """Corners of the bare board sharper than limit (degrees) on the outline of the copper U:
    [(point, angle, bisector into the bare corner)]."""
    import pcbnew
    mm = pcbnew.ToMM
    out = []
    for i in range(U.OutlineCount()):
        for ch in [U.Outline(i)] + [U.Hole(i, j) for j in range(U.HoleCount(i))]:
            n = ch.PointCount()
            pts = [(mm(ch.CPoint(k).x), mm(ch.CPoint(k).y)) for k in range(n)]
            if n > 1 and pts[0] == pts[-1]:
                pts.pop()
                n -= 1
            if n < 3:
                continue
            for k in range(n):
                v = pts[k]

                def far(step):
                    for s in range(1, n):
                        q = pts[(k + step * s) % n]
                        if math.hypot(q[0] - v[0], q[1] - v[1]) >= EDGE_MM:
                            return _unit(q[0] - v[0], q[1] - v[1])
                    return None
                d1, d2 = far(-1), far(1)
                if d1 is None or d2 is None:
                    continue
                th = _ang(d1, d2)
                if th >= limit:
                    continue
                bis = _unit(d1[0] + d2[0], d1[1] + d2[1])
                if bis is None:
                    continue
                pr = (v[0] + bis[0] * PROBE_MM, v[1] + bis[1] * PROBE_MM)
                if U.Contains(pcbnew.VECTOR2I(pcbnew.FromMM(pr[0]), pcbnew.FromMM(pr[1]))):
                    continue                                # copper inside the sharp angle: a spike, not a wedge
                out.append((v, th, bis))
    kept = []                                               # one corner seen from several close vertices: the sharpest
    for c in sorted(out, key=lambda c: c[1]):
        if all(math.hypot(c[0][0] - k[0][0], c[0][1] - k[0][1]) >= EDGE_MM for k in kept):
            kept.append(c)
    return kept


def _end_dirs(t):
    """The two ends of a track with the direction in which the track leaves each end (unit vectors; for an arc
    the exact tangent, not the first chord)."""
    pts = t["pts"]
    out = []
    for a, b in ((pts[0], pts[1]), (pts[-1], pts[-2])):
        u = _unit(b[0] - a[0], b[1] - a[1])
        if u is None:
            continue
        c = t.get("c")
        if c is not None:
            tg = _unit(-(a[1] - c[1]), a[0] - c[0])
            if tg is not None:
                u = tg if tg[0] * u[0] + tg[1] * u[1] >= 0 else _neg(tg)
        out.append((a, u))
    return out


def _clusters(ends, join):
    """Groups of track ends closer than join to the first end of their group."""
    cell = join * 2
    bins: dict[tuple, list] = {}
    groups: list[list] = []
    for e in ends:
        kx, ky = int(math.floor(e[0][0] / cell)), int(math.floor(e[0][1] / cell))
        home = None
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for gi in bins.get((kx + dx, ky + dy), []):
                    g0 = groups[gi][0][0]
                    if math.hypot(e[0][0] - g0[0], e[0][1] - g0[1]) <= join:
                        home = gi
                        break
                if home is not None:
                    break
            if home is not None:
                break
        if home is None:
            groups.append([e])
            bins.setdefault((kx, ky), []).append(len(groups) - 1)
        else:
            groups[home].append(e)
    return groups


# ---- the check ---------------------------------------------------------------------------------------------------
def centre_lines(ts, L, join, cnt, res, layer, net):
    """Duplicates and fold-backs (FAIL), overlaps (listed), and the centre-line angles (counted); returns the
    centre-line wedges under min_angle as [(kind, vertex, angle, tip, widths, track numbers)]."""
    tol, amin = L["tolerance_deg"], L["min_angle"]
    wedges = []

    def row(kind, p, angle, widths, note=""):
        return {"kind": kind, "layer": layer, "net": net, "x": round(p[0], 4), "y": round(p[1], 4),
                "angle": round(angle, 1), "widths": sorted({round(w, 3) for w in widths}), "note": note}

    same: dict[tuple, list] = {}
    for t in ts:
        if not t["arc"]:
            a, b = t["pts"][0], t["pts"][-1]
            same.setdefault(tuple(sorted([(round(a[0] / join), round(a[1] / join)),
                                          (round(b[0] / join), round(b[1] / join))])), []).append(t)
    dup: set = set()
    for grp in same.values():
        if len(grp) > 1:
            ids = [t["i"] for t in grp]
            dup.update(frozenset((i, j)) for i in ids for j in ids if i < j)
            a, b = grp[0]["pts"][0], grp[0]["pts"][-1]
            res["fails"].append(row("duplicate", a, 0.0, [t["w"] for t in grp],
                                    f"drawn {len(grp)} times, to {b[0]:.3f}, {b[1]:.3f}"))
    ends = [(p, u, t["i"], t["w"]) for t in ts for p, u in _end_dirs(t)]
    for g in _clusters(ends, join):
        if len(g) < 2:
            continue
        if len(g) > 2:
            cnt["junctions"] += 1
        order = sorted(g, key=lambda e: _heading(e[1]))
        pairs = [(order[0], order[1])] if len(order) == 2 else \
            [(order[k], order[(k + 1) % len(order)]) for k in range(len(order))]
        for a, b in pairs:
            if frozenset((a[2], b[2])) in dup:
                continue                                    # reported once as a duplicate
            gap = _ang(a[1], b[1]) if len(order) == 2 else (_heading(b[1]) - _heading(a[1])) % 360.0
            if gap >= amin - tol:
                if len(order) == 2:
                    key = "straight_180" if abs(gap - 180) <= tol else "mitre_135" if abs(gap - 135) <= tol \
                        else "right_90" if abs(gap - 90) <= tol else "other_obtuse"
                    cnt[key] += 1
                continue
            if gap < DOUBLED_DEG:                           # once per point, however many ends run back there
                if not any(r["kind"] == "fold-back" and abs(r["x"] - a[0][0]) < 1e-3 and abs(r["y"] - a[0][1]) < 1e-3
                           and r["net"] == net and r["layer"] == layer for r in res["fails"]):
                    res["fails"].append(row("fold-back", a[0], gap, [a[3], b[3]], "one track runs back along the other"))
                continue
            cnt["acute_centre_lines"] += 1
            wedges.append(("junction" if len(order) > 2 else "corner", a[0], gap,
                           _tip(a[0], a[1], a[3], b[1], b[3]), (a[3], b[3]), {a[2], b[2]}, (a[1], b[1])))
    for p, u, ti, w in ends:                                # an end on the middle of another track: a branch
        for t in ts:
            if t["i"] == ti or frozenset((ti, t["i"])) in dup:
                continue
            pts = t["pts"]
            if math.hypot(p[0] - pts[0][0], p[1] - pts[0][1]) <= join or \
                    math.hypot(p[0] - pts[-1][0], p[1] - pts[-1][1]) <= join:
                continue                                    # at the other track's end: a corner, above
            for k in range(len(pts) - 1):
                if _seg_dist(p, pts[k], pts[k + 1]) > join:
                    continue
                tr = _unit(pts[k + 1][0] - pts[k][0], pts[k + 1][1] - pts[k][1])
                if tr is None:
                    break
                cnt["branches"] += 1
                g1 = _ang(u, tr)                            # the branch makes g1 and 180 - g1 with the trunk
                g = min(g1, 180.0 - g1)
                if g < DOUBLED_DEG:
                    cnt["overlaps"] += 1
                    res["listed"].append(row("overlap", p, g, [w, t["w"]], "an end lies along another track of its net"))
                elif g < amin - tol:
                    cnt["acute_centre_lines"] += 1
                    side = tr if g1 < 90 else _neg(tr)
                    wedges.append(("branch", p, g, _tip(p, u, w, side, t["w"]), (w, t["w"]), {ti, t["i"]}, (u, side)))
                break
    return wedges


def check(C: Copper, L, layers: list) -> dict:
    tol, amin, emin, join = L["tolerance_deg"], L["min_angle"], L["entry_min"], max(L["join_mm"], 1e-6)
    res: dict = {"fails": [], "covered": [], "listed": [], "counts": {}}
    for layer in layers:
        cnt = {"tracks": 0, "arcs": 0, "straight_180": 0, "mitre_135": 0, "right_90": 0, "other_obtuse": 0,
               "acute_centre_lines": 0, "junctions": 0, "branches": 0, "overlaps": 0, "acute_bare": 0,
               "covered_by_pour": 0, "via_corners": 0}
        on_layer = [t for t in C.tracks if t["layer"] == layer]
        cnt["tracks"] = len(on_layer)
        cnt["arcs"] = sum(1 for t in on_layer if t["arc"])
        nets: dict[str, list] = {}
        for t in on_layer:
            nets.setdefault(t["net"], []).append(t)
        for net, ts in sorted(nets.items()):
            wedges = centre_lines(ts, L, join, cnt, res, layer, net)
            found = []
            for with_fill in (True, False):
                U = C.union(net, layer, with_fill)
                for v, th, bis in bare_corners(U, amin - tol):
                    at = C.at(net, layer, v[0], v[1])
                    if not at["tracks"]:
                        continue                            # no track takes part: not this check's business
                    via = len(at["tracks"]) < 2 and bool(at["vias"])
                    limit = amin if len(at["tracks"]) >= 2 or via else emin
                    if th >= limit - tol or (via and not with_fill):
                        continue
                    if not with_fill:
                        pr = (v[0] + bis[0] * PROBE_MM, v[1] + bis[1] * PROBE_MM)
                        if not any(fp.Contains(C._v(*pr)) for fp in C.fills.get((net, layer), [])):
                            continue                        # not filled by the pour: found above already
                    what = " / ".join([f"track {t['w']:g}" for t in at["tracks"]] + ["via" for _ in at["vias"]] +
                                      [f"pad {p['ref']}.{p['num']}" for p in at["pads"]] +
                                      (["pour edge"] if at["pour"] and with_fill else []))
                    near = min(wedges, key=lambda w: math.hypot(w[3][0] - v[0], w[3][1] - v[1]), default=None)
                    note = what
                    if near is not None and math.hypot(near[3][0] - v[0], near[3][1] - v[1]) <= NEAR_MM:
                        note += (f"; centre lines: {near[0]} of {near[2]:.1f} deg at {near[1][0]:.3f}, "
                                 f"{near[1][1]:.3f}")
                    kind = ("track to track" if len(at["tracks"]) >= 2 else "track to via" if at["vias"]
                            else "track into pad" if at["pads"] else "track into pour" if at["pour"] else "track edge")
                    r = {"kind": kind, "layer": layer, "net": net, "x": round(v[0], 4), "y": round(v[1], 4),
                         "angle": round(th, 1), "widths": sorted({round(t["w"], 3) for t in at["tracks"]}),
                         "note": note}
                    if any(math.hypot(f[0] - v[0], f[1] - v[1]) < EDGE_MM for f in found):
                        continue                            # the same corner again (two outlines touch there)
                    found.append(v)
                    if via:                                 # a round ring opens away from the track: listed only
                        cnt["via_corners"] += 1
                        r["note"] += "; a via ring opens away from the track (teardrops fill it)"
                        res["listed"].append(r)
                    elif with_fill:
                        cnt["acute_bare"] += 1
                        res["fails"].append(r)
                    else:
                        cnt["covered_by_pour"] += 1
                        r["covered_by"] = "the pour"
                        res["covered"].append(r)
            for kind, vtx, ang, tip, ws, ids, dirs in wedges:
                if any(math.hypot(tip[0] - f[0], tip[1] - f[1]) <= max(ws) + 0.05 for f in found):
                    continue                                # its bare corner is listed above
                what = C.covered_by(net, layer, tip[0], tip[1], skip=ids) or \
                    C.covered_by(net, layer, *_past(tip, dirs[0], dirs[1], 0.02), skip=ids)
                res["listed"].append({"kind": f"centre-line {kind}", "layer": layer, "net": net,
                                      "x": round(vtx[0], 4), "y": round(vtx[1], 4), "angle": round(ang, 1),
                                      "widths": sorted({round(w, 3) for w in ws}),
                                      "note": "no acute bare corner: " + (f"its tip lies inside {what}" if what else
                                              "copper of its net cuts the wedge off before it narrows")})
        res["counts"][layer] = cnt
    return res


# ---- the report --------------------------------------------------------------------------------------------------
def _rows(rows) -> list[str]:
    if not rows:
        return ["None."]
    head = "| Kind | Layer | Net | x | y | Angle (deg) | Track width(s) (mm) | Note |"
    out = [head, "|---|---|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: (r["layer"], r["net"], r["x"], r["y"]))[:MAX_LISTED]:
        out.append(f"| {r['kind']} | {r['layer']} | {r['net'] or '(no net)'} | {r['x']:.3f} | {r['y']:.3f} | "
                   f"{r['angle']:g} | {', '.join(f'{w:g}' for w in r['widths'])} | {r.get('note', '')} |")
    if len(rows) > MAX_LISTED:
        out.append(f"| ... | {len(rows) - MAX_LISTED} more in corner_check.json | | | | | | |")
    return out


def main(argv: list[str]) -> int:
    ap = pcb_common.io_parser("Corners of the copper on the saved board: acute corners of the bare board at the "
                              "tracks, and doubled tracks.", epilog="Exit codes: 0 pass, 1 findings, 2 could not run.")
    a = ap.parse_args(argv)
    kicad_io.need_kicad_python()
    pcb_common.quiet_wx()
    job = pcb_common.resolve(a)
    L = pcb_common.Limits(job.cfg("corners"), DEFAULTS)
    md = pcb_common.header("Corners of the copper", job, "corner_check.py")
    data = {"script": "corner_check.py", "board": os.path.basename(job.board), "sha256": kicad_io.sha256(job.board),
            "limits": L.to_dict()}
    with pcb_common.work_copy(job.board, "corner-check-") as copy:
        C = Copper(kicad_io.load_board(copy))
    layers = []
    for n in list(L["layers"] or []):
        ln = C.layer_name(str(n))
        if ln is None:
            raise kicad_io.KicadIOError(f"layer {n} of [corners] layers is not a copper layer of this board")
        layers.append(ln)
    layers = layers or [C.name[lid] for lid in C.cu]
    res = check(C, L, layers)
    fails, covered, listed = res["fails"], res["covered"], res["listed"]
    verdict = pcb_common.verdict(len(fails))
    md += ["Settings:", ""] + L.table() + ["",
           f"**Result: {verdict}.** {len(fails)} to fix; {len(covered)} acute corner(s) filled by the pour of their "
           f"net; {len(listed)} listed, not failed. Coordinates: KiCad's, in mm.", "",
           "## Counts per layer", "",
           "Centre lines: where track centre lines meet. Bare corners: corners of the bare board at the real copper "
           "outline (what fails).", "",
           "| Layer | Tracks | Arcs | Straight (180) | Mitre (135) | Right angle (90) | Other obtuse | Acute centre lines | "
           "Junctions (3+ ends) | Branches | Overlaps | Acute bare corners | Filled by the pour |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for ly, c in res["counts"].items():
        md.append(f"| {ly} | {c['tracks']} | {c['arcs']} | {c['straight_180']} | {c['mitre_135']} | {c['right_90']} | "
                  f"{c['other_obtuse']} | {c['acute_centre_lines']} | {c['junctions']} | {c['branches']} | "
                  f"{c['overlaps']} | {c['acute_bare']} | {c['covered_by_pour']} |")
    md += ["", "Right angles and mitres are only counted: below RF and very fast edges they are harmless, and not an "
           "etching problem with today's processes. RF lines follow `references/pcb-rules/rf.md`.", "",
           f"## To fix (FAIL): doubled tracks; bare corners under {L['min_angle']:g} degrees between tracks (or a track "
           f"and a via), under {L['entry_min']:g} degrees where a track meets a pad or the pour", ""] + _rows(fails) + \
          ["", "## Filled by the pour of the same net (not failed)", ""] + _rows(covered) + \
          ["", "## Listed, not failed", ""] + _rows(listed) + \
          ["", "Fix each FAIL: delete the second copy of a duplicate and the piece of a fold-back that runs back (KiCad: "
           "Edit > Cleanup Tracks & Vias does most of it); redraw an acute corner at 90 or 135 degrees, bring a branch "
           "in square, enter a pad or pour square to its edge, and do not let a track's round end sit half over "
           "another track's edge. Then save, refill, and run this check again: it counts only for the board named "
           "by the checksum above."]
    data.update({"result": verdict, "fails": fails, "covered": covered, "listed": listed, "counts": res["counts"],
                 "layers": layers})
    out_md, _ = pcb_common.write_result(job.out, "corner_check", md, data)
    print(f"corner check: {verdict} - {len(fails)} to fix, {len(covered)} filled by the pour, {len(listed)} listed; "
          f"{out_md}")
    return 1 if fails else 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except kicad_io.KicadIOError as e:
        print(f"CANNOT RUN: {e}", file=sys.stderr)
        sys.exit(2)
