# Update — double-check, sealing, final bin

Send as text. No images needed.

---

## Send this

> Update on the last part of the line — double-check, sealing, and the final
> bin. These three now work as one connected idea, and here's exactly how.
>
> **Double-check.** No change from what we discussed: the worker weighs each
> bag by hand on the same 0.01 g scale, and its QR code gets read at the same
> time. That QR read is what makes everything after it possible — the system
> knows where a bag is going before it's even sealed.
>
> **Sealing.** A belt carries the good bags from double-check over to the
> sealing area. Instead of arriving one at a time in a fixed spot, they drop
> into a small tray that can hold a few bags at once. A camera looks into
> that tray, works out exactly where each bag is sitting, and tells the arm
> where to pick from. The arm lifts it and feeds it straight into your
> FR-900.
>
> On the camera system specifically: yes, we can build it. That was the open
> question, and it's answered now — we worked out the real accuracy the
> camera and arm get together, and it comfortably beats what the sealer
> needs. Off-the-shelf parts, nothing exotic, no new supplier risk.
>
> Same Fairino arm family we've already talked about, one size up so it
> reaches both the tray and the sealer without anything else changing — same
> programming, same supplier. All in for this station — arm, camera,
> gripper — lands around €7k, inside budget.
>
> **Final bin.** Also settled as an idea: instead of carrying the bag to its
> box, we move the box to the bag. We've already reached out to two
> suppliers for a ready-made table that does this. One already replied —
> their table moves every box on it together, it can't move just one, so
> that one's out. The other is still pending. If neither works out on price
> or fit, we already have our own design ready as the backup, so this can't
> hold anything up either way.
>
> Nothing needed from you on any of this right now — just wanted you caught
> up on where it stands.

---

## Notes for us (not for him)

- Dropped the four sealer measurements (H, D, C, L) from this message —
  asked three times already, no point making it four. Still genuinely
  needed before the arm's final mounting is fixed; ask again separately,
  on its own, when the moment is right rather than folding it into a
  status update.
- Vision "yes" is the headline this time because Saad specifically flagged
  he wasn't updated on it — said plainly, up front, not buried in the
  sealing paragraph like the previous draft did.
- Same handoff rule as before: prose, no drawings, no dimensions. Full
  numbers (±2.65 mm accuracy chain, FR3→FR5 reach fix, pan singulation
  proof) live in the session scratchpad (`vision_budget.py`, `pan_sim.py`)
  and in [[cbdoo-final-bin-architecture]] / `docs/HANDOFF_2026-08-08_final_bin.md`,
  not in anything sent to Lukas.
