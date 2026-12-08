# Design rules: every opening against the part that goes through it (OP-nn)

Read in phases 4, 6 and 8 (design), 10 (before the reviews) and by the picture-only reviewer. Cite a rule by its ID.
These rules hold for every through-cut of every sheet, machined or printed part: connector, switch, lamp, button,
SMA or other jack, display window, fan, vent, screw, standoff, clinch nut, cable gland.

## OP-01 Every opening is listed from the model, each with its part
- Rule: list every through-cut FROM THE MODEL, never from memory or from the last revision's notes, and name the part
  that goes through each one: the connector's nose and its mated plug, the lamp's lens, the switch body, the jack's
  thread, the display's face, the fan's air, the screw's shank, the standoff, the nut. A vent names air.
- Check: `scripts/openings.py` (after `sheet_features.py --all`) reads every hole, slot, cut-out, pattern and hardware
  hole of the exported STEP and fails any opening that has no `[[openings.item]]`, any item that names no opening of
  the model and any part size without its source. Printed and machined parts are listed in the same table with
  `hole` and `hole_from` (the model's file and function, or the section picture). Table: `out/openings/OPENINGS.md`.
- Why: a cut-out went through two revisions, every render, every review and a sample order several millimetres
  larger than its receptacle's nose on every side. Each reviewer had looked at the pictures; nobody compared the hole
  with its part.

## OP-02 Size each opening from its part, the gap per side after the coat
- Rule: the hole after the coat (SM-13) is the part plus a gap of 0.2 to 1.0 mm per side. A gap over 1.0 mm needs a
  written physical reason (a latch that must pass, a gland, a moulding that tilts); a gap under 0.2 mm after the coat
  is a tight fit (OP-04) or a clearance hole with a named standard. "Drawn as before", "same as the print", "accepted"
  or "unchanged" in any document is not a reason.
- A connector: the hole is sized to the NOSE, the part of the receptacle that passes the wall, not to the plug body.
  The plug's overmould stays outside the wall: give it room on the outer face and check it against the neighbouring
  parts with its largest standard size (USB-C overmould: at most 12.35 x 6.5 mm by the USB-IF specification), as
  `fit_check.py` FIT-PLUG does.
- A screw: a clearance hole of a named standard (ISO 273 medium: M2.5 2.9, M3 3.4, M4 4.5), the coat taken off; give it
  `gap = [..]` with that standard as the reason.
- Number: `[openings] gap_min = 0.2, gap_max = 1.0`, the coat from `[openings] coat` (the SM-13 allowance).
- Check: `openings.py` rows `OP-<part>-<id>`: the gap per side (left, right, bottom, top as the panel is drawn, and the
  corner of a square part in a round hole); a weak or missing reason fails the row.
- Why: the hole of OP-01 was the outline of a printed recess round the plug's overmould, not a hole for the nose.

## OP-03 Set the connector's depth by moving the board, not by enlarging the hole
- Rule: a connector's mating face sits flush with the outer face of the wall, or as deep as its plug's insertion needs
  and no deeper. Set it by the board's position (stands, standoffs, the board edge) or the connector's position on the
  board. Never widen the hole so that a plug can reach a connector that sits too far back.
- Check: `fit_check.py` FIT-CON-<ref>-FACE with `flush` and `face_offset`; the close-up (OP-06) shows the face.
- Why: in the case of OP-01 the receptacle sat behind the outer face, which made the oversized hole look
  necessary for the plug to reach it.

## OP-04 Tight fits: a lamp's lens and other press fits
- Rule: a lamp hole is the lens diameter plus about 0.3 mm (a 3 mm lens: 3.3 mm drawn) unless the user asks for
  another fit. Mark it `fit = "tight"`: 0.1 to 0.2 mm per side as drawn, never below 0 after the coat.
- Check: `openings.py` (tight rows).
- Why: a lamp hole was drawn far larger than its lens where the user wanted a tight fit.

## OP-05 A change of process derives every cut-out again
- Rule: when a design moves from a print to sheet metal or CNC (or from one supplier's rules to another's), derive
  every cut-out again from its part with OP-02. A printed pocket, recess, counterbore or land never becomes a hole in
  sheet (SM-09): the sheet takes only the through-cut that the part needs. Positions may come from the proven model;
  sizes and shapes come from the parts.
- Check: `openings.py` on the new process's STEP before any review; a hole far larger than its part is the sign.
- Why: the recess outline of the printed concept was carried into the sheet-metal model as the hole itself.

## OP-06 A close-up of every opening with its part in place
- Rule: render each opening with its part in place (the plug inserted, the lens seated), straight on from outside and
  at about 30 degrees, the hole filling about a third of the frame, with the part's outline and the gap per side in mm
  drawn on the picture. Look at each one yourself and write what you saw.
- Check: `openings.py` writes the close-up list and the drawing specs; `views.py --closeups <out>/openings/closeups.json`
  renders them (parts that exist only to be seen in place, such as a modelled plug, go in `[views] closeup_only`);
  `annotate.py <out>/openings/annotate/*.toml --dest <out>/openings/annotated` draws the hole after the coat (blue),
  the part (red) and the gaps; `openings.py --sheet` makes `openings_sheet.png` and fails on a missing or stale
  close-up.
- Why: whole-box views showed the oversized hole of OP-01 at a size where it looked normal.

## OP-07 Whole-box views beside the previous revision, from the same camera
- Rule: at least eight angles: the six faces, two three-quarter views (front-left and rear-right) and one inside with
  the lid off. Each new picture stands beside the previous revision's, from the same camera, and every difference has
  its cause in `CHANGES.md` (one line each). A difference nobody planned is a finding.
- Check: `views.py` (the six faces, `perspective`, `[[views.persp]]` for the rear three-quarter and the inside with
  `hide = ["lid*"]`), run with `--cameras <the previous revision's views folder>`; then `views_compare.py --old
  <previous views> --new <out>/views`: one picture per pair with the changed pixels marked, and a failed row when the
  two cameras differ.
- Why: a revision changed the cut-out of OP-01 without anyone seeing the two versions side by side.

## OP-08 The user sees both contact sheets before any quote or order
- Rule: `openings_sheet.png` (every opening close up) and `compare_sheet.png` (every angle, old beside new) go into the
  gate 2 summary with the opening table. No quote and no order before the user has seen them; record it in the state
  file.
- Check: `templates/GATE2_SUMMARY.md`; phase 12 step 1.
- Why: the user found the miss of OP-01 by looking; a picture at the gate puts the same look before the money.
