# CBDOO — Order Preparation, Step by Step (schemas)

*English translation of Preparation_de_commande_schemas_par_etape.pdf. The original has one diagram per step; diagram caption text is included in italics.*

## Overview

Order preparation: the process, step by step, in schemas. Each step of the process table is reproduced here as-is, with a schema so that an outsider can understand what we are talking about, and, where they exist, the proposed solutions. The step texts come from the table and have not been modified; the fields marked "to be completed" are deliberately left as such.

- 30 steps + options, in 4 blocks
- 3 doypack (stand-up pouch) formats (95% of volumes)
- 300+ pouches per day, peak on Monday
- 3 → 2 operators targeted, without pre-production

**Key information (sheet "Key information"):** 3 doypack (stand-up pouch) sizes for 95% of volumes: 1 g and 4 g in the 85 x 50 x 145 mm format; 10 g in the 110 x 65 x 185 mm format; 20 g in the 130 x 70 x 225 mm format.

Our problem: automate the production line at reduced cost. We do not take the large formats (50 and 100 g) in order to keep the automation line simple. Target throughput: 300 pouches and more per day. Monday peak: about 130 orders to ship all at once (weekend accumulation). Headcount objective: go from 3 to 2 operators. No pre-production: we automate the current on-demand flow. We keep the current sealer. The resins follow exactly the same process as the flowers, which is why they are not listed separately.

Priorities: 1 = to launch now, 2 = depends on a step-1 item (purchase or prior decision), 3 = end-of-project optimization; the options keep "to be validated". Steps 14, 16, 17, 17b, 17.1, 18, 19 and 21 form the conveying chain: to be decided together. The options (orange rows in the table) are avenues not retained at this stage, to be validated.

**Contents:**
- Preparation of the doypacks (steps 1 to 6a) — p. 2
- Filling the pouches (steps 7 to 15) — p. 9
- Weight double check and sealing (steps 16 to 19) — p. 16
- Order assembly and shipping (steps 20 to 30) — p. 22

*Legend: machine / existing solution; software; solid arrow: pouch travel; dotted arrow: human gesture.*

---

## Block 1 — Preparation of the doypacks

### Step 1 — Reception of the labels

**Today:** Reception of the front and back labels.

**Problem:** Size of the reels/spools.

**To put in place:** Same.

**Priority:** 1

**Who:** Karol and Michal

**What to do:** Karol buys the labels; see whether we can make savings on volume? @michal see whether the size of our reels is right for the labeller-printer.

**Extra:** We buy the back labels already printed and the front labels partly printed (a second printing pass on these front labels is required).

*Reels of labels received: back already printed, front partly printed (2nd printing on the fly). Back labels; front labels; labeller-printer (steps 2 and 5); reel size to be validated.*

---

### Step 2 — Back labelling of the doypacks

**Today:** Manual labelling of the back labels onto the doypacks.

**Problem:** Manual sticking.

**To put in place:** Automatic labeller (the same one as in step 5).

**Target problem:** Purchase of the equipment. Which labeller-printer to buy? From which supplier? What characteristics?

**Gain:** Ends the manual sticking of the labels.

**Priority:** 1

**Who:** Michal

**What to do:** Labelling machine + integrated printer.

**Extra:** Label size @Karol to be passed to Michal / roll size (reel thickness) / must be connectable to the computer / must be able to print several sizes; ask what is the maximum doypack size that can be put in the printer / see the machine in action on video with our types of doypacks before buying.

**Proposed solution:** a single machine for both faces. In "apply-only" mode, it sticks the pre-printed back labels onto a weekly buffer stock, off-line: the line then has only one label to handle in flow (the front, step 5). Specification to require from the supplier: high-stack feeder with autonomous running, integrated printing, PC connection (Ethernet or USB) drivable by jobs, multi-width adjustment, and a test video on our doypacks before purchase. The table-labeller lead identified by Michal enters this comparison: to be checked point by point against this specification, with video as support.

*Weekly session, off-line (15-20 min). Stack of blank doypacks (one single format); friction rollers; applicator only (print head inactive); reel of pre-printed back labels; back label applied; output stack. Buffer shelf (existing) arranged by format: F1, F2, F3.*

---

### Step 3 — Storage of the back-labelled doypacks

**Today:** Storage of the back-labelled doypacks on the shelf.

**To put in place:** Same.

**Priority:** 3

**Who:** Karol

**What to do:** Define the best location (last step).

**Extra:** To be optimized right at the end.

*Storage shelf: location to be defined at the end of the project.*

---

### Step 4 — Printing of the front labels

