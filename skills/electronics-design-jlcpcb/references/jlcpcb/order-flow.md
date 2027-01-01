# JLCPCB order flow

The order for PCBs with assembly on JLCPCB's site, step by step as it went on real orders, with what to set, what to read back and the pitfalls met: read at phase 13.

Facts here were read or observed in 2026-11 and, where marked [ORD5], in 2026-12. Re-read the live JLCPCB page before relying on any number, option name or fee.

## Contents
1. Sources
2. Preconditions
3. The steps (1 to 21)
4. Daily cut-off and review before payment
5. What the agent never does here
6. Working the placement viewer: how to look at the parts without moving one

## 1. Sources

- **[ORD4]** a 4-layer board, 5 PCBs, 2 assembled, Economic, 2026-11; payable at once.
- **[ORD2]** a 2-layer customer panel, 5 panels, 2 assembled, shipped to a collection warehouse, 2026-11; payable after a file review.
- **[SIS]** a cable order and a CNC order at sister services in the same month, where the step is the same.
- **[ORD3]** a 4-layer board of another project, 5 boards, Economic assembly, single boards, 2026-11.
- **[ORD3B]** a 4-layer board, 5 PCBs, 2 assembled, Economic assembly, single boards, 2026-11: form, BOM page and cart filled up to the last checkout step.
- **[ORD5]** a 4-layer board of another project, 5 boards, Economic assembly, about 100 parts on the top side, 2026-12: form, BOM page, placement viewer and checkout up to the "Submit Order" button; its production-file and placement confirmations on 2026-12.

Option names are the ones seen then. The form changes: read every label on the day and write the value you set into the ordering checklist.

## 2. Preconditions

All must hold before step 1:
- Gate 2 approved, or skipped by the user with their words recorded (for example production files brought with no board: "manufacturing check only"). The upload folder holds the Gerber and drill zip, the BOM, the placement (CPL) file, the fab notes and, where a board exists, the rotation table; their checksums equal the checksums of the files that were checked.
- The supplier-rules review has measured the exported files against the live pages.
- The stock check ran today (`parts-library.md`): every assembled line in assembly stock for the boards plus attrition.
- The ordering checklist is filled: every option and its value, the remark text, the customs text, the expected price range.
- A question asked before the order, if any (only the one of `references/working-rules.md` section 9, never in the remark), has its answer, scope and date in `ORDER_LOG.md`.
- The shipping plan for all orders is decided (`combined-shipping.md`). This order's destination is set at its checkout and cannot change later.
- **The user signs in** to the JLCPCB account. The agent never types a password.
- **The browser can upload files.** Seen once (2026-11): a built-in browser pane could not upload, and the user clicked each upload button; a browser extension could. Test this before a multi-file order.
- After a PC restart the browser extension stays disconnected until the user reconnects it. Check the connection first and tell the user at once if a tool is down.

## 3. The steps

Click options by their page element, never by screen coordinates. After each group, read every value back from the page.

**Pace.** Human pace: one session, no bursts, stop at the first refusal (`references/working-rules.md` section 8). A block also locks the user out of the account and the order being placed. No reload to wait for a review or a price.

**Step 1. Upload the Gerber zip.**
- Set: the zip from the upload folder, through the Gerber upload button ("Add gerber file" in 2026-11). Only the zip was accepted [ORD4].
- Contents: the Gerbers, the two Excellon drill files (plated and non-plated) and their Gerber drill maps, all put there by `scripts/fab_package.py` on purpose. JLCPCB's file-preparation page lists the drill map among the layers it recommends; its KiCad 9 page names the Gerbers and the two drill files and says nothing against maps (both read 2026-11); [ORD4] was uploaded with the maps and read the right layer count. Keep them in; a reviewer who fears a map read as a layer checks the detected layers instead (next line).
- Read back: the layer count and board size JLCPCB detected. [ORD4] showed the right layer count and the board size to 0.01 mm. Compare both with the fab notes to 0.1 mm.
- Pitfall: if the detected size or layer count differs, stop. A missing inner layer or a wrong outline shows here first.

**Step 2. Base options.**
- Set: base material, layers, PCB quantity (5 is the minimum), different designs (1), delivery format ("Panel by Customer" for a panel made in KiCad, single board otherwise).
- Read back: the quantity counts panels when the delivery format is a panel.
- Pitfall [ORD3B]: "Panel by JLCPCB" asks for at least 70 x 70 mm, also for one board with rails; a narrow board with 5 mm rails was refused and went as a single PCB with the rail sides in the assembly remark (`assembly.md` section 4).

