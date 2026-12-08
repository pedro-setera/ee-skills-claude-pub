"""Old and new views side by side from the same camera: old | new | difference, one picture per view, and a contact sheet.

What it does
    Takes two views folders (written by `views.py`; the new one drawn with `views.py --cameras <old folder>`) and, for every
    picture name present in both (a PNG with its `<name>.camera.json`; `*sheet*.png` are skipped), writes
    `<out>/compare/<name>.png`: the old picture | the new picture | the difference (every changed pixel in red over a faded
    copy of the new picture, a red frame round the changed region), each labelled. `<out>/compare/compare_sheet.png` shows
    every pair small with its name. The compare folder is emptied first (one folder, nothing stale).
    A pixel counts as changed when one of its colour channels differs by more than --threshold (default 24 of 255: the
    antialiasing noise between two renders of the same model stays under it).
    Check rows (`<out>/checks/views_compare.json`):
      CMP-<name>-CAM     the two camera files describe the same camera (kind, picture size, centre and ppm or eye and
                         fov, direction, up; within 1e-6); else FAIL "not the same camera: run views.py --cameras <old>"
      CMP-<name>-DIFF    the share of changed pixels: a number to read, not a judgement (pass); every change must be explained
                         by the reviewer. Not applicable when the cameras differ (the number would mean nothing); a
                         picture that cannot be read fails this row.
      CMP-<name>-GONE    a view only in OLD: a view disappeared (fail)
      CMP-<name>-NEW     a view only in NEW: nothing to compare (not applicable)
    The pairs are drawn on all cores (MECH_WORKERS or every core); --serial gives the same pictures in one process.

Why it exists (the real failure, told without names)
    A box went from a 3D print to folded sheet metal and the cut-out for a small connector became several millimetres
    larger than its receptacle nose. It passed two revisions, every render and every review, because nobody ever looked at an
    opening close up with its part in place, and no picture of the new revision was put beside the old one from the same
    camera. Side by side from one camera, with the changed pixels in red, a grown opening cannot hide.

Usage
    python -I scripts/views_compare.py --old OLD_VIEWS_DIR --new NEW_VIEWS_DIR [--out DIR] [--project DIR]
                                       [--old-label "rev A"] [--new-label "rev B"] [--threshold 24] [--serial]
    --old, --new     the two views folders (normally <old project>/out/views and <project>/out/views)
    --out            output folder (default: the project's out folder; the pictures go to <out>/compare/)
    --old-label, --new-label   the captions over the two pictures (default "old" and "new")
    --threshold      a channel difference above this (0..254) marks a pixel as changed (default 24)
    Steps: views.py on the old revision (or keep its views folder), then `views.py --cameras <old>/out/views` on the new one,
    then this script; look at every pair and explain every red area in the review.

Config keys
    None; everything is on the command line (the project, when given or found, only gives the default out folder).

Exit codes: 0 every pair has the same camera and no view disappeared; 1 a row failed (another camera, a view gone);
2 a folder is missing or holds no picture with a camera file, or PIL / numpy is missing.
"""

from __future__ import annotations

import sys
sys.dont_write_bytecode = True
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import glob
import time
from concurrent.futures import ProcessPoolExecutor

import mech_common as mc

CAM_TOL = 1e-6
INK = (45, 52, 66)
MUTED = (110, 118, 132)
RED = (220, 30, 30)


def pictures(folder: str) -> dict:
    """name -> (png, camera.json) for every PNG of the folder that has a camera file; *sheet*.png skipped."""
    out = {}
    for p in sorted(glob.glob(os.path.join(folder, "*.png"))):
        name = os.path.basename(p)[:-4]
        if "sheet" in name.lower():
            continue
        cam = os.path.join(folder, name + ".camera.json")
        if os.path.isfile(cam):
            out[name] = (p, cam)
    return out


def camera_differences(a: dict, b: dict) -> list:
    """The keys in which two cameras differ (empty: the same camera). Only the projection counts, not notes like extent_mm."""
    diffs = []
    if a.get("kind") != b.get("kind"):
        return [f"kind {a.get('kind')} / {b.get('kind')}"]
    keys = ["size", "dir", "up"] + (["centre", "ppm"] if a.get("kind") == "ortho" else ["eye", "fov_deg"])
    for k in keys:
        va, vb = a.get(k), b.get(k)
        la = va if isinstance(va, list) else [va]
        lb = vb if isinstance(vb, list) else [vb]
        try:
            same = len(la) == len(lb) and all(abs(float(x) - float(y)) <= CAM_TOL * max(1.0, abs(float(x))) for x, y in zip(la, lb))
        except (TypeError, ValueError):
            same = False
        if not same:
            diffs.append(f"{k} {va} / {vb}")
    return diffs


