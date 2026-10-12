# Contract: the WooCommerce order note (`customer_note`)

For Michal (team sheet), Karol (CRM) and Saad (station). Agreed rule, in force from Setup 1 (October 2026).

## Why this exists

From 9 to 12 October two systems turned the same CRM line into a sticker: the station and the team's
sheet. One bag got two stickers, and the sheet's copy carried the order's gift name and batch
(458679: AMNESIA HAZE printed for QUEEN CALI HAZE; also 458741, 458736, 458779). Nobody owned the note,
and each side changed its part without telling the others.

## Who writes the note

| Writer | How | What |
|---|---|---|
| The customer | at checkout | free text. Nobody parses it. |
| Jay | the CRM's « Modifier » (crm-cbdoo) | appends CRM lines (grammar below). Since 27 Sep the CRM never edits the order's lines: the export's lines are what was PAID, the note says what to SEND. |
| The team | by hand in WooCommerce | gift lines `KDO1: 2g X;` |

## The CRM grammar (what the station reads)

One change per sentence, at the start of the note or after `.` `;` `!` `?` `|` or a new line:

| Line | Meaning |
|---|---|
| `Ajouter 4 g WHITE WIDOW V3` | one bag more. The grams are the line's TOTAL (since 7 Oct, crm-cbdoo e9377f1). |
| `Échantillon 2 g ZUSHI`, `Échange 4 g LIFTER USA` | a bag more, like Ajouter |
| `Retirer 20 g AMNESIA HAZE` | take out the bags that make 20 g (one bag of 20 g, else 2 x 10 g...) |
| `Retirer 2 × Grinder`, `Retirer BOX PARTAGE` | a product without weight (a box goes whole) |

- Jay's own comment follows the CRM's long dash (U+2014) or ` -- `, to the end of that line: never an order.
- Product names as the shop and the product base spell them. The brand may be written or not
  (`WeNeed | TARMAC`, `WENEED - TARMAC`, `TARMAC`). A `|` inside a name stays part of it unless a verb follows.
- Anything starting with `KDO` after the verb is the team's, not a CRM line.

## Who parses which lines

- **The station owns every CRM line** (label button `apply_sav`, the packing bench, Catherine's check).
  An added bag gets its sticker from the product base (batch, category, name). A note changed after
  the WooCommerce download is read on the shop at « Préparer » and goes into the paste. A note written
  after the labels shows on the bench as a red band (read again every 60 s), its sticker printed from the bench.
  The bench keeps the note of the first paste that listed the order (the labels were printed from it): a
  later paste made by hand, or a sheet version restored, with another note or none changes neither that
  note nor the bench's list. Only a paste carrying the shop's current note (what « Préparer » pastes)
  replaces it.
- **The team's sheet owns only `KDO1:` lines** (`Ajouter KDO1: 2g Lifter USA;`, `- KDO1: 2g Lifter USA;`).
  Its rows are spelt `2g X` in the KDO tab. The sheet's gift formulas must not make rows for CRM lines.
- **Never both.** Until the sheet is back to `KDO1:` only, the station drops a sheet row that copies a
  CRM line: spelt `X - N grammes` in the order's bin, X and N those of the line, either a KDO-tab row
  (`.nt`) or a 🎁 row that prints another product or is one gift bag more than the export's gift lines.
  A real tier gift of the same product stays (458552: gift SMALL BUD OG 30 g plus `Ajouter 30 g SMALL BUD OG`
  is two bags). Every drop is a warning on the « Étiquettes du jour » page and on that order's line in
  `journal.csv`, never a stop. A row whose printed name is not its own title never prints silently either.

## Changing anything

Any change to the CRM's note wording (Karol), the sheet's KDO or report formulas (Michal), or the
station's note parsing (Saad) is **announced first** in the shared group (Saad, Michal, Lukas, Karol):

1. what changes, with one example note, and the date and time it goes live;
2. the other two confirm their side still reads it (the station: `python -m pytest label_button -q`,
   tests in `label_button/test_button.py`; the CRM: its own composition checks);
3. live only after that, outside working hours. A station change ships in an announced evening Setup.

If a sticker names a product that is not in the order, the packer stops and asks: it is a contract break.