**Step 3. Stack and copper.**
- Set: thickness, outer copper, the published stack (for example JLC04161H-7628 on 4 layers) and the layer order from the fab notes. Impedance control only if the design planned it (`capabilities.md` section 4).
- Read back: the layer order in the cart. On [ORD3B] and [ORD5] "Specify layer sequence" was set but not kept: on [ORD5] all four layers were read back right before saving, yet the cart showed the field empty and the re-opened form said "No", with "Yes" locked. Do not fight the form. JLCPCB then orders the layers by the file names, and each copper Gerber names its own layer (`TF.FileFunction,Copper,L2,Inr`), so no harm is expected; check the layer order at the production-file confirmation, which step 5 switches on.

**Step 4. Finish, mask, silk, vias.**
- Set: ENIG or lead-free HASL (`capabilities.md` section 5); mask and silk colour; via covering as the order form offers it for this layer count on the day (tented or plugged), never untented by accident; with plugged vias, the remark names the via size to plug (`capabilities.md` section 3).
- Pitfall [ORD4]: "tented" was not offered on 4 layers; "plugged" was free. A coordinate click picked "Untented" by mistake; clicking the element fixed it.
- Pitfall [ORD5]: with "Plugged" chosen, the PCB remark also used the word "tent", and an engineer asked what was meant. Write only the plugging, for example "Via covering: plug the 0.30 mm via holes."

**Step 5. Remaining PCB fields.**
- Set: **"Confirm production file": Yes on every board with 4 or more layers,** and under it "Do not confirm automatically" [ORD5]. It shows the layer order that will really be built, which the form's own layer field does not secure (step 3). It cost about USD 1 on that order. Even so, the confirmation page of that order gave 48 hours, after which the order "will be produced directly" (`after-order.md` section 12): tell the user at the hand-over that this e-mail will come and needs an answer the same day. "Do not confirm automatically" stopped neither clock there; set it all the same, but never count on it. On 2 layers it is optional.
- Set: "Mark on PCB": no mark (the default; JLCPCB ended its order-number mark in May 2026, so the files carry no "JLCJLCJLCJLC": `capabilities.md` section 8), or a 2D barcode only if the user wants traceability; outline tolerance, castellated holes, edge plating, gold fingers (all "No" unless designed).

**Step 6. Read every tick box on the page.**
- Read back: every checkbox and radio button, including those you did not touch.
- Pitfall [ORD4, ORD3B, ORD5]: the assembly terms box ("I agree to the Terms and Conditions of JLCPCB assembly Service" on [ORD3B]) was already ticked by default. The agent did not tick it. Neither tick nor untick such a box; tell the user it is pre-ticked, because accepting terms is the user's act.

**Step 7. Assembly options.**
- Set, as the checklist says: assembly on; the class ("Economic" on [ORD4]; Economic takes 2 to 30 boards at 0.8 to 1.2 mm and 2 to 50 at 1.6 mm (green HASL or ENIG, black HASL), while one FAQ still says "more than 30": read the form; Standard needs 70 x 70 mm and rails: `assembly.md` section 2); the side or sides; assembly quantity (smaller than the PCB quantity if only some boards are assembled); tooling holes "Added by JLCPCB", and the files carry none (`assembly.md` section 5; "Added by Customer" only for a panel that carries JLCPCB's own kind of hole at the user's wish, which is not proven); "Edge Rail/Fiducials" as the checklist says, the rail sides in the remark (`assembly.md` section 4; an Economic order of single boards showed no such field [ORD3]); with rails, the rail removal ("Depanel boards & edge rail before delivery": paid, one more build day, `assembly.md` section 4) only as the user chooses; "Confirm parts placement: Yes" (`assembly.md`), and where the same second choice stands under it [ORD5], suggest "Do not confirm automatically" to the user: the order page then said the order waits, but the confirmation page of [ORD5] still gave 72 hours (`after-order.md` section 6), so plan the answer within them anyway.
- Read back: the class the order landed in (Economic or Standard) and the assembled quantity.

**Step 8. Upload the BOM and the placement file.**
- Set: the two files from the upload folder (the user clicks the upload buttons if the browser cannot).
- Read back: the number of BOM lines and placements JLCPCB parsed, against the files.

