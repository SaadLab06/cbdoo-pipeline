# WhatsApp — send with the 7 images (Proposals/warehouse_options/img/)

Send the images in order 1 → 7, then this text. Or text first, images after. Both work.

---

## Short version (send this one)

> Ok Lukas, perfect — if everything goes to the top floor then I don't need
> anything about your shelves. That question is dead, forget it.
>
> The only thing in that room that cannot go to the top floor is the toilet.
> Pipes don't move upstairs. So I designed around it.
>
> Here are 4 ways to do it. Same process, same 30 steps, same 110 order boxes,
> same 300 pouches a day. Only the shape changes:
>
> **A — Stack the order boxes higher, not wider.** 9 high instead of 5, so the wall
> is 1.6 m shorter and everything fits away from the toilet. Costs nothing.
> **This is the one I'm building.**
>
> **B — Put the packing table on the short end wall.** Gives 2.4 m for free, box wall
> stays low. Costs one extra belt corner, around 2–3 k€.
>
> **C — I stay 2 m away from the toilet completely.** You get 3.5 m² free for your own
> stock. Costs nothing in money, but the worker prepares one batch of orders instead
> of two.
>
> **D — The packing table goes outside the room** (corridor or next room, by the door).
> No machine on that table, just a person and boxes. Frees 1.5 m instantly.
>
> I'm working with A right now. Nothing is blocking me.
>
> When you have 30 seconds, 2 things that make it exact instead of almost right:
> 1. Stand at the toilet, walk to the end of the room — **how many normal steps?**
> 2. **Which end is the door?** Next to the toilet, or the far end?
>
> Or just send me one photo from the doorway of the empty room. That replaces both.

---

## Why this answers his objection

He said: *"I need you for process working not for place optimisation."*
Every option keeps the process 100% identical. What changes is only where the
furniture stands. Say that sentence out loud in the message — it's the thing he's
worried about.

He said: *"we'll move everything in top floor, so NO it will not be useful."*
That's actually a green light: it confirms the room will be empty, which is exactly
what revision F already assumes. The only fixed obstacle left is the toilet, and a
toilet is not a shelf — it does not move upstairs. That's why the one question that
survives is the toilet, and it's worth asking once, politely, marked non-blocking.

---

## Engineering notes (for us, not for him)

- Room 10.0 × 3.0 × 3.0 m. Across the width rev F already uses **3000 of 3000 mm**:
  900 bench + 1100 walkway + 800 bench + 2 × 100 wall clearance. Zero spare.
- Therefore in any narrower section **only one wall can carry equipment**.
- A 2.0 m long toilet on the south wall removes **1890 mm of bench run** — the
  CHECK + SEAL station (B3, x 6900–9900) sits inside it.
- Assumed toilet = 2.0 m long × 1.2 m deep. All four options hold for a toilet
  between **1.0 m and 2.5 m long**. Exact bin matrix and belt lengths get re-derived
  by `3d/engine/lineparams.py` once the real size arrives.
- Option A bin matrix: 22 × 5 → 13 × 9 = 117 bins (≥ 110). Top bin ≈ 1.9 m, which is
  the existing gantry height — the gantry loads, the gantry presents. No climbing.
- Open assumption drawn with a "?" on every plan: **door position**. Currently drawn
  at the far end (opposite the toilet). Options B and D depend on it.
