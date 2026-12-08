"""Every opening against the part that goes through it: one table from the model, the gap per side after the coat.

What it does
    Reads the features file of every sheet part of mech.toml (`<out>/drawings/<part>.features.json`, written by
    sheet_features.py from the EXPORTED STEP) and lists every through-cut of every panel: holes, slots, rectangular and
    free cut-outs, hole patterns, hardware holes. The `[[openings.item]]` tables of mech.toml name the part that goes
    through each opening, its size where it passes the sheet and where that size comes from. Openings of parts that are
    not sheet metal (printed, machined) are listed in the same tables with their hole read from the model.
    Writes, under <out>/openings/:
      OPENINGS.md        the table: opening | part | hole as drawn | hole after the coat | part size and its source |
                         gap per side after the coat | verdict | reason
      closeups.json      one close-up per sheet opening (centre on the panel, outward normal, picture up, frame size) for
                         `views.py --closeups`
      annotate/*.toml    two annotate specs per close-up (straight on and tilted): the hole after the coat (blue) and the
                         part's outline (red) drawn on the picture, the gaps and the verdict beside them
    With --sheet (after views.py --closeups and annotate.py --dest <out>/openings/annotated): openings_sheet.png, every
    annotated close-up small with its name, for the user; it fails when a close-up is missing or older than the list.
    Rows (out/checks/openings.json):
      OP-FILE-<part>     the features file exists and was read from the STEP that is on disk now
      OP-<part>-<id>     one per opening: a part is named, its size has a source, the gap per side after the coat lies
                         in the allowed range (clear fit: 0.2 .. 1.0 mm; tight fit: 0.1 .. 0.2 mm as drawn and never
                         below 0 after the coat), a gap outside the default range has a written reason
      OP-ENTRY-<n>       an [[openings.item]] that names no opening of the model, or misses a key
      OP-SHEET-<name>    (--sheet) the annotated close-ups exist and are newer than closeups.json
    Hardware holes that sheet_features.py matched to [[sheet.hardware]] are listed with their code (not applicable:
    sheet_dfm.py checks them). A vent is named with mates = "air" and is listed without a gap.

Why it exists (the real failure, told without names)
    A printed box had a shallow recess round a USB-C plug's overmould with a nose-sized slot inside it. When the design
    moved to folded sheet metal the recess outline became the through-hole, several millimetres larger than the
    receptacle's nose on every side, with the receptacle set back so the plug could reach it. It went through two revisions,
    every render, every review and a sample order; the documents even called the gap "accepted". Nobody compared the hole
    with the part that goes through it. A lamp hole was also drawn far larger than its lens where a tight fit was wanted.
    A list made from the model, one row per opening with the part named and the gap computed, cannot skip a hole.

Usage
    python -I openings.py [--project <mech folder>] [--out DIR]
    python -I openings.py --sheet [--project <mech folder>] [--out DIR]
        --sheet   make openings_sheet.png from <out>/openings/annotated/ (run views.py --closeups <out>/openings/closeups.json
                  and annotate.py <out>/openings/annotate/*.toml --dest <out>/openings/annotated first)

Config keys (mech.toml)
    [openings] coat = 0.2            # what the coat takes off a hole's diameter or width (SM-13; default 0: raw parts)
               gap_min = 0.2, gap_max = 1.0     # clearance fit, per side, after the coat
               tight = [0.1, 0.2]   # tight fit (a lamp lens: lens + about 0.3), per side AS DRAWN; after the coat >= 0
               frame = 3.0          # close-up frame = this x the opening's largest size (a hole pattern: 1.4 x its
                                    #   extent), kept within 12 .. 150 mm
               tilt_deg = 30        # the second close-up's angle (0 = none)
    [openings.part_coat] lid = 0.2, bracket = 0.0      # per part, over `coat`
    [[openings.item]]
        id = "tray:FR-C1"           # <sheet part>:<feature id of sheet_features / the drawing>, or a list of them
        mates = "USB-C receptacle nose (J3)"      # what goes through; "air" for a vent
        size = [9.0, 3.3]           # the part where it passes the sheet: [width along the panel's X, height along Y],
                                    #   or one number = a diameter (a lens, a thread, a screw)
        from = "receptacle maker's drawing, nose outline"  # where the size comes from (no number without a source)
        offset = [0.0, 0.0]         # optional: the part's centre minus the opening's centre, panel X and Y
        fit = "clear"               # clear (default) | tight
        gap = [0.1, 0.5]            # optional: another range per side after the coat; needs a reason
        reason = "screw clearance hole, ISO 273 medium"   # why the gap is outside the default range: a physical reason.
                                    #   "as before", "same as", "previous", "unchanged", "drawn as", "legacy" or any
                                    #   form of "accept" is not a reason, and neither is a reason of fewer than 4 words
        coat = 0.0                  # optional, over the part's coat
    An opening of a part with no features file (printed, machined): id = "<part>:<your name>", plus
        hole = [w, h] or d, hole_from = "<the model's file and function, or the section picture>"

Exit codes
    0 every opening is listed with its part and every row passes   1 a row failed
    2 could not run (no features file, nothing to list, no pictures for --sheet)
"""