**Step 9. Select and match every BOM line.**
- Set: every line ticked; each line's LCSC number equal to the BOM's.
- Pitfall [ORD4]: a warning "some lines have no part selected" came from one unticked connector row; the order could not go on until every line was ticked and matched.
- Pitfall [ORD3B]: a part JLCPCB calls difficult (a connector: "The processing of this component is difficult. A special component fee of $0.0300 per piece will be charged.") came up unselected, with quantity 0. Select it by hand, then count the selected lines against the BOM again.
- Read back: the quote page counts distinct part numbers, not BOM lines. Fewer items than lines was right, because some numbers stood on two lines [ORD5].
- Read back: the label "Extended" on the BOM page also covers preferred parts, which paid no extended-part fee: more lines were labelled than charged [ORD5] (`parts-library.md` section 2).

**Step 10. Read the exact reason of each warning.**
- Read back: open every warning and copy its text into the order log.
- Pitfall [ORD4]: after selecting all, the remaining warning was only a special-component fee of a few cents per piece on one connector, not a missing part. Do not treat a warning as a blocker, or as harmless, before reading it.

**Step 11. The placement viewer.**
- First read section 6: the viewer's arrow buttons MOVE the selected part, they do not pan the view.
- Check: overview first, then every polarised part zoomed against its silkscreen mark: every IC pin 1, diode band, LED, polarised capacitor, transistor, connector; DNP parts absent; hand-fit parts absent. Save crops in which the mark of every polarised part can be read (neighbours may share one), and look at each. The undo arrow is still grey at the end (section 6).
- Pitfall: rotations come from `parts-library.md` section 8; for production files brought with no board they are UNKNOWN until seen right here. A wrong part or rotation is not fixed in the viewer: it goes back to phase 12 (`phases/13-order.md` step 9). The viewer is the last look before money; at the later placement confirmation the engineer may still change things (`after-order.md`).
- A preview-only upload (two-sided assembly, `phases/11-layout-reviews.md` step 14b) ends here: it is never saved to the cart (step 15) or paid.

