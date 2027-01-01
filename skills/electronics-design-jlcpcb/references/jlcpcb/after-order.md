# After the JLCPCB order

What happens between payment and shipping: order states, engineering questions, the 72-hour placement confirmation, holds, support, timing, and what can no longer change. Read at phase 14.

Facts here were read or observed in 2026-11 and, where marked [ORD5], [CONF5] or [HELP], in 2026-12. Re-read the live JLCPCB page before relying on any number, option name or fee.

## Contents
1. Sources
2. Order states seen and what each means
3. Review before payment
4. The Replace function for BOM lines
5. Engineering questions by e-mail
6. The parts-placement confirmation (72 hours)
7. Order on hold, and how to release it
8. Support form and live chat
9. Typical days between steps
10. What cannot be changed after the order
11. Not recorded here
12. The production-file confirmation

## 1. Sources

- **[ORD4]** a 4-layer assembled order, 2026-11.
- **[ORD2]** a 2-layer assembled panel order, 2026-11, paid the day after submission.
- **[ENG]** the assembler's engineering e-mails on those orders.
- **[CONF]** the placement confirmations of both orders.
- **[SUP]** the support form and live chat, the same weeks.
- **[ORD5]** a 4-layer assembled order of another project, 2026-12, as it stood when it was paid.
- **[CONF5]** the production-file and placement confirmations of the [ORD5] order, 2026-12: the first production file checked with section 12.
- **[HELP]** JLCPCB's help page named in section 12.
- **[SIS]** cable and CNC orders at sister services in the same month.

## 2. Order states seen and what each means

| State | Seen on | What it means | What to do |
|---|---|---|---|
| Under review before payment (exact label not recorded) | [ORD2] | JLCPCB checks the files; payment opens after | watch; tell the user when pay opens |
| "In Production" | [ORD4], [ORD2] | batch accepted; data preparation may still be open | do not read it as "all settled" |
| "Data Preparation", "Advanced option review" | [ORD4], sub-steps | engineers prepare the assembly; questions come from here | answer e-mails within hours |
| On hold, waiting for clarification | [ORD4] | the customer's instructions conflict or are missing | one clear answer, ask for release (section 7) |
| Placement confirmation pending (e-mail) | [ORD4], [ORD2] | 72-hour clock running; on [CONF5] the page said the order is then produced directly, although "Do not confirm automatically" was set | check and confirm (section 6) |
| Production file waiting for the customer (e-mail, and a button in the order history) | [HELP], [CONF5] | 48-hour clock running; on [CONF5] the page said the order is then produced directly, although "Do not confirm automatically" was set | check and confirm (section 12) |
| "Completed", then "In Production" | [CONF] | placement confirmed, production continues | screenshot as proof |
| Placement page "Confirmation result ... Status: Completed"; order list "Production file Confirmed" | [CONF5] | both confirmations went through | screenshot each as proof |
| "Shipped" | [ORD2] | handed to a courier (here a local courier to the collection warehouse) | update the shipping plan |

Seen at sister services [SIS], useful when one order waits for another: "Waiting for Confirmation" (quote not yet priced), "Quote Completed", "Drawing in Progress" (production drawings after payment), "File Review", "Pending" (waiting for the customer), "Awaiting Payment" (the pay button appears only after every part of the order is reviewed).

Keep a baseline table of all open orders and report only changes.

**Pace.** Human pace: one session, no bursts, stop at the first refusal (`references/working-rules.md` section 8). A block locks the user out of the open orders. The watch checks every few hours, never every few minutes, and loads each order page once per check; nothing reloads a page in a loop to wait for a status. Open the order pages and the chat one at a time.

## 3. Review before payment

- [ORD2] entered JLCPCB's review after submission and could be paid only after it passed; [ORD4] was paid at once. The trigger is not recorded (see `order-flow.md` section 4).
- After the review the order total can change; one sister-service order rose slightly after its review [SIS]. Read the total again before telling the user to pay.

## 4. The Replace function for BOM lines

