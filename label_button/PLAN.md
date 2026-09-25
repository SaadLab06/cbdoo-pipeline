# Doypack label button: plan

PROCESS CBDOO section 8 with one click, after the team's usual WooCommerce export.
Agreed with Lukas on 2026-09-14. He confirmed this "version B" on 2026-09-15: the export
stays manual, the button automates the rest; once that runs well, the export gets
automated too (phase 9).

## How it works

1. The team exports from WooCommerce like today. That export ticks "État d'export",
   which the team uses to see what is already exported, so it stays.
2. Click. The button pastes that export into the Google Sheet tab
   "Commande du jour - export commande" and types the first bin in
   "Paramètre - 1er bac à définir", exactly what the team does by hand.
3. The sheet calculates like today (bins, batches, gifts). The button waits until the
   orders it gave a bin are the orders it pasted, and two reads in a row agree.
4. The button reads "Report - Liste etiquettes" and builds the team's own list: the report
   in the sheet's order, each gift note from "Report - Liste etiquettes - KDO notes commande"
   right before its product ("bin.nt"), then each box last: its own label and its bags from
   "ContenuBox - pour étiquettes" ("bin.CODE", box quantity). Then it checks.
5. It writes `EXPORT ETIQUETTE.xlsx`, tab `Feuil1`, like the team's file (row 1 ends with
   "Dernier emplacement utilisé :" and the last bin). Phase 1: printed with ZDesigner as
   today. Later: straight to the Zebra.

The sheet stays the brain: the button never recalculates a bin, a batch or a gift. A new
box, gift tier or formula in the sheet needs no change in the button.

## Safety rules built in

- **It only writes to a copy.** A sheet whose title does not start with "Copy of" or
  "Copie de" is refused, until Lukas and Michal give the button access to the real sheet
  and `"allow_live_sheet": true` is set in `config.json`.
- **One problem, nothing produced.** Missing bin, product, quantity, batch, category, name
  or weight; a box not in "ContenuBox"; a first bin that is not active; more orders than
  active bins from that bin; an order without a bin; a sheet that did not finish
  calculating. The message says what to fix; fix it in the sheet and click again.
- **Customer text stays text.** A cell starting with "=", "+" or "@" is pasted as text, so a
  note typed by a customer can never run as a formula in the team's sheet.
- **Only the real export is picked.** The newest .xlsx in Downloads with one tab and
  "Order Number" in A1; a downloaded copy of the whole sheet (many tabs) is skipped.
- **Test runs never print.** They only write the file into `label_button/out/`.
- The Google key, `config.json` and `out/` are gitignored.

## Phases

| # | What | Who | Status |
|---|---|---|---|
| 1 | Paste, wait, read, boxes, gifts, checks, order, EXPORT ÉTIQUETTE file; offline tests | Saad | built 2026-09-15 |
| 2 | Test A: offline replay of the downloaded sheet | Saad | passed 2026-09-15 |
| 3 | Test B: real run on a COPY of the sheet (setup below) | Saad | passed 2026-09-15 |
| 4 | Real EXPORT ÉTIQUETTE columns and the ZDesigner label file, then printing | Lukas sends, Saad builds | files in, layout built 2026-09-15; print test at the local next |
| 5 | Access to the real sheet for the button's Google address | Lukas / Michal | waiting |
| 6 | Trial week: team works by hand, button runs on the same export, files compared | Saad + team | after 4 and 5 |
| 7 | Packing station reads "DB - Order / emplacement" (order to bin) | Saad | later |
| 8 | Desktop icon on the production PC, remember printed orders | Saad | built 2026-09-25 in the station: "Étiquettes du jour" page (version A, spec `html/table-export-etiquettes-lumecav-v1.html`), live test on the copy passed |
| 9 | Automate the WooCommerce export too; it must still tick "État d'export" | Saad | when 6 runs well (Lukas, 2026-09-15) |

## Test today

Every command starts in the project folder (a new terminal opens in `C:\Windows\System32`):