from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import argparse
import json
import math
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mech_common as mc  # noqa: E402

WEAK = ("as before", "same as", "previous", "unchanged", "drawn as", "legacy", "accept")
EPS = 1e-6


def _f(x) -> str:
    return f"{x:.2f}"


def _size_text(s) -> str:
    if isinstance(s, (int, float)):
        return f"d {float(s):g}"
    return f"{float(s[0]):g} x {float(s[1]):g}"


def weak_reason(text: str) -> str | None:
    """None when `text` reads as a reason, else why it does not."""
    t = " ".join(str(text or "").lower().split())
    if not t:
        return "no reason written"
    for w in WEAK:
        if w in t:
            return f"'{w}' is not a reason: say why the part needs this gap"
    if len(t.split()) < 4:
        return "a reason of fewer than 4 words"
    return None


# ---------------------------------------------------------------- geometry ------------------------------------------
def hole_of(ft: dict) -> dict:
    """A features entry -> {shape: round|rect, W, H (drawn, along X and Y), text, note}."""
    k = ft.get("kind")
    if k == "hole" or "d" in ft and k in (None, "pattern", "hardware"):
        d = float(ft["d"])
        return {"shape": "round", "W": d, "H": d, "text": f"d {d:g}", "note": ""}
    if k == "slot":
        w, ln = float(ft["w"]), float(ft["l"])
        W, H = (ln, w) if ft.get("along", "X") == "X" else (w, ln)
        return {"shape": "rect", "W": W, "H": H, "text": f"slot {w:g} x {ln:g} along {ft.get('along', 'X')}",
                "note": "round slot ends: a corner of a square part is not checked"}
    if k == "rect":
        r = float(ft.get("r", 0) or 0)
        return {"shape": "rect", "W": float(ft["w"]), "H": float(ft["h"]),
                "text": f"{float(ft['w']):g} x {float(ft['h']):g}" + (f" r {r:g}" if r else ""),
                "note": "corner radius not checked against the part's corners" if r else ""}
    if k == "cutout":
        return {"shape": "rect", "W": float(ft["w"]), "H": float(ft["h"]),
                "text": f"free outline, box {float(ft['w']):g} x {float(ft['h']):g}",
                "note": "free outline: its bounding box is used; look at the close-up"}
    raise ValueError(f"unknown feature kind {k!r}")


def gaps(hole: dict, coat: float, size, offset=(0.0, 0.0)) -> dict:
    """Gaps per side between a hole (after taking `coat` off its diameter or width) and a part of `size` (a diameter or
    [w, h]) whose centre sits at `offset` from the hole's centre. Returns {L, R, B, T, corner, min, max} in mm; corner is
    None unless a square part sits in a round hole."""
    dx, dy = float(offset[0]), float(offset[1])
    if isinstance(size, (int, float)):
        pw = ph = float(size)
        round_part = True
    else:
        pw, ph = float(size[0]), float(size[1])
        round_part = False
    W, H = hole["W"] - coat, hole["H"] - coat
    L = (dx - pw / 2) + W / 2
    R = W / 2 - (dx + pw / 2)
    B = (dy - ph / 2) + H / 2
    T = H / 2 - (dy + ph / 2)
    corner = None
    if hole["shape"] == "round":
        rad = W / 2
        if round_part:
            mn = rad - pw / 2 - math.hypot(dx, dy)
            sides = [L, R, B, T]
            return {"L": L, "R": R, "B": B, "T": T, "corner": None, "min": min(mn, *sides), "max": max(sides)}
        corner = rad - max(math.hypot(dx + sx * pw / 2, dy + sy * ph / 2) for sx in (-1, 1) for sy in (-1, 1))
    sides = [L, R, B, T]
    return {"L": L, "R": R, "B": B, "T": T, "corner": corner,
            "min": min(sides + ([corner] if corner is not None else [])), "max": max(sides)}