**Today:** Printing of the front labels (how exactly — what is Lucho's process?) / printing of the variety name, the grammage, the batch and the dedicated bin (example A11).

**Problem:** Superfluous human intervention? Source of error?

**To put in place:** Printing launches automatically.

**Target problem:** Do the automation — which program, which settings for the QR code.

**Gain:** Less human intervention.

**Priority:** 1

**Who:** Karol

**What to do:** Put the automation in place.

**Extra:** Define the QR code system.

**Proposed solution:** the system (n8n) pulls the paid orders, composes the print queue (sorted by variety then by grammage) and sends the job directly to the labeller-printer. Proposed QR content: order number + reference. It is this QR that then gives the weighing target at the double check, the sorting destination, and the content to verify at shipping, read pouch by pouch: a pouch discarded along the way throws nothing off.

*Printing launches on its own: the system composes the queue and sends the job to the labeller-printer. Paid orders (online shop) → System (n8n) composes the queue + QR → labeller-printer, direct print job. QR = order number + reference: read pouch by pouch at each station, without sequence counting.*

---

### Step 5 — Front labelling, printed and applied

**Today:** Manual labelling of the front labels onto the doypacks without QR code.

**Problem:** Manual sticking.

**To put in place:** Labeller + automatic printing.

**Target problem:** Purchase of the equipment. Which labeller-printer to buy? From which supplier? What characteristics?

**Gain:** Ends the manual sticking of the labels.

**Priority:** 1

**Who:** Michal

**What to do:** Labelling machine + integrated printer as a first step, then in a second step add the QR code.

**Extra:** Read the additional info of step 2 + in a second step define the QR code.

**Proposed solution:** the machine pulls the doypack from the bottom of the stack, prints the label for THIS pouch (variety, grammage, location in plain text, then QR in a second step) and applies it on the fly, in the exact order of the queue composed at step 4. One stack = one format: switching the stack between formats is a tool-free adjustment (guides + door), and the queue is organized by format to make it rare.

*Cross-section view: feeder, print-and-apply head, conveyor/belt (the whole = module 1 of the train, 2.4 x 0.8 m). Stack: 1 single format, reloaded from the top while running; friction rollers: pull the doypack from the bottom of the stack; separation door: set to the thickness, 1 part only; thermal transfer head prints the front label; reel of blank labels + transfer film; applicator: applies on the fly, without stopping the doypack; front label + QR; toward the opening.*

---

### Step 5a — OPTION: automatic opening of the doypacks

*OPTION: avenue not retained at this stage, to be validated.*

**Problem:** Opening by hand.

**Imagined target:** Opening of the doypacks by a suction-cup + compressed-air system.

**Target problem:** Purchase of the equipment. What to buy? Define whether it is necessary and for which products.

**Gain:** To be validated.

**To put in place:** After validation: opening system — suction cup + compressed-air jet.

**Priority:** To be validated.

**Who:** Karol, Michal, Lucho

**What to do:** Define whether it is useful and, if so, for which products; calculate the time saving.

**Proposed solution:** the station fixes at the end of the labeller's conveyor/belt: the pouch arrives against a trapdoor, 2 suction cups underneath (mounted on the trapdoor) + 2 on top spread the faces apart (the zip opens), an air jet deploys the gusset at the bottom, then the trapdoor swings and the pouch falls open, mouth up, guided by a chute. Two purchasing paths: the manufacturer option, to be requested in the labeller consultation (with a video of 50 consecutive openings without failure on our doypacks), or an assembly with standard components (bellows suction cups, venturi, solenoid valves, mini-cylinders, ESP32). This mechanism is the standard of pre-made pouch machines: it does not exist as a stand-alone off-the-shelf machine.

*Cross-section view: no one pushes the pouch, it descends by gravity from the conveyor/belt (module 1) to the bin (module 3). Working height ~95 cm; stop; photocell: pauses the belt 2-3 s; opening station (see sequence below); tilting trapdoor: the floor of the pouch; chute: straightens the pouch mouth-up, guided descent ~40 cm, gravity only; cell: counts the drop. Carousel (step 4), applied lower: the current bin waits under the chute. 1: grip; 2: opening; 3: the trapdoor opens; the lower suction cups are mounted on the trapdoor: it is the floor; zip open + gusset deployed: the pouch is still held; vacuum cut + trapdoor swung: nothing left underneath, direct drop.*

---

### Step 6 — Placing of the labelled doypacks by variety

**Today:** Places the labelled doypacks by variety and size on the table.

**Problem:** Sorting by hand at each stuck label.

**Imagined target:** The opened doypacks are labelled in sequence by the machine; the preparer just has to collect them and sort them.

**Target problem:** The preparer will collect the doypacks of the format across all varieties in sequence. He must himself "cut the stack" and place each variety separately.

**Gain:** No gain, but mandatory with the introduction of the labelling machine.

**To put in place:** The operator collects the labelled doypacks from the labeller by hand, places the 1 and 4 g on the table, each variety has its own stack, then prints the 10 g, places them in the corresponding stack, likewise for all formats. Define a process (see camera).

**Priority:** 1

**Who:** Karol, Michal, Lucho

**What to do:** Do the target of step 6 as a first step.

**Proposed solution:** since the print queue is sorted by variety then grammage, the stack cuts always fall at the same place: a separator (a cover page printed between two varieties, or a simple colored dot) makes the cut visible without reading the labels.

*Machine output: the preparer cuts the stack and places each variety separately, format by format. Labeller output; variety 1; variety 2; variety 3; one stack per variety, formats stacked in printing order.*

---

### Step 6a — OPTION: automatic sorting by bins (carousel)

*OPTION: avenue not retained at this stage, to be validated.*

**Today:** Places the labelled doypacks by variety and size on the table.

**Problem:** Sorting by hand at each stuck label.

**Imagined target:** The opened doypacks are sorted by category into dedicated bins.

**Target problem:** There are more than 300 references on some weekends, the majority of the references have small quantities, it would take an enormous quantity of bins to be able to place variety 1 1g, variety 1 4g, variety 1 10g, variety 1 20g, etc. into a bin. The idea that comes to mind is that a variety can fall into the same bin and the operator counts the labels at the next step. Problem of the speed of step 5a and of the space needed to put the doypacks in a dedicated bin.

**Gain:** Complicated to define, because multiplying the back-and-forth between the small-quantity bins and the filling table may lose more time than it saves.

**To put in place:** Opening system — suction cups + compressed-air jet + photocell that counts the number of pouches + the pouch falls open, mouth up, into the bin dedicated to the variety + photocell that counts the number of pouches + a "carousel" or "bin kennel" system that moves one notch at each new variety, bin 1 = one variety.

**Priority:** To be validated.

**Who:** Michal + Karol

**What to do:** To be defined whether it is really profitable, because there are many varieties that have only 2-3 doypacks, so the preparer will have to go to the bins, take the bin, for 1 doypack? Time loss. Watch out — perhaps over-optimization.

**Proposed solution:** if the option is validated one day: turntable placed under the drop of the opening station, 1 bin = 1 variety (since the queue is sorted by variety, all pouches of the same reference fall into the same bin, all formats combined, which answers the concern about the number of bins), photocell that counts the drops, notch at the change of variety, last position = miscellaneous bin for the small series grouped at the end of the queue. The number of positions is calculated on the order history: distinct varieties per session + miscellaneous bin + margin.

*DIV; NEMA23. Drop point (under the opening station): the current bin receives all the pouches of the same product, the cell counts each drop; IR cell; notch by one step when the count is reached. 8:00 a.m.: operator 1 carries the full bins (3 m). Weighing table, step 5; MISCELLANEOUS bin (small series); prep station 2, step 9. Drawing: working baseline at 12 positions (final number to be calculated, see box).*

---

## Block 2 — Filling the pouches

### Step 7 — Taking the pile and guidance via the tablet

**Today:** Take a pile of doypacks (one pile = one variety with several formats 1, 4, etc.) and put it on the workstation.

**Imagined target:** Depending on 6 or 6a, take the contents of the bin from step 6a (or directly the stack from step 6), scan a doypack, the variety in question appears on the tablet next to the filling station. The tablet indicates how to organize the number of doypacks dedicated per scale (if 20 doypacks 1g, then put 5 doypacks 1g to the right of each scale); it also indicates the total number of doypacks of the variety to do.

**Target problem:** The QR code must be put in place on the labels, but we can start without QR code; the tablet only indicates the current variety and the number of doypacks per weight.

**Gain:** The preparer does one variety at a time (reduced risk of error). He works weight by weight, so he also reduces the number of errors.

**To put in place:** After validation: put the tablet in place at the filling station.

**Priority:** 2

**Who:** Karol

**What to do:** To be defined with the following steps of the filling — what to put on the tablet.

**Proposed solution:** a single tablet screen that advances in 4 steps: confirmation of the variety at the scan, distribution of the doypacks to the right of each scale, tare, then live weighing. The order of the tasks (which variety, which grammages first) is a system parameter, modifiable without touching the hardware; the tablet also indicates when to change the labeller's stack to move on to the following formats.

*Top view: a pile of empty doypacks to the right of each scale, the eye stays on the indicator lights. x5, x5, x5, x5; conveyor/belt; check (step 6); LED indicator on each scale + a pile of doypacks to its right (distributed: screen 2); preparer: zero displacement; tablet; bulk bag; small table: tablet + bulk bag, a mini-bag of small buds sewn to the bag; full bins from step 4.*

*1: takes a bin; 2: scan of a label + YES; 3: distributes then weighs in waves of 4; 4: zip, conveyor/belt.*

*Step 1: variety — "Variety scanned: confirm it? YES". Step 2: distribution — "1 g: 20 pouches; place 5 doypacks to the right of each scale". Step 3: tare — "Place the 4 empty cups/scoops; TARE". Step 4: live weighing — 1.00 g / 0.99 g / 0.86 g / 0.00 g.*

*Green: good weight; orange: complete with small buds (mini-bag); red: weight missing; yellow: too much weight. These states are shown primarily on the indicator light of each scale, as a reminder on the tablet. Validation of a pouch: target reached (green), then scale back to 0 (cup/scoop put back empty): countdown decremented.*

---

### Step 8 — Selection of the variety on the picking shelf

**Today:** Manual selection of the variety on the picking shelf.

**To put in place:** Same.

**Priority:** 3

**Who:** Karol

**What to do:** Define the best location (last step).

---

### Step 9 — Opening of the doypacks at filling

**Today:** Opening of the doypacks, first variety, grammage 1 4 10 etc., then second variety, grammage 1 4 10 etc., manually.

**Problem:** Opening by hand.

**Imagined target:** The doypacks are already opened at step 6.

**Target problem:** Not sure it is profitable in terms of time; it is not necessarily necessary to open all the doypacks deeply — for the 1g no problem, problematic for the other volumes, which ones?

**Gain:** Not lose time filling badly-opened doypacks.

**To put in place:** Define the time it takes.

**Priority:** 3

**Who:** Karol

**What to do:** First put step 6 in place.

*Picking shelf: selection of the variety, location to be optimized at the end of the project. Depending on the choice of steps 5a and 6: pouches already opened by the machine, or opening by hand at filling. Already opened (5a); otherwise: open by hand, depth according to the format.*

---

### Step 10 — Weighing on 4 connected scales

**Today:** Manual weighing of the product one after the other on a scale.

**Problem:** Waiting for the weight calculation, one doypack after another.

**Imagined target:** The operator has 4 connected scales in front of him. He weighs 4 products at once (1 bud on the first scale, then 1 bud on the second, etc., he comes back to the first and adjusts, etc.). A green color is displayed as soon as the target weight is reached. He fills 4 doypacks in sequence.

**Target problem:** Which scale to buy, what is the number of scales in front of the preparer.

**Gain:** The preparer does not have to wait for the scale to indicate the weight of the deposited bud. He saves time by doing the same action 4x.

**To put in place:** The system of multiple connected scales.

**Priority:** 1

**Who:** Karol and Saad

**What to do:** See the possibilities of the connected scales; it is possible that they are connected to the tablet and the system, in order to know that we are weighing 1g, then 4g, etc. automatically? Is it possible to have a validation system? If the weight is good from the start it indicates the scale in green, for example.

**Proposed solution:** yes to all three questions: scales with a serial output stream their weight continuously to the system, which knows the current target (variety and grammage coming from the tablet) and drives an indicator light on each scale: green = good weight, and the same light can display "almost, complete with small buds", "weight missing" and "too much weight". The thresholds and colors are defined in our application, not in the scale: adjustable at will. 4 stations = the reach zone of a motionless operator; the number remains to be confirmed in the field, the installation is designed to accommodate more.

*4 connected scales: 1 bud on each, back to the first, adjustment; the light turns green at the target weight. Scale 0.01 g (x4); connected to the tablet and the system: the target (1 g, 4 g...) loads on its own, the weighing is logged.*

---

### Step 11 — Filling with the adapted cup/scoop

**Today:** Filling of the doypack manually.

**Problem:** The cup/scoop is not adapted, sometimes flowers fall next to the doypack.

**Imagined target:** Manual filling with an adapted tool. The cup/scoop is adapted to save the maximum time. The preparer just has to take the opened doypack, insert the "tail" of the cup/scoop and pour.

**Target problem:** Define which is the best cup/scoop, 3D-print it? And order it.

**Gain:** Faster filling of the doypacks.

**To put in place:** Optimized filling system.

**Priority:** 1

**Who:** Karol and Saad

**What to do:** Which is the best cup/scoop to fill the doypacks easily.

**Proposed solution:** pouring cup/scoop with a handle on the left and a conical spout (the "tail") on the right: weight reached, you grab it, you slip the mouth of the doypack over the spout, you pour, you set it down. 3D printing in food-contact material, spout designed on the real dimensions of our mouths (2 sizes: one for 1-4 g, one for 10-20 g, changed with the labeller's stack), or a commercial stainless-steel funnel-scoop. A round-tipped stainless-steel rod on the table unblocks the stubborn pours.

---

### Step 12 — Closing of the doypack

**Today:** Closing of the doypack manually.

**To put in place:** Same.

*Section of a station: we weigh above the table, we pour with the spout into the doypack held by hand. Scale 0.01 g; handle; pouring spout; doypack taken from the pile, held by hand; pile of doypacks to the right of the scale; stainless-steel rod.*

*1: pass 1, one bud per cup/scoop over the 4 stations; 2: pass 2, adjust: the scale light turns green; 3: take a doypack from the pile, slip it onto the spout, pour; 4: put the cup/scoop back down (return to 0 = validated), zip, control conveyor/belt. Closing of the zip by hand, after filling.*

---

### Step 13 — Tare

**Today:** Tare on the scale.

**Problem:** Tare after each filling.

**Imagined target:** The tare is done automatically when the weight returns to 0 (after filling the doypack with the cup/scoop (you have to lift the cup/scoop so that the current doypack is indicated as finished)) OR click on the scale and it resets the 4 scales to 0.

**Target problem:** Buy the equipment and connect them together (connected scale, tablet of the preparation table, order computer) and see the possibilities of each item.

**Gain:** The preparer no longer has to do the tare each time — either he no longer does it at all, or he does it once for 4.

**To put in place:** Optimized tare system.

**Priority:** 1

**Who:** Karol and Saad

**What to do:** See what is possible to do / find out.

**Proposed solution:** the two modes coexist: the return to 0 (cup/scoop emptied then put back empty) serves both as validation of the current pouch and as automatic re-taring, and a TARE button on the tablet resets the 4 scales to zero at the start of each wave. Since each cup/scoop has a known weight, putting the wrong set of cups/scoops is detected on its own.

*Tare: automatic when the weight returns to 0 (cup/scoop lifted then put back empty), or one button for the 4. Weight returns to 0 = pouch valid + tare, without any gesture. OR — TARE: the 4 scales, a single click for the wave.*

---

### Step 14 — Placing toward the rest of the process

**Today:** Places the doypacks in a bin associated with the grammage (1 bin per weight variation, 1 bin 1g, 1 bin 4g, etc.).

**Problem:** The preparer must aim and place each doypack in the associated bin; the bins tend to overflow.

**Imagined target:** Places the doypacks on a conveyor/belt and they are carried automatically toward the double check and sealing.

**Target problem:** Which conveyor/belt to buy and how to set it relative to the rest (speed, throughput and positioning).

**Gain:** No more sorting by grammage bin needed.

**To put in place:** See with an industrial automation specialist.

**Priority:** 2

**Who:** Saad

**What to do:** Describe what we would like to have.

**Proposed solution:** a single placing rule, without an extra gesture: flat on its back (QR facing up), mouth toward the sealer edge, one pouch per mark marked on the edge of the conveyor/belt. It is the preparer who does the spacing, at the natural rhythm of his weighing: the orientation is fixed once and for all and nothing else turns the pouch over up to the sealing. The speed and throughput are then set at the control station (specification at step 17).

---

### Step 15 — Loop over all products

**Today:** Redo 8-9-10-11-12-13-14 for all the products.

*Done with the grammage bins: the zipped pouch leaves flat on the conveyor/belt, QR facing up, mouth on the sealer side. Toward the double check; one pouch per mark: the spacing is done at placing. Steps 8 to 14; next variety, until the end of the products.*

---

## Block 3 — Weight double check and sealing

### Step 16 — Automatic arrival at the double check

**Today:** Manual taking of the grammage bin from step 14 (the bin of the 1g for example, or the bin of the 4g) to place it in front of the double-check scale.

**Problem:** The preparer must bend down to take the bin, sometimes it overflows and the doypacks fall on the floor.

**Imagined target:** The doypacks of all sizes go automatically toward the double-check scale.

**Target problem:** Which conveyor/belt to buy and how to set it relative to the rest (speed, throughput and positioning).

**Gain:** Automatic.

**To put in place:** See with an industrial automation specialist.

**Priority:** 2

**Who:** Saad

**What to do:** Describe what we would like to have.

*No more bin to carry: the conveyor/belt brings all the formats, out of order, up to the double-check scale. Scale; formats 1-4 g, 10 g, 20 g mixed: the target is read pouch by pouch (QR).*

---

### Step 17 — Automatic weight double check

**Today:** Manual weight double check.

**Problem:** Manual check.

**Imagined target:** The machine automatically verifies the weight of the doypack and looks at whether it matches the label.

**Target problem:** Which machine to buy? To 0.01g accuracy? Vibration problem? QR code reader — each doypack can have a different weight?

**Gain:** Automatic.

**To put in place:** See with an industrial automation specialist.

**Priority:** 1 (here the priority depends on the machine to buy as a priority, whether we go for full automatic or not).

**Who:** Saad

**What to do:** Describe what we would like to have.

**Extra:** Take into account that each doypack has a different weight. The conveyor/belt may bring a 4g then a 20g then a 10g in sequence, without a defined order; the machine must associate each doypack with a weight.

**Proposed solution:** specification of the weight-control + transfer station (for integration). Scope: unit weighing of each closed doypack (zip closed, not yet sealed), reading of the QR to know the grammage target, OK/NOK verdict, then transfer toward the sealing. 3 formats handled: 1-4 g, 10 g, 20 g. The 50 and 100 g do not pass through this station (manual control).

Input / output: input: doypack placed flat on its back, QR facing up, mouth on the sealer side, on conveyor/belt 1 (buffer) with metering gate. Upstream station: to be completed. Output: conveyor/belt 2, in a straight line toward the sealer. No change of axis between the input and the sealer. Evacuation of the NOK: to be completed (stop + manual recovery, or dedicated ejection).

Decisions settled: static weighing, no dynamic checkweigher (0.01 g required, the best checkweigher on the market is at ±0.08 g); QR reader mandatory at this station (3 formats mixed in the flow, the target is read pouch by pouch); control before sealing (correction possible without destroying the pouch); rectilinear axis kept (the sealer must be fed in a straight line); 2-axis pusher (Z cylinder + X cylinder) with soft silicone lip (the 1 g is nearly flat, film + a 1-2 cm bump, a rigid blade rides up onto it; a finger-wheel discarded: push tangent to the circle, lifts the pouch); conveyor/belt 2 faster, rough-top belt, set 2-3 mm lower (it catches the leading edge and pulls the pouch, the lip only pushes 2-3 cm); scale on an independent column and slab + plexi windshield (the 0.01 g imposes vibration decoupling and protection against air currents).

Cycle (about 3-4 s, i.e. 15-20 pouches/min; target throughput to be completed): 1. the metering gate releases a pouch; 2. the pouch slides onto the dead plate, 5 mm clearance on each side, no contact with the belts during weighing; 3. QR reading, loading of the target; 4. scale stabilization, weight reading; 5. verdict, LED light; 6. the Z cylinder lowers the lip behind the pouch, the X cylinder sweeps 2-3 cm, Z rises, X returns above.

Interfaces to wire: scale on serial link, automatic/continuous emission mode (no PRINT press), documented protocol; QR reader USB-HID; actuators and sensors (metering gate, Z cylinder, X cylinder, tricolor LED light, 2 photocells) driven by a proposed ESP32, feedback to the PC. Logic: QR gives the target of the format; raw reading; net = raw minus tare; verdict; command of the transfer. Tare: average tare per format, or tare per pouch if a 2nd scale upstream. Logging per pouch: to be completed. Orchestrator / control PC: to be completed.

Dimensions (dimensioned on the 20 g, flat footprint 130 x 225 mm): dead plate 250 x 150 mm, HDPE 3 mm; conveyor/belt 1 and 2 belts of width 150 mm or more; soft lip 140 mm wide; X-cylinder travel 120 mm with registration, or belt-driven slide 300 mm to sweep the whole plate; travel / rest height of Z cylinder = thickness of the flat 20 g + 15 mm (provisional 40-45 mm, dimension to be measured). The 2 small formats are placed within the footprint of the large one, leading edges aligned near conveyor/belt 2, lip at rest on the upstream side.

Note on the avenues explored in parallel: the accept/reject threshold scale (green/red verdict on placing) is the same building block as the scale of this station: it serves as-is in semi-automatic mode while the transfer is being built. The dynamic checkweighers remain set aside by the 0.01 g requirement, in favor of the static weighing described here.

*Side view: spaced flat placing, static weighing at a standstill, restart by the cyclic pusher. ~40 cm; QR reader (above); photocell: plate occupied = conveyor/belt 1 on pause; 0.01 g; cyclic pusher: descends, pushes 2-3 cm, rises and clears; conveyor/belt 2: faster, set a little lower; sealer (step 7), same axis.*

*Top view: the placing rule and the ejection of rejects. Reject bin; plate 0.01 g; pusher; sealer (step 7). Black square = QR, always facing up; orange stroke = the mouth, always on the sealer side (bottom edge); small strokes on the edge = placing marks (~40 cm); the ejection is done during the stop: the queue is not touched.*

---

### Step 17b — Wrong weight: ejection

**Today:** If wrong weight, then go back to step 10 with the product badly weighed at this step.

**Problem:** Manual check.

**Imagined target:** If wrong weight, the products are expelled into a bin. Go back to step 10.

**Target problem:** Which machine to buy?

**Gain:** Automatic.

**To put in place:** See with an industrial automation specialist.

**Priority:** 2

**Who:** Saad

**What to do:** Describe what we would like to have.

**Proposed solution:** the ejection is done during the weighing stop, on the back side of the pouch: the queue is not touched. A pouch with an unreadable QR takes the same exit, by default.

---

### Step 17.1 — Valid weight: direction sealer

**Today:** Doypacks with validated weight are placed in a bin.

**Problem:** Manual.

**Imagined target:** The doypacks go automatically toward the sealer.

**Target problem:** Which conveyor/belt to buy and how to set it relative to the rest (speed, throughput and positioning).

**Gain:** Automatic.

**To put in place:** See with an industrial automation specialist.

**Priority:** 2

**Who:** Saad

**What to do:** Describe what we would like to have.

*Wrong weight: the pouch is expelled into a bin, then re-weighed at filling (return to step 10). Reject bin; re-weighing at filling. Valid weight: the pouch continues straight on, on conveyor/belt, toward the sealer: no more intermediate bin. Sealer (step 18).*

---

### Step 18 — Automatic sealing on the fly

**Today:** Semi-automatic sealing, the operator puts the doypacks into the sealer one by one.

**Problem:** Manual.

**Imagined target:** Automatic sealing, the doypacks go automatically via a conveyor/belt toward the sealing machine. We keep the same machine. It is no longer an operator who places the doypacks into the machine but an automatic mechanism (via conveyor/belt?).

**Target problem:** Which conveyor/belt to buy and how to set it relative to the rest (speed, throughput and positioning).

**Gain:** Automatic.

**To put in place:** See with an industrial automation specialist.

**Priority:** 2

**Who:** Saad

**What to do:** Describe what we would like to have.

**Proposed solution:** the current band sealer works flat, the mouth of the pouch overhanging the edge of the conveyor/belt passes into the side slot, at a matched speed. Since the zip is already closed, the flowers are enclosed under the zip and the weld (above the zip) stays clean even flat. Most band sealers of this type can be configured horizontally as well as vertically (pivoting head): to be verified on our exact model; as a variant, if the flat test disappoints, a gravity tilt-straightener at the end of the conveyor/belt sets the pouch upright in front of a vertical slot.

*Top view: the mouth overhangs the edge of the conveyor/belt and passes flat into the sealer slot. VEVOR band sealer, mounted horizontally (existing); the mouth is grabbed by the belts, weld on the fly, above the zip; drop into the bucket of the gantry (step 8). The zip is already closed: the flowers are enclosed under the zip, the weld stays clean even flat.*

---

### Step 19 — Sealer output: toward the sorting

**Today:** The sealed doypacks fall into a common bin.

**Imagined target:** The doypacks continue on a conveyor/belt toward step 21.

**Target problem:** Which conveyor/belt to buy and how to set it relative to the rest (speed, throughput and positioning).

**Gain:** Automatic.

**To put in place:** See with an industrial automation specialist.

**Priority:** 2

**Who:** Saad

**What to do:** Describe what we would like to have.

**Extra:** Define the size of the bins.

*No more common bin: the sealed pouches continue on the conveyor/belt toward the per-order sorting (step 21). Size of the bins to be defined. Sealer; per-order sorting (step 21).*

---

## Block 4 — Order assembly and shipping

### Step 20 — Delivery note and order items

**Today:** The preparer fills each bin present on the shelf with the delivery note and items present in each order (usually a gift, lighter-style). Each bin is linked to an order.

**Problem:** Manual.

**Imagined target:** This step is done directly at the shipping table.

**Target problem:** Step 21 must be put in place.

**Gain:** Manual, but everything is done at the shipping table.

**To put in place:** See with an industrial automation specialist.

**Priority:** 2

**Who:** Saad

**What to do:** Describe what we would like to have.

**Proposed solution:** the delivery note prints at the scan of the bin at the shipping table (step 24) and the items are added at the same moment: nothing more to prepare in advance in the bins.

*Today: delivery note + gifts put in each bin on the shelf; tomorrow: everything is done at the shipping table. Shelf: one bin per order, delivery note + items added here — today. Shipping table (step 24): delivery note printed at the scan, items added there — tomorrow.*

---

### Step 21 — Automatic sorting of the pouches toward their order

**Today:** The preparer places all the doypacks one by one into the associated bins (each doypack has an associated bin number, for example A11, Shelf A, first floor, first position).

**Problem:** Manual.

**Imagined target:** An automation reads the QR code of each sealed doypack, finds the associated order and drops it into the bin of that order. About 130 bins, extensible to absorb the Monday run. The 3 formats arrive mixed, without a defined order.

**Target problem:** Which sorting technology (gantry, bin carousel, linear sorter, arm...)? What throughput? How does the system associate a physical bin with an order? What happens if a bin is full or if an order arrives in several batches? What cost?

**Gain:** Automatic.

**To put in place:** See with an industrial automation specialist.

**Priority:** 2

**Who:** Saad

**What to do:** Describe what we would like to have.

**Extra:** About 130 orders max, so 130 bins, possibility of increasing this number to do the Monday run (the longest, because there is the whole weekend to ship) all at once.

**Proposed solution:** proposed technology: a 2-axis gantry above a bin matrix (3D-printer mechanics, the most documented there is) with a tilting bucket and an on-board QR reader: the pouch falls into the bucket, the QR is read, the system returns the coordinates of the bin of ITS order, the gantry moves there and tilts. Bin-order association: each order receives a bin at the composition of the session, each bin carries its own position QR. Full bin or order in several batches: neighboring bins linked by the system, the allocation is done in points according to the formats. Reading pouch by pouch, without a defined order: the 3 mixed formats pose no problem, and an unreadable QR goes into a recovery bin without stopping the machine. The matrix is dimensioned on the Monday peak (about 130 bins), extensible by adding rows.

*Top view: 2-axis gantry above the matrix (2.7 x 2.0 m on the floor). 5 XL bins; X axis; carriage + bucket (on-board QR reader); drop from the sealer (fixed point); LED per bin: pouches missing / awaiting 50-100 g / order complete; removal of the green and orange bins by the west edge/border only: matrix off-limits to hands; recovery bin: unreadable QR — placed here, handheld scanner + re-injection.*

---

### Step 22 — Handling of the bins

**Today:** Handling of the bins in the shelf.

**Problem:** Manual.

**Imagined target:** Handling of the bins from the previous step (step 21).

**Target problem:** How to handle?

**Gain:** None, but currently mandatory AND with the automation of step 21.

**To put in place:** See with an industrial automation specialist.

**Priority:** 2

**Who:** Saad

**What to do:** Describe what we would like to have.

**Proposed solution:** one LED per bin guides the handling (pouches missing / awaiting a complement / order complete) and the bins are removed by the edge/border of the matrix, never over the top.

---

### Step 23 — Emptying the bin onto the shipping table

**Today:** Emptying the bin onto the shipping table.

**To put in place:** Same.

**Who:** Karol

**What to do:** Is there something to optimize here?

*Handling of the bins from the matrix: removal by the edge/border, guided by the colors. Pouches missing; awaiting a complement; order complete; removal on the edge/border side, never hands in the matrix. Emptying of the order bin onto the shipping table.*

---

### Step 24 — Scan of the bin: the order on screen

**Today:** Position the products well (on their back) so as to have the label of each product visible & check the preparation sheet whether all the products match the order.

**Problem:** The preparer can mistake the order if it is not the right delivery note in the bin.

**To put in place:** Scan the bin of the order, it appears on the tablet screen, the preparer positions the products on the table so that the labels are visible.

**Target problem:** Buy the scanner and the tablet and the printer for the delivery note.

**Gain:** The preparer no longer has to verify the order number, everything is automated as soon as he scans the bin. All the information is displayed on the screen. No more need for a paper sheet.

**Priority:** 1

**Who:** Saad

**What to do:** See the automation with the tablet and the QR code of the order connected. Each bin has a dedicated QR code.

**Proposed solution:** at the scan of the bin's QR, the screen displays the expected content of the order and the delivery note prints at the same moment; the ancillary products are scanned one by one and ticked on the screen: the carrier label only comes out if everything is there.

*Packing table (existing). Screen: content of the bin + ancillaries to take; handheld scanner; webcam on boom arm; USB pedal: photo of the open parcel; printer, carrier labels; ancillaries shelf (behind): oils, gummies, accessories — picked and scanned one by one; GREEN bin from the matrix; departure zone, by carrier.*

---

### Step 25 — Automatic photo of the parcel

**Today:** Manual photo taking + writing the order number on a phone + manual sending to a Signal group.

**Problem:** Manual.

**To put in place:** The preparer clicks a button, the camera takes a photo and sends it for the remote double check.

**Target problem:** Which camera? What settings to see the doypacks well?

**Gain:** Automatic.

**Priority:** 1

**Who:** Saad

**What to do:** Create the system.

**Proposed solution:** fixed camera on a boom arm above the table, framed once and for all on the parcel zone; the click (button or pedal, hands free) triggers the photo, which is automatically named with the order number and archived with a link in the order folder: nothing more to type, no more manual sending.

---

### Step 26 — Closing and putting in the envelope

**Today:** Closing of the order and putting in the envelope.

**To put in place:** Same.

*One click: the camera takes the photo of the open parcel and sends it for the remote double check. Button; remote double check (step 27); photo named with the order number. Closing of the order, putting in the envelope or foliopak.*

---

### Step 27 — Remote double check

**Today:** Remote double check.

**Problem:** Catherine must check several pieces of information.

**To put in place:** Remote double check, and if an error on the order, notification on the preparation tablet.

**Target problem:** Connect the tablet to the system.

**Gain:** Reduction of the number of pieces of information to check.

**Priority:** 2

**Who:** Saad

**What to do:** To be done after step 25.

**Proposed solution:** the photo named with the order number (step 25) arrives with the expected detail of the order already displayed next to it: a single thing to verify, the match. In case of error, one click sends the notification directly to the preparation tablet, with the order number concerned.

---

### Step 28 — Deposit in the carrier bin

**Today:** Deposit in the bin associated with the carrier.

**To put in place:** Same.

*The photo goes to the remote double check; in case of error, direct notification on the preparation tablet. Photo of the parcel (step 25); remote verification; if error: notification on the preparation tablet. Carrier A; carrier B; carrier C.*

---

### Step 29 — Counting of the parcels by carrier

**Today:** Counting of the number of parcels per carrier before shipping.

**Problem:** Carrier-bin error.

**To put in place:** Count and validate the number on the tablet.

**Target problem:** Put the tablet system in place.

**Gain:** No more shipping error.

**Priority:** 1

**Who:** Saad

**What to do:** To be defined.

**Proposed solution:** the system knows the carrier of each order shipped for the day: the tablet displays the expected count per carrier, the preparer counts his piles and validates; any discrepancy blocks and is seen before the carrier's pickup.

---

### Step 30 — Shipping

**Today:** Shipping.

**To put in place:** Same.

*Count and validate the number of parcels per carrier on the tablet: no more bin error. Carrier A: 12; carrier B: 7; carrier C: 4; VALIDATE. Handover to the carriers.*