- Seen once [ENG]: an engineer offered to leave one designator unpopulated by using "Replace" on the BOM line on the order page. The button no longer existed: the order was already "In Production".
- Support said that a "Component Replacement" option opens in the live chat at the confirmation step [SUP]; at that step the chat could not open it and passed the request on by e-mail, and the change was never applied. The two statements disagree; treat any part change after payment as uncertain.
- A shared BOM line can only be replaced or left out as a whole (`parts-library.md` section 7).
- Rule: correct the files before ordering. If a change is found after payment, keep a written fallback (hand rework) and put it as step 0 of the first power-up with a numeric pass value.

## 5. Engineering questions by e-mail

Questions met [ENG]:
- "Should the order remark be followed or ignored?" The reply, numbered: parts not to assemble by designator, points that were information only, rails and tooling holes on the long sides only, a request to check SOT-23 pin 1, a polarised capacitor and the diode bands.
- "Your tooling holes are not recognised; may we add our own?" Routine: yes, on the rails, clear of fiducials and mouse bites. Avoided from the start by leaving tooling holes out of the files and choosing "Added by JLCPCB" (`assembly.md` section 5).
- "One designator on a shared BOM line cannot be changed: leave it unpopulated via Replace, or leave the whole line empty?" Leaving the whole line empty was never acceptable.

How to answer:
- Same thread, within hours. Each question costs about a working day in the factory's time zone (GMT+8).
- To the user: the question in 3 to 4 plain lines (what they ask, why, the consequence), one recommended option with the reason, a ready draft, and one yes/no. Supplier e-mails can look alarming; read them for the user in plain words.
- In the draft: one topic; the supplier's own references; every designator named, including the ones that must stay as they are ("leave ONLY Rn unpopulated; every other designator on that line is assembled as usual"); a picture where geometry matters; no product, board or customer names; define any jargon.
- If a decision changed since an earlier message, withdraw the earlier instruction explicitly in the same reply (section 7).
- Send only after the user's yes, from the user's mail, text as approved; check that it is in Sent. List any deviation from the approved text to the user afterwards.

## 6. The parts-placement confirmation (72 hours)

**The e-mail:** "Please confirm parts placement". Confirm within 72 hours, or the order goes into production as it is [CONF]. It came between 1 and 4 days after payment on the two orders. Check the inbox and the order page daily after payment.
- On [ORD5] the form had a second choice under the option, "Do not confirm automatically", and the order page then said "please confirm part placement promptly. Otherwise, your order cannot enter production." Yet the confirmation page of the same order still gave 72 hours, "or your order will be produced directly" [CONF5]. Count on the 72 hours whatever was set.