def gap_text(g: dict) -> str:
    s = f"L {_f(g['L'])} / R {_f(g['R'])} / B {_f(g['B'])} / T {_f(g['T'])}"
    return s + (f" / corner {_f(g['corner'])}" if g.get("corner") is not None else "")


def judge(item: dict, hole: dict, coat: float, cfg_o: dict) -> tuple[str, str, str, dict | None]:
    """(verdict, value, rule, gaps) for one named opening."""
    size = item.get("size")
    fit = str(item.get("fit", "clear")).lower()
    if fit not in ("clear", "tight"):
        return "fail", f"fit = {fit!r}", "fit is clear or tight", None
    g = gaps(hole, coat, size, item.get("offset") or (0.0, 0.0))
    if fit == "tight":
        lo, hi = (float(x) for x in cfg_o.get("tight", [0.1, 0.2]))
        g0 = gaps(hole, 0.0, size, item.get("offset") or (0.0, 0.0))
        ok = g0["min"] >= lo - EPS and g0["max"] <= hi + EPS and g["min"] >= -EPS
        value = f"as drawn {gap_text(g0)}; after the coat {gap_text(g)}"
        rule = f"tight fit: {lo:g} .. {hi:g} mm per side as drawn (part + about {lo + hi:g}); after the coat >= 0"
        return ("pass" if ok else "fail"), value, rule, g
    dlo, dhi = float(cfg_o.get("gap_min", 0.2)), float(cfg_o.get("gap_max", 1.0))
    lo, hi = dlo, dhi
    rng = item.get("gap")
    why = ""
    if rng is not None:
        lo, hi = (float(x) for x in rng)
        if abs(lo - dlo) > EPS or abs(hi - dhi) > EPS:
            why = weak_reason(item.get("reason", "")) or ""
    ok = g["min"] >= lo - EPS and g["max"] <= hi + EPS and not why
    rule = f"{lo:g} .. {hi:g} mm per side after the coat" + ("" if (lo, hi) == (dlo, dhi) else " (with a written reason)")
    value = gap_text(g)
    if why:
        value += f"; reason: {why}"
    elif not ok:
        side = "too small: the part may not pass (or the coat closes it)" if g["min"] < lo - EPS else \
            "too large: size the hole to the part, or move the board; a larger gap needs a reason"
        value += f"; {side}"
    return ("pass" if ok else "fail"), value, rule, g


# ---------------------------------------------------------------- reading -------------------------------------------
def _ids(item) -> list[str]:
    v = item.get("id")
    if isinstance(v, str):
        return [v]
    if isinstance(v, list) and all(isinstance(x, str) for x in v):
        return list(v)
    return []


def openings_of(feat: dict) -> list[dict]:
    """Every opening of one features file: {id, panel, kind, X, Y, feature, hardware}."""
    out = []
    for pn in feat.get("panels", []):
        for ft in pn.get("features", []):
            out.append({"id": ft["id"], "panel": pn, "kind": ft["kind"], "X": float(ft["u"]), "Y": float(ft["v"]),
                        "feature": ft, "hardware": None})
        for pt in pn.get("patterns", []):
            hs = pt.get("holes") or []
            if hs:
                us, vs = [h[0] for h in hs], [h[1] for h in hs]
                cx, cy = (min(us) + max(us)) / 2, (min(vs) + max(vs)) / 2
                ext = (max(us) - min(us) + float(pt["d"]), max(vs) - min(vs) + float(pt["d"]))
            else:
                cx = cy = 0.0
                ext = (float(pt["d"]), float(pt["d"]))
            out.append({"id": pt["id"], "panel": pn, "kind": "pattern", "X": cx, "Y": cy,
                        "feature": {"kind": "pattern", "d": pt["d"], "n": pt.get("n", len(hs)), "extent": ext},
                        "hardware": None})
        for hw in pn.get("hardware", []):
            out.append({"id": hw["id"], "panel": pn, "kind": "hardware", "X": float(hw["u"]), "Y": float(hw["v"]),
                        "feature": {"kind": "hardware", "d": hw.get("hole") or 0.0}, "hardware": hw})
    return out