def _font(size, bold=False):
    import views
    return views._font(size, bold)


def pair_task(job):
    """Worker: one pair picture. Returns {name, share, changed, total, bbox, error}."""
    try:
        return _pair(job)
    except Exception as ex:                                  # a picture that cannot be read: a failed row, not a crash
        return {"name": job["name"], "share": 0.0, "changed": 0, "total": 0, "bbox": None, "error": f"{type(ex).__name__}: {ex}"}


def _pair(job):
    import numpy as np
    from PIL import Image, ImageDraw
    a = Image.open(job["old"]).convert("RGB")
    b = Image.open(job["new"]).convert("RGB")
    W, H = max(a.width, b.width), max(a.height, b.height)
    A = np.full((H, W, 3), 255, np.uint8)
    B = np.full((H, W, 3), 255, np.uint8)
    A[:a.height, :a.width] = np.asarray(a)
    B[:b.height, :b.width] = np.asarray(b)
    diff = np.abs(A.astype(np.int16) - B.astype(np.int16)).max(axis=2) > job["threshold"]
    changed = int(diff.sum())
    total = int(diff.size)
    faded = (B.astype(np.float32) * 0.25 + 255.0 * 0.75).astype(np.uint8)
    faded[diff] = RED
    D = Image.fromarray(faded)
    bbox = None
    if changed:
        ys, xs = np.nonzero(diff)
        bbox = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]
        dd = ImageDraw.Draw(D)
        pad = 10
        dd.rectangle((max(0, bbox[0] - pad), max(0, bbox[1] - pad), min(W - 1, bbox[2] + pad), min(H - 1, bbox[3] + pad)), outline=RED, width=3)
    share = changed / total if total else 0.0
    gap, head, top = 24, 46, 58
    canvas = Image.new("RGB", (3 * W + 4 * gap, H + top + head + gap), (255, 255, 255))
    dr = ImageDraw.Draw(canvas)
    big = _font(max(22, min(40, W // 40)), True)
    lab = _font(max(18, min(32, W // 50)), True)
    title = job["name"] + ("" if job["same_camera"] else "   (NOT THE SAME CAMERA: run views.py --cameras <old>)")
    dr.text((gap, 14), title, fill=RED if not job["same_camera"] else INK, font=big)
    caps = [job["old_label"], job["new_label"], f"difference: {share * 100:.2f} % of the pixels changed"]
    for i, (im, cap) in enumerate(zip((Image.fromarray(A), Image.fromarray(B), D), caps)):
        x = gap + i * (W + gap)
        y = top + head
        dr.text((x + 4, top + head - 10), cap, fill=RED if i == 2 and changed else INK, font=lab, anchor="ls")
        canvas.paste(im, (x, y))
        dr.rectangle((x - 1, y - 1, x + W, y + H), outline=(200, 204, 212))
    canvas.save(job["png"])
    return {"name": job["name"], "share": share, "changed": changed, "total": total, "bbox": bbox, "error": ""}


def run(args) -> int:
    try:
        job = mc.resolve(args)
    except mc.MechError:
        if not args.out:
            raise
        job = mc.Job(os.getcwd(), mc.load_config(os.getcwd()), os.path.abspath(args.out))
    mc.require_module("PIL", "pictures")
    mc.require_module("numpy", "pictures")
    import views
    old_dir, new_dir = os.path.abspath(args.old), os.path.abspath(args.new)
    for what, d in (("--old", old_dir), ("--new", new_dir)):
        if not os.path.isdir(d):
            raise mc.MechError(f"{what}: not a folder: {d}")
    if not 0 <= args.threshold <= 254:
        raise mc.MechError(f"--threshold {args.threshold} must be 0 .. 254")
    old, new = pictures(old_dir), pictures(new_dir)
    rows = mc.Rows()
    empty = [(w, d) for w, d, p in (("--old", old_dir, old), ("--new", new_dir, new)) if not p]
    if empty:
        for w, d in empty:
            rows.add(f"CMP-INPUT-{w.strip('-').upper()}", "compare", f"pictures with a camera file in {w}", f"none in {d}",
                     "a views folder written by views.py", "could_not_run")
        rows.write(job.out, "views_compare.py", [])
        print("could not run: " + "; ".join(f"{w} {d} holds no PNG with a camera file" for w, d in empty), file=sys.stderr)
        print(rows.headline())
        return 2
    cdir = os.path.join(job.out, "compare")
    if os.path.abspath(cdir) in (old_dir, new_dir):
        raise mc.MechError(f"the compare folder {cdir} is one of the input folders; give another --out")
    views.clear_dir(cdir)
    common = [n for n in old if n in new]
    pjobs = []
    for n in common:
        try:
            ca, cb = views.load_camera(old[n][1]), views.load_camera(new[n][1])
            bad = views.check_camera(ca) or views.check_camera(cb)
            diffs = [bad] if bad else camera_differences(ca, cb)
        except (OSError, ValueError) as ex:
            diffs = [f"camera file cannot be read: {type(ex).__name__}: {ex}"]
        same = not diffs
        rows.add(f"CMP-{n}-CAM", "compare", f"{n}: the same camera in old and new", "identical" if same else "; ".join(diffs)[:400],
                 "the same camera file (else: not the same camera: run views.py --cameras <old>)", "pass" if same else "fail")
        pjobs.append({"name": n, "old": old[n][0], "new": new[n][0], "png": os.path.join(cdir, n + ".png"), "same_camera": same,
                      "threshold": int(args.threshold), "old_label": args.old_label, "new_label": args.new_label})
    nw = 1 if args.serial else min(mc.workers(), max(1, len(pjobs)))
    print(f"comparing {len(pjobs)} pair(s) on {nw} worker(s) ...")
    res = {}
    if nw == 1:
        for j in pjobs:
            res[j["name"]] = pair_task(j)
    else:
        with ProcessPoolExecutor(nw) as ex:
            for r in ex.map(pair_task, pjobs):
                res[r["name"]] = r
                print(f"  {r['name']}")
    for j in pjobs:
        r = res[j["name"]]
        if r["error"]:
            rows.add(f"CMP-{j['name']}-DIFF", "compare", f"{j['name']}: changed pixels", f"a picture cannot be read: {r['error']}"[:400],
                     "both pictures can be read", "fail")
            continue
        val = f"{r['share'] * 100:.3f} % of the pixels changed ({r['changed']} of {r['total']} px)"
        if r["bbox"]:
            val += f", inside x {r['bbox'][0]}..{r['bbox'][2]}, y {r['bbox'][1]}..{r['bbox'][3]} px"
        if j["same_camera"]:
            rows.add(f"CMP-{j['name']}-DIFF", "compare", f"{j['name']}: changed pixels (old | new | difference in compare/{j['name']}.png)", val,
                     "a number to read, not a judgement: explain every red area", "pass")
        else:
            rows.add(f"CMP-{j['name']}-DIFF", "compare", f"{j['name']}: changed pixels", val + " (the cameras differ: the number means nothing)",
                     "only pictures from the same camera can be compared", "na")
    for n in old:
        if n not in new:
            rows.add(f"CMP-{n}-GONE", "compare", f"{n}: in the old views only", f"{n}.png is in {old_dir} but not in {new_dir}: a view disappeared",
                     "every old view is drawn again (or its removal explained and the old picture deleted)", "fail")
    for n in new:
        if n not in old:
            rows.add(f"CMP-{n}-NEW", "compare", f"{n}: in the new views only", "a new view: nothing to compare", "-", "na")
    pngs = [(j["name"], j["png"]) for j in pjobs if os.path.isfile(j["png"])]
    if pngs:
        views.contact_sheet(pngs, os.path.join(cdir, "compare_sheet.png"), cols=2, cell=900, aspect=0.42)
    rows.write(job.out, "views_compare.py", [old[n][1] for n in common] + [new[n][1] for n in common])
    rows.print_table(only_bad=True)
    print(f"compare pictures in {cdir} ({len(pngs)} pair(s)" + (" + compare_sheet.png" if pngs else "") + ")")
    print(rows.headline())
    return rows.exit_code()


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="old and new views side by side from the same camera")
    ap.add_argument("--old", required=True, help="views folder of the previous revision")
    ap.add_argument("--new", required=True, help="views folder of this revision (drawn with views.py --cameras <old>)")
    mc.add_std_args(ap)
    ap.add_argument("--old-label", default="old", help='caption over the old picture (default "old")')
    ap.add_argument("--new-label", default="new", help='caption over the new picture (default "new")')
    ap.add_argument("--threshold", type=int, default=24, help="channel difference above which a pixel counts as changed (default 24)")
    ap.add_argument("--serial", action="store_true", help="one process (same pictures)")
    args = ap.parse_args(argv)
    t0 = time.time()
    try:
        rc = run(args)
    except mc.MechError as e:
        print(f"could not run: {e}", file=sys.stderr)
        return 2
    print(f"({time.time() - t0:.1f} s)")
    return rc


if __name__ == "__main__":
    sys.exit(main())