```bat
cd /d E:\Saad\cbdoo-pipeline
```

### A. Offline, now (no Google, no printer)

```bat
python label_button\button.py --offline --first-bin A11
```

`--offline` with no path takes the newest copy of the sheet in Downloads by itself. That
file cannot recalculate outside Google, so this replays the result it had when it was
downloaded (2 orders, 6 labels). It proves everything after the paste. The tests:

```bat
python -m pytest label_button -q
```

### B. Real run on a copy of the sheet (nothing touches the real sheet)

**Why a second email.** Your Gmail can open the sheet, but the button is not you: it is a
separate program that will later run alone on the production PC. So it gets its own
Google identity, called a service account, with its own address. You share your copy with
that address, the same way you would share it with a colleague.

1. Go to console.cloud.google.com with your Gmail. Create a project (for example
   `cbdoo-label-button`). Menu > APIs & Services > Library > **Google Sheets API** > Enable.
2. Menu > APIs & Services > Credentials > Create credentials > **Service account**. Name it
   `label-button` > Done. Click it > **Keys** > Add key > Create new key > **JSON**. A .json
   file downloads.
3. Move that file to `E:\Saad\cbdoo-pipeline\label_button\private\service_account.json`
   (create the `private` folder).
4. Get the button's address:

   ```bat
   python label_button\button.py --who
   ```

   It prints something like `label-button@cbdoo-label-button.iam.gserviceaccount.com`.
5. Open the sheet > File > **Make a copy** into your own Drive. The original is not changed.
   In the copy: Share > paste that address > **Editor** > untick "Notify" > Share.
6. Copy `label_button\config.example.json` to `label_button\config.json` and replace the ID
   with your copy's ID: the long code in its address, between `/d/` and `/edit`.
7. Run. `--export` with no path uses the sheet copy in Downloads as the export (its first
   tab is a pasted export), so nothing is exported in WooCommerce: a real export there
   would tick "État d'export" on real orders.

   ```bat
   python label_button\button.py --export --first-bin A11
   ```

Then open your copy: the paste tab holds the export again, and `label_button\out\` holds the
file. It should list the same 6 labels as test A.

If Google refuses, the message says which address the copy must be shared with.

## Version A in the station (2026-09-25)

Lukas's spec `html/table-export-etiquettes-lumecav-v1.html`, phase B (columns 4 to 11), on the
station's "Étiquettes du jour" page (`software/web/etiquettes.html`, `software/cbdoo/api.py`):
the page shows the newest export in Downloads ("Dernier export trouvé : 25/09 09:12, 40
commandes") and the first bin, prefilled with the bin after the last one the button used; Entrée
runs it. The click drops orders already produced (`etiquettes_imprimees.json` next to the station's
database), pastes, waits, reads, checks, writes EXPORT ETIQUETTE.xlsx, and only then marks the
orders. A failed click marks nothing; a second click on the same export is refused.
Version A only runs on a copy, or on the real sheet once `"allow_live_sheet": true` is in its
config (needs Lukas's OK and the robot as Editor). Otherwise the page falls back to version B:
the team pastes by hand, the button only reads.
Live test on the copy, 2026-09-25: 34 orders pasted, sheet done in 14 s, blocked on the grinder;
without it 127 labels, bins A11 to B31, next proposal B32, second click refused.

## Open questions

- **EXPORT ÉTIQUETTE layout: settled 2026-09-15** from the team's own file (HANDOFF section 6).
  The ZDesigner label file is encrypted, so the button copies the Excel file instead: same
  name, tab and columns.
- **Box codes.** The team types uppercase codes after the bin (BSD, BWN); only those two are
  known. Other boxes get their initials until Lukas gives the list; `config.json`
  `box_suffixes` wins.
- **Grinder and accessories, and a gift product missing from the stock base** (COOKIE KUSH
  FROZEN 3 g on 2026-09-15): the button stops on them; the team's rule is still to ask.
- **"Technical - BACS OK" F10** compares active bins with F7, which is empty, so it always
  says OK. The button counts the bins itself instead.