def _vec(a):
    return [float(x) for x in a]


def point3(pn: dict, X: float, Y: float) -> list[float]:
    o, u, v = _vec(pn["origin"]), _vec(pn["u"]), _vec(pn["v"])
    return [o[i] + u[i] * X + v[i] * Y for i in range(3)]


def outward(pn: dict) -> list[float]:
    u, v = _vec(pn["u"]), _vec(pn["v"])
    n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
    s = -1.0 if pn.get("seen") == "inside" else 1.0
    m = math.sqrt(sum(x * x for x in n)) or 1.0
    return [s * x / m for x in n]


def _ring(cx, cy, d, n=48):
    return [(cx + d / 2 * math.cos(2 * math.pi * k / n), cy + d / 2 * math.sin(2 * math.pi * k / n)) for k in range(n)]


def _rect(cx, cy, w, h):
    return [(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)]


def _from_left(ring):
    """The same ring, starting at its leftmost point (an outline's label stands next to its first point)."""
    k = min(range(len(ring)), key=lambda i: (ring[i][0], ring[i][1]))
    return ring[k:] + ring[:k]


def hole_outline(op: dict, hole: dict, coat: float) -> list[tuple[float, float]]:
    """The hole after the coat as a closed ring in panel X, Y, starting on its left (its label goes left)."""
    path = op["feature"].get("path")
    if path and len(path) >= 3:
        try:
            from shapely.geometry import Polygon
            poly = Polygon(path).buffer(-coat / 2, join_style="mitre") if coat > 0 else Polygon(path)
            if not poly.is_empty and poly.geom_type == "Polygon":
                return _from_left([(float(x), float(y)) for x, y in list(poly.exterior.coords)[:-1]])
        except Exception:
            pass
    if hole["shape"] == "round":
        return _from_left(_ring(op["X"], op["Y"], hole["W"] - coat))
    return _from_left(_rect(op["X"], op["Y"], hole["W"] - coat, hole["H"] - coat))


def part_outline(op: dict, item: dict) -> list[tuple[float, float]]:
    """The part's outline, starting on its right (its label goes right, away from the hole's)."""
    size = item["size"]
    dx, dy = (float(x) for x in (item.get("offset") or (0.0, 0.0)))
    if isinstance(size, (int, float)):
        return _ring(op["X"] + dx, op["Y"] + dy, float(size))
    w, h = float(size[0]), float(size[1])
    cx, cy = op["X"] + dx, op["Y"] + dy
    return [(cx + w / 2, cy), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2), (cx - w / 2, cy - h / 2),
            (cx + w / 2, cy - h / 2)]


def _toml_str(s: str) -> str:
    return '"' + str(s).replace("\\", "/").replace('"', "'") + '"'


def annotate_spec(img_rel: str, out_stem: str, rings: list[tuple[str, str, list]], text: str, anchor, warn: bool) -> str:
    lines = ["# made by openings.py: the hole after the coat (blue) and the part (red); do not edit, run openings.py again",
             "[image]", f"file = {_toml_str(img_rel)}", f"out = {_toml_str(out_stem)}", "crop = false", ""]
    for colour, label, pts in rings:
        pts_txt = ", ".join("{mm = [%.3f, %.3f, %.3f]}" % tuple(p) for p in pts)
        lines += ["[[outline]]", f"points = [{pts_txt}]", "closed = true", f'colour = "{colour}"', "width = 3",
                  f"label = {_toml_str(label)}", ""]
    lines += ["[[callout]]", f"text = {_toml_str(text)}", "anchors = [{mm = [%.3f, %.3f, %.3f]}]" % tuple(anchor),
              f'style = "{"warning" if warn else "normal"}"', ""]
    return "\n".join(lines)