**How to check** (the method used on both orders):
1. Open the confirmation page: "Confirm Parts Placement" in the order list. On [CONF5] it opened a pop-up window that the browser tool could not reach; its address was caught by replacing `window.open` in the order page with a function that records the address, and then opened in the same tab (or ask the user for the window's address). This page is not the order form's viewer (`order-flow.md` section 6): it had no move or rotate buttons, the mouse wheel zoomed about the cursor, and the fit icon showed the whole board again. Still drag nothing, and read an icon's tooltip before its first click.
2. Overview of the whole board first; then systematic strips of the top side, then the bottom side, then the 3D view.
3. For every part: designator, LCSC code and position against the BOM and placement file; pin 1 or polarity of every IC, diode, LED, polarised capacitor, transistor and connector against the silkscreen mark. The parts table of the page can be read by script and compared with the BOM line by line [CONF5].
4. DNP parts show as bare pads; hand-fit parts are absent; nothing is missing or extra.
5. Open "Show Revised Items": the engineer's changes (an empty list means none [CONF5]). On [ORD4] the engineer had turned a buck converter by 90 degrees to match JLCPCB's production library; it was accepted after checking that pin 1 still landed on pad 1.
6. Save a zoomed crop per polarised part and look at it. Narrate progress ("12 of 15 top strips done, no finding") so the user is not watching a silent screen.
- Do not assume an e-mailed instruction reached the placement team: on [ORD4] a part asked by e-mail to change was still shown as the original.
- For an order placed outside this skill, check against the exact files that were uploaded and a polarity reference from the user; without them nothing is confirmed by the agent (`phases/14-watch.md`).

**The confirm page:** it offered "Yes, proceed to production" and a path to ask for modifications with a remark [CONF]. On [CONF5] "Yes, please proceed to production." was already chosen on the form, so the submit is one click: finish every check before it.

**Permission and proof:**
- Clicking confirm is a confirmation on the manufacturer's site: it needs the user's explicit permission, once per order.
- Write the pass conditions into the brief: every part correct, every pin 1 and polarity correct, every DNP unplaced, nothing missing or extra, every engineer change harmless. If anything fails, do not confirm: report with the crops and a short draft message.
- After confirming, screenshot the new status ("Completed", then "In Production") and file it in the order log.
- Touch nothing else on the page: no terms, payment or options.

## 7. Order on hold, and how to release it

- **Cause seen once [ORD4]:** one e-mail asked to leave a part unfitted; a later decision kept the part as placed, and the first request was not withdrawn. The two instructions contradicted each other and JLCPCB put the order on hold.
- **Release:** one short e-mail in the same thread with the decision ("keep the part as originally planned") and "please release the order to production", plus a polite live-chat note. It cost about one day.
- **Prevention:** when a decision changes, withdraw the earlier instruction explicitly and at once. If the user prefers to leave a contradiction open, tell them plainly that it may cause a hold.

## 8. Support form and live chat

- **Support form [SUP]:** the topic dropdown snapped to a wrong topic the first time and was corrected before sending. After sending, a success note appeared but the form kept its text, so it looked unsent; the browser's network log showed that exactly one request had succeeded. Replies go to the account's e-mail, not to the page.
- **Live chat:** on a weekend day it said nobody was online for assembly orders; retry on a working day. When open, the agent passed the request to the engineers without a time frame.
- **How to use the chat:** collect the order references first; one short, polite message per topic; keep the chat open and watch for the reply; expect no time frame. JLCPCB's chat also forwarded questions about LCSC's cable service to that team.
- **When:** a nudge is reasonable once the supplier is past its own stated time, or when an order is on hold and the answer has been sent. Every chat message and e-mail goes out only with the user's go; a user may give a standing permission for polite status nudges, recorded in the state file.

## 9. Typical days between steps

| Step | [ORD4] 4-layer | [ORD2] 2-layer panel |
|---|---|---|
| Submitted to paid | same day | next morning, after review |
| Paid to first engineering question | 2 days (the remark), then 3 to 4 days (shared line) | day of payment (tooling holes) |
| Paid to placement e-mail | 3 to 4 days | 1 day |
| Confirmation, hold and release | all on the same day | confirmed on day 1, no hold |
| Later milestones | PCBs due about 3 days after confirmation, then assembly | shipped to the warehouse within 4 days of payment |

- Plan 3 to 4 days between payment and settled production for assembled boards. Supplier time frames ("2 to 3 hours", "today") are estimates; never promise the user a date from a supplier statement.
- An assembly remark or a special option starts an "Advanced option review" after payment. On [CONF5] it took about 4 days, and the production file and the placement request came only after it had finished (one order).
- Engineers work in GMT+8 and were off at night; an answer sent after their working day is read the next morning there. Convert their hours to the user's time zone when planning replies.

## 10. What cannot be changed after the order

- One designator of a shared BOM line: only the whole line can be replaced or left out [ENG].
- The shipping address: it is fixed at checkout. This decides combined shipping (`combined-shipping.md`).
- BOM parts once the order is "In Production": the Replace button is gone.
- The production files: once ordered they are frozen; the next batch gets a new revision letter.

## 11. Not recorded here

- The exact JLCPCB label of the pre-payment review state; its usual duration.
- Whether the 48-hour and 72-hour windows count working days or calendar hours, and what happens on weekends.
- Whether the 48-hour and 72-hour clocks really end in production when "Do not confirm automatically" was set: the confirmation pages of [CONF5] said so; the order page of the same order said the opposite for the placement, and nothing was recorded for the production file. Plan for the clock.
- Whether a remark on the confirm page is acted on before production.
- Support chat opening hours.

## 12. The production-file confirmation

The option is set in the order form (`order-flow.md` step 5). JLCPCB's engineers turn the uploaded Gerbers into their own production file, and this is the look at what they will really build. Source: JLCPCB's help page "How to confirm the production file?" (read 2026-12) [HELP]. The check below was first tried on a 4-layer Gerber set of our own renamed as JLCPCB names its layers, then used on a real file on [CONF5]; what that one order showed is marked so.

- **The clock: 48 hours.** An e-mail asks for the confirmation after payment. On [CONF5] the page gave 48 hours for the production file (and 72 for the placement), each "or your order will be produced directly", although "Do not confirm automatically" had been chosen. Treat it as a running clock on every order: check the file the day it arrives, or the board may go into production unchecked. The help page names no time limit. Write down the e-mail's sent time and the deadline the confirmation page states; if neither can be read, count from the sent time and tell the user the dates of the files in the zip.
- **Never confirm from the pictures on the page.** JLCPCB itself warns that they are for reference only. The file has to be downloaded and opened.
- **Get the file:** in the order history the button "confirm production file" opens a page with "download production file"; on [CONF5] it could also be downloaded straight from the order list ("Production file", an arrow icon), named `<Gerber zip name>_<order suffix>.zip`. The agent does not click a download (`references/working-rules.md` section 7): the user clicks it and says where it was saved. Copy the zip into `out/order/production_file/` and record its checksum. Unpack it with Python (`-I`) into the new, empty folder `out/order/production_file/unpacked/`, refusing names that are absolute, contain `..` or are links.
- **What the zip holds:** `yg` (`YG` on [CONF5]) holds the uploaded zip (twice there) and a json file, `ok` is the engineers' production file, `info` can be ignored (empty there). In `ok`: `tl` top copper, `l2`, `l3` and so on the inner copper, `bl` bottom copper, `to` and `bo` silkscreen, `ts` and `bs` solder mask, `drl` drills, `ko` outline, `sk` filled vias, `vcut` V-cuts. Its ddw and tgz files are not needed. On [CONF5] every layer of `ok` was a Gerber file (RS-274X, inch, format 2.6) with its own origin at the board corner: all features are shifted by one constant offset against the frozen Gerbers, so take that offset out before comparing positions. `drl` and `sk` are Gerber files too (flashes), not Excellon.
- **Proof that the file belongs to this order:** compare every file of the uploaded zip inside `yg` with the frozen upload folder by SHA-256 (all equal on [CONF5]). The json file beside it is JLCPCB's record of the options and the remark as received (decode it as GBK): compare layers, thickness, copper, finish, colours, via treatment and remark with the ordering checklist.
- **Draw it with the skill's own script.** `scripts/review_images.py` does not know these short names, so work on a copy: put the layer files of `ok` into the new folder `out/order/production_file/ok_renamed/` and add an ending to each, keeping its own name in front: `tl.gtl`, `l2.g2`, `l3.g3`, `bl.gbl`, `ts.gts`, `bs.gbs`, `to.gto`, `bo.gbo`, `ko.gko`, `drl.drl`; copy `sk` and `vcut` (when V-cuts were ordered) as they are, the script draws them as "other". It reads `drl.drl` as the drill layer although the file is Gerber, not Excellon, and counts its holes in `index.md`. Two inner layers with the same front name would share one picture, and one layer would go missing unseen. Then, from the board folder (`--out` is taken from the current folder), run `python -I scripts/review_images.py --gerbers out/order/production_file/ok_renamed --out out/order/production_file/img_ok`, and on the frozen Gerbers with `--out out/order/production_file/img_source`. The pictures land in `img_ok/review/layers/` and `img_source/review/layers/`. Always two output folders: each run deletes the pictures its own last run listed in that `review/` folder. The copper pictures are named from the files: `copper_top`, `copper_l2`, `copper_l3`, `copper_bottom` against `copper_F.Cu`, `copper_In1.Cu`, `copper_In2.Cu`, `copper_B.Cu`; `other_sk.png` has no counterpart (compare it with the vias in `drills.png`). A layer the script lists as not drawn is not checked.

- **Measure it with `scripts/prodfile_check.py`,** from the board folder: `python -I <skill>/scripts/prodfile_check.py --ok out/order/production_file/unpacked/ok --source <the frozen upload folder> --yg out/order/production_file/unpacked/yg --plug <the via size or sizes named in the remark> --out out/order/production_file/check` (use the folder names as the zip has them, `YG` or `yg`). It reads JLCPCB's bare names, finds the offset, matches every hole and slot with its size step, counts the discs of `sk` against the vias and looks for mask openings over them, compares every layer beyond 0.05 mm and the copper nets through the plated holes, lists the usual changes below and fails the rest, with a picture per layer (`check/diff_*.png`). Each FAIL or UNKNOWN item is looked at and explained to the user. It does not replace looking: open its pictures and the layer pictures.

**Check `ok` against the frozen Gerbers,** each layer's picture beside the picture of its own source:
1. **Layer order:** `tl`, `l2`, `l3`, `bl` are F_Cu, In1_Cu, In2_Cu, B_Cu. For each layer name one feature that no other layer has (a pour's edge, a track, a gap) and find it there. On the usual 4 layers both inner ones are ground planes and nearly alike: put the two source pictures side by side first and look for the place where they differ. If there is none, write "L2 and L3 are the same; a swap could not be seen and would change nothing", never a plain pass.
2. No layer is missing, mirrored or turned; the outline, the cut-outs and the slots are the board's. The paste layers, the drill maps and the job file have no counterpart in `ok` (JLCPCB makes the stencil itself); that is expected.
3. Every hole is there and none was added: position (after the origin offset), size and count; tooling holes are as ordered. The offset is the difference between the lower-left corners of the two outlines; confirm it on the large holes. Pictures cannot show 0.05 mm: `prodfile_check.py` measures every hole. `drl` does not say which holes are plated, but on [CONF5] the size told it: every plated component hole was 0.15 mm larger than drawn, every non-plated hole about 0.05 mm larger (sizes rounded to 0.05 mm: 1.152 became 1.200), vias unchanged. A hole whose step fits neither, or a hole meant plated with the non-plated step, is a question to the user before the go. Where the steps do not tell it, tell the user that the plating was not checked.
4. The mask openings and the silkscreen are the board's; no order number or other text was added. Silkscreen cut away over a mask opening is normal, says JLCPCB's help page "Step-by-Step Ordering Guide" (read 2026-12).
5. Vias are plugged or covered as ordered: plugged ones stand in `sk` (as discs of 0.45 mm on [CONF5]). Count the discs against the vias of the size named in the remark: no such via without a disc, no disc without a via, and no plugged via with a mask opening in `ts` or `bs`.
6. The copper of `ok` and of the frozen Gerbers, net by net: the copper islands, joined through the plated holes, are the same in both, with no island split (an open) and none joined to another (a short). `prodfile_check.py` compares them; a copper island that reaches no plated hole is compared only as a shape.
- Harmless changes by JLCPCB's engineers, as seen on [CONF5]: the drill steps of item 3; tracks and pads about 0.025 mm wider; unused via rings removed on the inner layers; mask openings of non-plated holes about 0.2 to 0.25 mm larger (unchanged where the drawn opening was already larger); a thin mask-free line along the outline; copper clearance discs at non-plated holes (the drawn hole plus 0.45 mm), harmless where no copper of the source lies inside them, which is to be checked. The help page lists none of these. A change of position, connection or layer is a stop.

**Everything right** means: the files in `yg` equal the upload folder; every layer matches apart from the harmless changes above; every hole matches with its expected step; every via named for plugging stands in `sk`; no net is split or joined; `prodfile_check.py` PASS, or each of its FAIL and UNKNOWN items explained to the user. Then, with the user's go, once per order, click "Yes, please proceed to production" and save a screenshot of the new status. On [CONF5] "Confirm Production file" opened a window inside the order list with that answer already chosen, so the submit is one click and every check comes first; the order list then showed "Production file Confirmed". A yes given in advance counts as that go only if it named these conditions (`references/phases/14-watch.md`, questions). **Anything wrong:** the button "not good, modification needed" takes a remark that says where to change; the remark is a message to the supplier, so the user sees it first. Support then e-mails the corrected file: check all of it again. It needs a new go from the user, who also sees the text of the e-mail that confirms it.