**Step 12. Expected engineering query.**
- If the design carries a known oddity (for example a header whose real pitch differs from JLCPCB's library pitch, or a connector that overhangs the edge on purpose), state it in the remark so the engineer does not have to ask.

**Step 13. Order remark.**
- Set: two or three plain lines, prepared in the checklist, that add only what the form fields cannot say. There are two remark fields: the PCB remark takes at most 200 characters, and the assembly remark is a separate field (300 characters were accepted) [ORD3]. Write each text for its own field (board matters in the PCB remark; rails, hand-fit and placement matters in the assembly remark) and count its characters before the order. Example (2-layer panel): rails and mouse bites only on the two short ends; the long edges are final routed edges; hold the panel by its rails.
- An assembly remark or a special option starts an "Advanced option review" after payment; on [ORD5] it took about 4 days before the production file and the placement request came (`after-order.md` section 9).
- Pitfalls: a remark must never contradict a form field; it is not a place for questions. On [ORD4] a remark with several points (hand-fit parts, rail sides, an intended overhang) led the engineer to ask whether to follow or ignore it, which cost an e-mail round. Fewer, plainer lines; anything the panel design can say for itself (the rails) goes into the panel instead, and the tooling holes are the form field's (`assembly.md` section 5).

**Step 14. Customs description.**
- Set: a generic description with its customs (HS) code, as the form offers [ORD4]. No product or board names. On [ORD5] it was a list with sub-lists, each entry with its HS code, and free text only under "Others".

**Step 15. Save to cart and read the cart.**
- Read back: layers, "Confirm production file" (the cart has dropped a form field before, step 3), quantity, finish, assembly class, assembled quantity, rails or panel, price. Compare the price with the expected range in the checklist; ask before going on if it is outside. An empty layer-sequence field in the cart: step 3.

**Step 16. Coupons.**
- Read every coupon offered; they may not stack (seen once, 2026-11). Apply the one with the biggest saving and report which; this is no question for the user.
- Collect it before the checkout, in the Coupon Center [ORD5]. An open "Details" note or the chat bubble can cover "Get Coupon": close it, click, and wait for the message "Coupon Received".
- On [ORD5] no coupon field showed anywhere up to the "Submit Order" button. Name the collected coupon and its saving in the hand-over message, so that the user looks for it before paying.

**Step 17. Shipping and tax terms.** The checkout begins here.
- **One place on the checkout page holds the button of all its three steps [ORD5]: it reads "Continue", "Continue", and then "Submit Order".** Read the label on a fresh look at the page before every click there. "Submit Order" is the user's (step 20).
- Show the user the options as a table and suggest one: the cheapest that meets the user's date, with import taxes and duties prepaid when offered.
- The price of a method appears only after it is selected, in the summary at the right [ORD5]: select each in turn to fill the table.

| Terms seen | Who pays import tax | When | Seen on |
|---|---|---|---|
| IOSS (an example: EU delivery with the import VAT prepaid) | the buyer, inside the checkout total; two EU charges stay for the door (below) | before shipping | JLCPCB [ORD4], CNC [SIS] |
| DDP (all prepaid) | the seller collects it at checkout | before shipping | CNC quote [SIS], JLCPCB [ORD5] |
| CPT | the buyer, billed by the carrier, which adds its own fee | on delivery | JLCPCB [ORD5] |
| FCA | the buyer, billed by the courier | on delivery | cable checkout [SIS] |

- EU delivery, as JLCPCB's checkout page said in 2026-12 [ORD5]: under IOSS two charges cannot be prepaid and are collected at delivery, the EU customs duty (from 2026-07-01, consignments under EUR 150) and a Union Handling Fee (from 2026-11-01, every consignment to a consumer). The methods it offered for an EU address were CPT and DDP; of the two only DDP leaves nothing to pay at the door. Under CPT the carrier's bill comes on top at delivery: say so in the table, so that a lower shipping price is not taken for the lower total.
- Courier and price lists change per destination and weight: read them on the day.
- Read the tax line on the checkout page and record what it says; the records of one order disagreed on whether the tax was inside the total.
- Pitfall [SIS]: the shipping chosen at payment raised one order's total by about a quarter over the quote. Record the landed total after payment, not the cart total.
- Check that an option to ship on the customer's own courier account is not selected [ORD4].

**Step 18. Address.**
- Use the address preset in the account, or the one the user types. The agent does not edit the user's address book. Check the account's default shipping address before building a cart.
- Read back the destination in the order summary and repeat it to the user, above all when the order ships to a collection warehouse (`combined-shipping.md`); seen once: a warehouse destination set but not said.
- Each storefront keeps its own address book (JLCPCB and LCSC separately).

**Step 19. Payment method and fees.**
- Read back: the preselected method and any fee it adds (seen once: about USD 1 on one method); tell the user, who chooses. There was no terms checkbox on the payment page [ORD4].

**Step 20. Hand-over: stop at the order summary or the payment page.**
- The button that creates the order ("Submit Order", "Place order"), paid or not, is the user's (`references/working-rules.md` section 3). Where it comes before the payment page, stop at the summary before it.
- Send the user one message: what is in the order, the total with shipping and taxes, the destination, the payment deadline if a cut-off applies (section 4), the evidence status of the ordering checklist, the e-mails that will come and need an answer (production file within 48 hours, parts placement within 72, as seen on [ORD5], whatever was set), and what they need to do. Notify by the channel agreed in the state file and check that it arrived.
- The user enters the card and pays. If the tool refuses a click before that point (seen once at a sister service, 2026-11: a "Secure Checkout" button), do not work around it: give the user the exact steps (open the cart, choose the saved address, choose the shipping, pay) and the expected total.
- The checkout does not keep its choices (address, shipping, payment method) between visits [ORD3B]: the user sets them again at checkout, so the message names each one to set.

**Step 21. After payment.**
- Verify that the order status changed (for example to "In Production") and save a screenshot.
- Record in `ORDER_LOG.md` and the state file: the order reference and the assembly reference, the date and time of payment, the destination, and the landed total split into PCB, assembly, shipping and taxes.
- Pitfall: an automatic "payment failed" e-mail arrived before a payment that then succeeded on one 2026-11 order. Trust the order page, not that e-mail.
- Offer the watch (`after-order.md`, phase 14); it starts on the user's yes.

## 4. Daily cut-off and review before payment

- **Cut-off:** on [ORD2], paying before 10:00 decided whether production started the same day. The time zone was not recorded; read it on the page. Put the deadline in the hand-over message.
- **Review before payment:** [ORD2] went into JLCPCB's file review after it was submitted (the user's click, step 20); the pay button became usable only after the review passed. [ORD4] was payable at once. What triggers the review (the customer panel, the collection-warehouse destination, or something else) is not recorded. Watch the order page and tell the user when payment opens.