# ---------------------------------------------------------------- the run -------------------------------------------
def run(job, sheet=False) -> mc.Rows:
    cfg = job.cfg
    o_cfg = dict(cfg.get("openings") or {})
    items = list(o_cfg.get("item") or [])
    part_coat = dict(o_cfg.get("part_coat") or {})
    coat_all = float(o_cfg.get("coat", 0.0) or 0.0)
    frame_k = float(o_cfg.get("frame", 3.0))
    tilt = float(o_cfg.get("tilt_deg", 30.0))
    odir = os.path.join(job.out, "openings")
    rows = mc.Rows()
    if sheet:
        return run_sheet(job, odir, rows)
    sheet_parts = [p for p in (cfg.get("sheet", {}).get("parts") or []) if isinstance(p, dict) and p.get("name")]
    inputs = [os.path.join(job.project, "mech.toml")]
    ops: dict[str, dict] = {}                 # "part:id" -> opening
    unread: set[str] = set()                  # sheet parts whose openings could not be read: their items wait
    for sp in sheet_parts:
        name = sp["name"]
        fj = os.path.join(job.out, "drawings", f"{name}.features.json")
        inputs.append(fj)
        if not os.path.isfile(fj):
            rows.add(f"OP-FILE-{name}", "openings", f"{name}: features file", "missing",
                     "run sheet_features.py --all first: the list is made from the exported STEP", "could_not_run")
            unread.add(name)
            continue
        feat = mc.load_json(fj)
        step = mc.rel_to_project(cfg, sp.get("step", "")) if sp.get("step") else None
        want = (feat.get("step") or {}).get("sha256")
        if step and os.path.isfile(step) and want and mc.sha256(step) != want:
            rows.add(f"OP-FILE-{name}", "openings", f"{name}: features file read from the STEP on disk",
                     "the STEP changed after sheet_features.py ran", "run sheet_features.py again", "fail")
            unread.add(name)
            continue
        rows.add(f"OP-FILE-{name}", "openings", f"{name}: features file read from the STEP on disk", os.path.basename(fj),
                 "features of the exported STEP", "pass")
        for op in openings_of(feat):
            op["part"] = name
            ops[f"{name}:{op['id']}"] = op
    if not ops and not items:
        rows.add("OP-NOTHING", "openings", "openings to list", "no sheet part with a features file and no [[openings.item]]",
                 "[sheet] parts and sheet_features.py, or [[openings.item]] with hole and hole_from", "could_not_run")
        rows.write(job.out, "openings.py", inputs)
        return rows
    # match the items
    named: dict[str, dict] = {}
    for n, it in enumerate(items, 1):
        ids = _ids(it)
        miss = [k for k in ("mates", "from") if not it.get(k)] + ([] if ids else ["id"])
        if str(it.get("mates", "")).strip().lower() != "air" and it.get("size") is None:
            miss.append("size")
        if miss:
            rows.add(f"OP-ENTRY-{n}", "openings", f"[[openings.item]] {n} ({', '.join(ids) or 'no id'})",
                     f"missing: {', '.join(miss)}", "id, mates, size (not for air), from", "fail")
            continue
        for i in ids:
            part = i.split(":", 1)[0]
            if part in unread:
                continue
            if i in ops:
                if i in named:
                    rows.add(f"OP-ENTRY-{n}", "openings", f"[[openings.item]] {n}: {i}", "named twice",
                             "one entry per opening", "fail")
                    continue
                named[i] = it
            elif any(p["name"] == part for p in sheet_parts):
                rows.add(f"OP-ENTRY-{n}", "openings", f"[[openings.item]] {n}: {i}",
                         "no such opening in the model (renumbered or removed?)",
                         "the ids of sheet_features.py / the drawing; name the opening again", "fail")
            elif it.get("hole") is not None and it.get("hole_from"):
                h = it["hole"]
                ft = {"kind": "hole", "d": float(h)} if isinstance(h, (int, float)) else \
                    {"kind": "rect", "w": float(h[0]), "h": float(h[1])}
                ops[i] = {"id": i.split(":", 1)[1] if ":" in i else i, "part": part, "panel": None, "kind": ft["kind"],
                          "X": 0.0, "Y": 0.0, "feature": ft, "hardware": None, "by_hand": it["hole_from"]}
                named[i] = it
            else:
                rows.add(f"OP-ENTRY-{n}", "openings", f"[[openings.item]] {n}: {i}",
                         "not a sheet part with a features file, and no hole / hole_from",
                         "a printed or machined part's opening needs hole = .. and hole_from = the model's source", "fail")
    # judge every opening
    table, closeups, specs = [], [], []
    adir = os.path.join(odir, "annotate")
    views_dir = os.path.join(job.out, "views")
    for key in sorted(ops, key=lambda k: (ops[k]["part"], ops[k]["panel"]["name"] if ops[k]["panel"] else "", ops[k]["id"])):
        op = ops[key]
        part, fid = op["part"], op["id"]
        rid = f"OP-{part}-{fid}"
        coat = float(part_coat.get(part, coat_all))
        it = named.get(key)
        if it is not None and it.get("coat") is not None:
            coat = float(it["coat"])
        where = (op["panel"]["name"] if op["panel"] else "by hand") + f" {fid}"
        if op["kind"] == "hardware":
            hw = op["hardware"]
            rows.add(rid, "openings", f"{part} {where}: hardware hole", f"{hw.get('code', '')} in d {hw.get('hole')}",
                     "catalogue hole: checked by sheet_dfm.py", "na")
            table.append([f"{part} {where}", f"{hw.get('code', '')} (hardware)", f"d {hw.get('hole')}", "-", "catalogue",
                          "-", "na", ""])
            continue
        hole = hole_of(op["feature"])
        drawn = hole["text"] + (f", {op['feature'].get('n')} holes" if op["kind"] == "pattern" else "")
        if hole["shape"] == "round":
            after = f"d {hole['W'] - coat:.2f}"
        elif op["kind"] == "slot":
            after = f"slot {float(op['feature']['w']) - coat:.2f} x {float(op['feature']['l']) - coat:.2f}"
        else:
            after = f"{hole['W'] - coat:.2f} x {hole['H'] - coat:.2f}"
        if it is None:
            rows.add(rid, "openings", f"{part} {where}: the part that goes through it", f"{drawn}: no part named",
                     "every opening names its part in [[openings.item]] (mates = \"air\" for a vent)", "fail")
            table.append([f"{part} {where}", "NONE NAMED", drawn, after, "-", "-", "FAIL", ""])
            mates, verdict, g = "NO PART NAMED", "fail", None
        elif str(it["mates"]).strip().lower() == "air":
            mates = str(it["mates"])
            rows.add(rid, "openings", f"{part} {where}: vent", f"{drawn}; no part passes", "a vent (pattern complete: FDM-13, SM-19)", "na")
            table.append([f"{part} {where}", "air (vent)", drawn, after, "-", "-", "na", str(it.get("reason", ""))])
            verdict, g = "na", None
        else:
            mates = str(it["mates"])
            verdict, value, rule, g = judge(it, hole, coat, o_cfg)
            note = "; ".join(x for x in (hole["note"], f"listed by hand from {op['by_hand']}" if op.get("by_hand") else "") if x)
            rows.add(rid, "openings", f"{part} {where}: {mates}", value + (f" ({note})" if note else ""), rule, verdict)
            table.append([f"{part} {where}", mates, drawn, after, f"{_size_text(it['size'])} ({it['from']})",
                          gap_text(g) if g else "-", verdict.upper(), str(it.get("reason", ""))])
        if op["panel"] is None:
            continue
        # the close-up and its two annotate specs
        pn = op["panel"]
        fe = op["feature"]
        if op["kind"] == "pattern":                  # a whole field: frame it with a margin, not three times over
            size_mm = max(12.0, min(150.0, 1.4 * max(fe["extent"])))
        else:
            size_mm = max(12.0, min(150.0, frame_k * max(hole["W"], hole["H"])))
        name = f"{part}_{fid}"
        at = point3(pn, op["X"], op["Y"])
        nrm = outward(pn)
        closeups.append({"name": name, "at": [round(x, 3) for x in at], "normal": [round(x, 6) for x in nrm],
                         "up": [round(float(x), 6) for x in pn["v"]], "size_mm": round(size_mm, 2), "tilt_deg": tilt})
        lift = 0.05
        to3 = lambda ring: [[a + lift * b for a, b in zip(point3(pn, x, y), nrm)] for x, y in ring]  # noqa: E731
        rings = []
        if op["kind"] != "pattern":
            rings.append(("blue", f"hole after the coat ({coat:g})", to3(hole_outline(op, hole, coat))))
        if it is not None and mates.strip().lower() != "air" and op["kind"] != "pattern":
            rings.append(("red", "part", to3(part_outline(op, it))))
        text = f"{fid}: {mates}|hole {after} after the coat|" + (f"gap {gap_text(g)} mm|" if g else "") + verdict.upper()
        for suffix in ("", "_tilt"):
            if suffix and not tilt:
                continue
            img = os.path.join(views_dir, f"closeup_{name}{suffix}.png")
            rel = os.path.relpath(img, adir).replace("\\", "/")
            specs.append((f"closeup_{name}{suffix}", annotate_spec(rel, f"closeup_{name}{suffix}", rings, text, at,
                                                                   verdict == "fail")))
    # write
    os.makedirs(adir, exist_ok=True)
    for f in os.listdir(adir):
        if f.endswith(".toml"):
            os.remove(os.path.join(adir, f))
    for stem, txt in specs:
        mc.atomic_write(os.path.join(adir, stem + ".toml"), txt + "\n")
    mc.atomic_write(os.path.join(odir, "closeups.json"), json.dumps({"closeups": closeups}, indent=1) + "\n")
    hdr = ["Opening", "Part that goes through", "Hole as drawn", "Hole after the coat", "Part size (source)",
           "Gap per side after the coat (mm)", "Verdict", "Reason"]
    md = ["# Openings: every through-cut against the part that goes through it", "",
          f"Made by openings.py on {mc.now_utc()} from the features files of the exported STEP and mech.toml. Do not edit:"
          " change the model or mech.toml and run it again. Gaps: L / R / B / T as the panel is drawn (seen from outside;"
          " a panel drawn through the part is mirrored).", "",
          "Coat taken off each hole: " + (", ".join(f"{p['name']} {float(part_coat.get(p['name'], coat_all)):g} mm"
                                                    for p in sheet_parts) or f"{coat_all:g} mm") + ".", "",
          "| " + " | ".join(hdr) + " |", "|" + "---|" * len(hdr)]
    md += ["| " + " | ".join(str(c).replace("|", "/") for c in r) + " |" for r in table]
    md += ["", f"Close-ups: {len(closeups)} (closeups.json); annotate specs: {len(specs)} (annotate/).", ""]
    mc.atomic_write(os.path.join(odir, "OPENINGS.md"), "\n".join(md))
    rows.write(job.out, "openings.py", inputs)
    return rows


def run_sheet(job, odir: str, rows: mc.Rows) -> mc.Rows:
    cj = os.path.join(odir, "closeups.json")
    adir = os.path.join(odir, "annotated")
    if not os.path.isfile(cj):
        rows.add("OP-SHEET", "openings", "close-up list", "missing", "run openings.py first", "could_not_run")
        rows.write(job.out, "openings_sheet", [cj])
        return rows
    want = mc.load_json(cj).get("closeups", [])
    t0 = os.path.getmtime(cj)
    tilt = any(c.get("tilt_deg") for c in want)
    present = []
    for c in want:
        for suffix in ("", "_tilt") if c.get("tilt_deg") else ("",):
            stem = f"closeup_{c['name']}{suffix}"
            p = os.path.join(adir, stem + ".png")
            if not os.path.isfile(p):
                rows.add(f"OP-SHEET-{c['name']}{suffix}", "openings", f"{stem}: annotated close-up", "missing",
                         "views.py --closeups, then annotate.py --dest <out>/openings/annotated", "fail")
            elif os.path.getmtime(p) < t0:
                rows.add(f"OP-SHEET-{c['name']}{suffix}", "openings", f"{stem}: annotated close-up", "older than closeups.json",
                         "make the pictures again", "fail")
            else:
                present.append((stem, p))
                rows.add(f"OP-SHEET-{c['name']}{suffix}", "openings", f"{stem}: annotated close-up", "present", "newer than the list", "pass")
    if present:
        from views import contact_sheet
        contact_sheet(present, os.path.join(odir, "openings_sheet.png"), cols=4 if tilt else 3)
    elif not want:
        rows.add("OP-SHEET", "openings", "close-ups", "the list is empty", "at least one opening", "could_not_run")
    rows.write(job.out, "openings_sheet", [cj])
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    mc.add_std_args(ap)
    ap.add_argument("--sheet", action="store_true", help="make openings_sheet.png from the annotated close-ups")
    args = ap.parse_args(argv)
    try:
        job = mc.resolve(args)
        rows = run(job, sheet=args.sheet)
    except mc.MechError as e:
        print(f"could not run: {e}", file=sys.stderr)
        return 2
    rows.print_table(only_bad=True)
    if not args.sheet:
        print(f"table: {os.path.join(job.out, 'openings', 'OPENINGS.md')}")
    print(rows.headline())
    return rows.exit_code()


if __name__ == "__main__":
    sys.exit(main())