## 5. What the agent never does here

- Type a password or sign in for the user.
- Enter card data or press the pay button, or the button that creates an order, paid or not.
- Tick a terms, compliance or consent box without the user's explicit word for that box.
- Work around a refused click.
- Choose a courier or an option with cost beyond the checklist without asking, or an option the checklist does not name unless price and function are the same (coupons: the biggest saving is applied and reported).
- Edit the user's address book.
- Click option groups by screen coordinates.
- Order on a stock check from a previous day, or on files whose checksum differs from the checksum of the files that were checked.
- Send a chat message or e-mail to the supplier without the user's go.

## 6. Working the placement viewer

Read this before the viewer opens; step 11 says what to check in it, this section says how to move about without moving a part. Seen live on [ORD5] in the order form, tab "Component Placements" ("JLCPCB PCBA Viewer"), worked with a browser extension; the scroll and wheel values below are from it. The placement confirmation after payment is another page (`after-order.md` section 6): on [ORD5] it had no move or rotate buttons, the wheel zoomed about the cursor, and the fit icon showed the whole board again. Read an icon's tooltip before its first click there too; the "never" list holds on both pages.

**Never: these change the placement**
- **The four arrow buttons at the top right of the canvas MOVE the selected part.** Their tooltip reads "Move selected components up/down/left/right". They do not pan. Treat the keyboard's arrow keys the same way.
- The rotate icons (the box with "90" degrees) turn the selected part. A wrong rotation is never corrected here (step 11).
- Never drag in the canvas. On a part, a drag can move it; on empty board it only draws a selection box in 2D and turns the board in 3D. Nothing below needs a drag.

**Proof that nothing moved:** the undo arrow, the second icon at the top left, is still grey. Look at it when the viewer opens and again before you leave, and save a crop both times. If it is not grey, a part was changed: do not go on to the quote. Undo until it is grey, look at that part again, and if any doubt is left upload the placement file again (step 8). After payment there is no second upload: on the placement confirmation page do not confirm, leave the page and tell the user. (The undo itself was not needed yet on a real order.)

**Moving about**
1. The tabs run PCB > Bill of Materials > Component Placements > Quote & Order. After NEXT the page stays scrolled at its foot: `window.scrollTo(0, 150)` brings the toolbar and the canvas into view, 250 to 450 the lower part of the canvas.
2. Switch to 2D: it is clearer than 3D for every check, and it is also the way back when the board was turned.
3. **To see a part, click its ROW in the parts list at the right.** The viewer centres on it, zooms in and paints it cyan. A row with several designators zooms out to show them all.
4. For one small part of such a group: find it by its name on the silkscreen or in the assembly drawing, click it once in the canvas, then "zoom to selection" (the magnifier in a rectangle, grey until something is selected). The icon after it fits the whole board. The canvas has no page elements, so this one click goes by coordinates: take them from a fresh screenshot.
5. The mouse wheel over the canvas zooms about the canvas centre, not about the cursor; a sideways wheel pans. No vertical pan was found: scroll the page, or click the row of a neighbour.
6. The wheel over the parts list scrolls the list to its end, and then the page runs off to its footer: at most 3 ticks at a time. The list also jumps after a selection: take a new screenshot before the next row click.
7. Crop with the browser tool's zoom on the canvas region. Neighbours show in the same crop, and one crop may serve them all when the pin-1 or polarity mark of each can be read in it: a dozen or so crops covered about 100 parts. Where another file says "strip", it means such a crop.
8. **The bottom side:** not recorded (the board of [ORD5] had parts on the top only). Read the toolbar's tooltips to find how the side is changed, and propose the answer for this section.

**What the marks mean**
- JLCPCB's magenta dot is pin 1; a magenta "+" and "-" on a diode are anode and cathode. Compare them with the board's own white marks (the pin-1 triangle or dot; the closed or barred end of the silkscreen is the cathode).
- Magenta circles or squares inside a connector or a module belong to its 3D model. They are not pin 1.
- Bare grey pads: the part is not fitted.
- Not recorded: how a polarised capacitor is marked. Compare the body's band or bevel with the board's "+".
