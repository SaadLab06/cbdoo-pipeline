"""Doypack label button: PROCESS CBDOO section 8, after the team's usual export.

The team keeps exporting from WooCommerce, because that export ticks "État d'export" and
the team reads that column. The button then does the copy-paste the team does by hand:
it pastes the export into the Google Sheet and sets the first bin, waits until the sheet
has calculated exactly as it does today, takes the label list back, adds the boxes and
the gift notes (step 4.b), checks everything and writes the EXPORT ÉTIQUETTE file.

The sheet stays the brain. Nothing here recalculates a bin, a batch or a gift, so when
the sheet changes (a new box, a new gift tier, a new formula) the button follows.

    python label_button/button.py --export "<export>.xlsx"
    python label_button/button.py --offline "<downloaded sheet>.xlsx" --first-bin A11

Setup and the test plan: label_button/PLAN.md.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import threading
import time
import unicodedata
from collections import Counter
from datetime import datetime
from pathlib import Path

# openpyxl is imported where a workbook is opened: the bench imports this module to read
# the sheet and never touches an .xlsx, and openpyxl costs ~0.7 s of the station's start-up.

HERE = Path(__file__).resolve().parent

# Some tab names are longer than Excel's 31 characters, so a downloaded copy shows them cut
# short. Tabs are matched exactly first, then by prefix.
# The live names (read 2026-09-15). The paste tab ends with " -": "Commande du jour - export
# commande" without it is a hidden QUERY tab ("Sheet74" in a download) and must never be cleared.
TABS = {
    "paste": "Commande du jour - export commande -",
    "first_bin": "Paramètre - 1er bac à définir",
    "active_bins": "Technical - liste des bacs",
    "report": "Report - Liste etiquettes",
    "kdo": "Report - Liste etiquettes - KDO notes commande",
    "boxes": "ContenuBox - pour étiquettes",
    "order_bins": "DB - Order / emplacement",
}
EXPORT_WIDTH = 44  # A:AR, the WooCommerce export the paste tab holds
LABEL_WIDTH = 10   # A:J of "Report - Liste etiquettes"
HEADER_WIDTH = 13  # A1:M1: the team's file keeps L1:M1, "Dernier emplacement utilisé :" and the last bin
MISSING = {"", "#N/A", "#REF!", "#VALUE!", "#ERROR!", "#NAME?", "#DIV/0!"}
# What a label must carry; when the sheet leaves one empty the operator types it on the page
# instead of the whole export stopping (Saad, 2026-10-06: one product missing from the base
# blocked every order). Never typed: the bin (the bench finds an order by the sheet's bin, a typed
# one sends the bags to a bin it does not know) and the quantity (the bench counts the sheet's: a
# missing one is 1 bag on both sides). "Produit report" is not printed.
A_TAPER = [(3, "batch"), (4, "catégorie"), (7, "nom produit"), (8, "poids")]
A_TAPER_BOX = [(7, "nom produit")]  # a box's own label has no batch
# The category is picked as the sheet's type and stored as the pair the real rows carry, so it
# prints in Lukas's words (type_label) and sorts with its family (_category). Other words print as typed.
CATEGORIES = {"RESINE": ("Résine", "CBD"), "FLEUR CBD": ("Fleur", "CBD"),
              "HYDROPONIQUE": ("Fleur", "CBD hydro"), "AAAA+": ("AAAA+", "CBD"),
              "SMALL BUD": ("Fleur", "CBD Small")}
LONGUEUR = {"batch": 6, "catégorie": 20, "nom produit": 40, "poids": 5}   # what fits its box on the label
# Codes typed after the bin in the team's EXPORT ÉTIQUETTE of 2026-09-14 (C26.BSD). Other boxes get
# their initials until Lukas gives the list; config.json "box_suffixes" wins over both.
BOX_CODES = {"BOX SMALL BUD DÉCOUVERTE": "BSD", "BOX WENEED 5g": "BWN", "BOX WENEED 20g": "BWN"}
# The team's own file name and tab (2026-09-14): what their ZDesigner label prints from.
LABEL_FILE, LABEL_TAB = "EXPORT ETIQUETTE.xlsx", "Feuil1"
GIFT = "🎁"
# An option given without a path: the file is found in Downloads. A sentinel object, not a
# string: argparse runs a string const through type=Path, and "auto" became a file name.
AUTO = object()
# (tab, cells) the result is read from. The KDO tab's QUERY starts at A6.
RESULT_RANGES = [("report", "A1:M"),("kdo", "A6:I"), ("boxes", "A1:I"), ("order_bins", "A2:B")]


class LabelError(Exception):
    """A reason to stop before anything is produced, worded for the operator."""


class SansInternet(Exception):
    """Google cannot be reached: no Wi-Fi, the Livebox down, no DNS (2026-10-12, 07:41 to 09:31, every
    click a bare « 500 »). NOT a LabelError on purpose: apply_sav and read_listing carry on past a
    LabelError, so a short blip would silently drop Jay's bags from the bench or the box catalogue
    from the planning. Each caller says it instead, and the next read heals. `titre` is what the
    page puts on top."""
    titre = "Le PC n'a pas internet"


class GoogleNeRepondPas(SansInternet):
    """Google itself answered 429 (too many reads) or 5xx (its own outage): the same « try again in a
    moment », but never « check the Wi-Fi »."""
    titre = "Google ne répond pas"


class BoxTitle(list):
    """A box's own label (C26.BSD, the box's name): asked without batch, it has none. A bag of
    the box with its batch missing must still be asked, so no "no batch = title" guess.
    .titre is the box's catalogue title (ContenuBox column A)."""
    titre = ""


def cell_text(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d %H:%M:%S")
    return str(v).strip()


def pad(row, width: int) -> list:
    row = list(row)[:width]
    return row + [""] * (width - len(row))


def norm(s) -> str:
    """Compare names the way a person reads them: no accents, no case, single spaces."""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", s).strip().upper()


def xlsx_name(name: str) -> str:
    """The name a tab gets in a downloaded .xlsx: Excel drops / \\ ? * [ ] : and cuts at 31."""
    return re.sub(r"[/\\?*\[\]:]", "", name)[:31]


def resolve_tab(titles: list[str], name: str) -> str:
    """Exact names only: a prefix match once picked the QUERY tab as the paste tab. A downloaded
    copy's cut name is accepted too, for the offline replay."""
    for candidate in (name, xlsx_name(name)):
        if candidate in titles:
            return candidate
    raise LabelError(f"onglet « {name} » introuvable dans la feuille : a-t-il été renommé ?")


# --------------------------------------------------------------------------------------
# The export
# --------------------------------------------------------------------------------------

def _first_cell(ws):
    return next(ws.iter_rows(min_row=1, max_row=1, max_col=1, values_only=True), (None,))[0]


def find_export(folder: Path) -> Path:
    """Newest WooCommerce export in the folder: an .xlsx with one tab and "Order Number" in
    A1. A downloaded copy of the whole sheet also starts with "Order Number", but it has many
    tabs, so it is never picked by accident."""
    for path, wb in _newest_workbooks(folder):
        if len(wb.worksheets) == 1 and _first_cell(wb.worksheets[0]) == "Order Number":
            return path
    raise LabelError(f"aucun export WooCommerce (.xlsx avec « Order Number » en A1) dans {folder}.")


def find_sheet_copy(folder: Path) -> Path:
    """Newest copy of the whole sheet downloaded as .xlsx, for tests: it has the paste tab and
    the report tab. Nothing to type, and no emoji file name to paste into a terminal."""
    for path, wb in _newest_workbooks(folder):
        names = wb.sheetnames
        if xlsx_name(TABS["report"]) in names and xlsx_name(TABS["paste"]) in names:
            return path
    raise LabelError(f"aucune copie téléchargée de la feuille (.xlsx avec l'onglet "
                     f"« {TABS['report']} ») dans {folder}.")


def _newest_workbooks(folder: Path):
    """(path, workbook) for every readable .xlsx in the folder, newest first."""
    files = sorted((p for p in folder.glob("*.xlsx") if not p.name.startswith("~$")),
                   key=lambda p: p.stat().st_mtime, reverse=True)
    from openpyxl import load_workbook

    for path in files:
        try:
            wb = load_workbook(path, read_only=True)
        except Exception:  # noqa: BLE001  a locked or broken file is simply skipped
            continue
        try:
            yield path, wb
        finally:
            wb.close()


def _export_value(v):
    """What a paste gives the sheet: numbers stay numbers, dates become readable text."""
    if v is None:
        return ""
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(v, float) and v.is_integer():
        return int(v)
    if isinstance(v, str) and (v.startswith(("=", "+", "@"))
                               or v.startswith("-") and not re.fullmatch(r"-[\d\s.,]*", v)):
        # the sheet would read these as formulas (a phone "+32..." becomes "=+32...", a note
        # "- KDO1: 2g ..." becomes #ERROR! and its gift is lost): text a customer typed must never
        # run as a formula in the team's sheet. A negative number stays a number.
        return "'" + v
    return v if isinstance(v, (int, float, str)) else str(v)


def read_export(path: Path) -> list[list]:
    """The export as the team pastes it: header row included, the 44 export columns. The
    first tab whose A1 is "Order Number" is used, so a downloaded sheet works too."""
    from openpyxl import load_workbook

    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        ws = next((w for w in wb.worksheets if _first_cell(w) == "Order Number"), None)
        if ws is None:
            raise LabelError(f"{path.name} n'est pas un export WooCommerce (pas de « Order Number » en A1).")
        rows = [pad([_export_value(v) for v in row], EXPORT_WIDTH)
                for row in ws.iter_rows(values_only=True)]
    finally:
        wb.close()
    rows = [r for r in rows if any(v != "" for v in r)]
    if len(rows) < 2:
        raise LabelError(f"{path.name} ne contient aucune commande.")
    return rows


def orders_in(export_rows) -> set[str]:
    return {cell_text(r[0]) for r in export_rows[1:] if cell_text(r[0])}


# --------------------------------------------------------------------------------------
# The sheet: the real one through Google, or a downloaded copy for offline tests
# --------------------------------------------------------------------------------------

def a1(tab: str, cells: str) -> str:
    return "'" + tab.replace("'", "''") + "'!" + cells


def robot_email(credentials: Path) -> str:
    """The button's own Google address (a service account), read from its key file. The button
    is not a person: it runs alone on the production PC, so the sheet is shared with this
    address, not with anyone's Gmail."""
    if not credentials.exists():
        raise LabelError(f"clé Google introuvable : {credentials} (voir PLAN.md, test B).")
    return json.loads(credentials.read_text(encoding="utf-8"))["client_email"]


REESSAYER = ("Rien n'est perdu : ne redémarrez pas le poste et ne collez rien à la main. {quand}, cliquez sur "
             "« Chercher l'export à nouveau » (ou recliquez sur le même bouton).")


def _illisible() -> GoogleNeRepondPas:
    """A cut answer, a broken status line, a 200 that is no Sheets answer (a proxy's page): Google's side
    or the line's, never the operator's. The same « try again » as a 5xx, never a bare 500."""
    return GoogleNeRepondPas("Google a envoyé une réponse coupée ou illisible. "
                             + REESSAYER.format(quand="Dans quelques minutes"))


def _dans_la_chaine(err, types) -> bool:
    """err, or what it was raised from, is one of `types`: google.auth wraps httplib2's errors."""
    vus = set()
    while err is not None and id(err) not in vus:
        if isinstance(err, types):
            return True
        vus.add(id(err))
        err = err.__cause__ or err.__context__
    return False


def google_call(request, email: str):
    """Send one Sheets API request, and turn "no access" into what to do about it, "no network" into
    SansInternet, and a slow, cut or unreadable answer into GoogleNeRepondPas: never a bare 500."""
    import http.client

    import httplib2
    from google.auth.exceptions import RefreshError, TransportError
    from googleapiclient.errors import HttpError

    try:
        with _sheets_lock:   # the one client is shared by every thread: one request at a time
            res = request.execute()
    except RefreshError as err:
        # Google refuses the key itself: a PC clock a few minutes off (met 2026-09-15, 12 min
        # fast) or a key deleted in Google Cloud
        raise LabelError(
            "Google refuse la clé du bouton. Le plus souvent l'horloge du PC n'est pas à l'heure : "
            "Paramètres Windows > Heure et langue > Date et heure > « Définir l'heure "
            "automatiquement » > Synchroniser maintenant, puis relancer. Sinon la clé a été "
            f"supprimée dans Google Cloud : en créer une nouvelle. ({err.args[0]})") from err
    except HttpError as err:
        if err.resp.status in (403, 404):
            raise LabelError(
                f"Google refuse l'accès ({err.resp.status}). Vérifiez : la copie est partagée avec "
                f"{email} en Éditeur, l'ID dans config.json est celui de la copie, et « Google "
                "Sheets API » est activée dans le projet Google Cloud.") from err
        if err.resp.status in (408, 429) or err.resp.status >= 500:
            raise GoogleNeRepondPas(f"Google ne répond pas pour le moment (erreur {err.resp.status}). "
                                    + REESSAYER.format(quand="Dans quelques minutes")) from err
        # 400, 401, 409...: Google read the request and refused it. Said with its reason, never a bare 500
        raise LabelError(f"Google a refusé la demande du poste (erreur {err.resp.status} : {err.reason}). Rien "
                         "n'est produit : recliquez ; si le même message revient, vérifiez que les onglets de la "
                         "feuille n'ont pas été renommés et que la clé du bouton est toujours valable.") from err
    except (http.client.HTTPException, ValueError) as err:
        # IncompleteRead (an answer cut short), BadStatusLine, a body that is no JSON
        raise _illisible() from err
    except (TransportError, httplib2.HttpLib2Error, OSError) as err:
        if _dans_la_chaine(err, http.client.HTTPException):   # google.auth's token answer cut short
            raise _illisible() from err
        if _dans_la_chaine(err, TimeoutError):
            # Google's name was found (no DNS error) but its answer did not come in time: Google slow, or
            # the line, rarely the Wi-Fi itself; never « pas d'internet » for it, the team restarted the box
            raise GoogleNeRepondPas("Google met trop de temps à répondre. Si google.fr ne s'ouvre pas non plus sur "
                                    "ce PC, vérifiez son Wi-Fi ou la Livebox. "
                                    + REESSAYER.format(quand="Dans quelques minutes")) from err
        # the 2026-10-12 chain: socket.gaierror, then httplib2's ServerNotFoundError, then google.auth's
        # TransportError while fetching the token; a refused or unreachable connection is an OSError too
        raise SansInternet("Le PC n'arrive pas à joindre Google : vérifiez son Wi-Fi ou la Livebox (google.fr "
                           "doit s'ouvrir sur ce PC). "
                           + REESSAYER.format(quand="Quand internet revient")) from err
    if not isinstance(res, dict):   # a 200 that is no JSON (a proxy's page): googleapiclient hands its text back
        raise _illisible()
    return res


# One Sheets client for the whole process, and one Sheets request at a time. build() leaves about
# 25 MB of garbage the frozen station never collects, and it ran on every sheet read (the bench
# re-reads every 30 s, the étiquettes page on each visit): 72 reads took the server to 1.9 GB,
# the 2 GB seen on 2026-10-04. Per-thread clients are not enough: uvicorn's worker threads stop
# after 10 s idle, so most page calls land on a new thread. httplib2 is not thread-safe: the lock
# serialises execute(), a few calls a minute.
_sheets: dict = {}
_sheets_lock = threading.RLock()


def sheets_api(credentials: Path):
    """The Sheets client for this key, built once and reused. A new key file (another mtime)
    builds a new one."""
    cle = (str(credentials), credentials.stat().st_mtime)
    with _sheets_lock:
        api = _sheets.get(cle)
        if api is None:
            from google.oauth2 import service_account
            from googleapiclient.discovery import build

            creds = service_account.Credentials.from_service_account_file(
                str(credentials), scopes=["https://www.googleapis.com/auth/spreadsheets"])
            api = build("sheets", "v4", credentials=creds, cache_discovery=False).spreadsheets()
            _sheets.clear()
            _sheets[cle] = api
        return api


class GoogleSheet:
    """The Google Sheet through the Sheets API, signed in as the button's service account."""

    writable = True

    def __init__(self, spreadsheet_id: str, credentials: Path):
        self.email = robot_email(credentials)
        self.api = sheets_api(credentials)   # the tab titles below are still read every time
        self.id = spreadsheet_id
        meta = self._run(self.api.get(spreadsheetId=spreadsheet_id,
                                      fields="properties.title,sheets.properties.title"))
        try:
            self.title = meta["properties"]["title"]
            self.titles = [s["properties"]["title"] for s in meta["sheets"]]
        except (KeyError, TypeError) as err:   # a JSON that is no sheet: never a bare 500
            raise _illisible() from err

    def _run(self, request):
        return google_call(request, self.email)

    def get_many(self, ranges):
        # one request for all ranges: the wait loop reads every few seconds and the API
        # allows 60 reads a minute
        res = self._run(self.api.values().batchGet(
            spreadsheetId=self.id, ranges=[a1(t, c) for t, c in ranges],
            valueRenderOption="FORMATTED_VALUE"))
        try:   # one range each, as asked: an answer without them is never read as empty tabs
            vrs = res["valueRanges"]
            if len(vrs) != len(ranges):
                raise ValueError(f"{len(vrs)} plages pour {len(ranges)}")
            return [[[cell_text(v) for v in row] for row in vr.get("values", [])] for vr in vrs]
        except (KeyError, TypeError, AttributeError, ValueError) as err:
            raise _illisible() from err

    def get(self, tab, cells):
        return self.get_many([(tab, cells)])[0]

    def clear(self, tab, cells):
        self._run(self.api.values().clear(spreadsheetId=self.id, range=a1(tab, cells), body={}))

    def write_many(self, writes):
        # one request = one recalculation: nobody reading the sheet sees half of it
        self._run(self.api.values().batchUpdate(spreadsheetId=self.id, body={
            "valueInputOption": "USER_ENTERED",
            "data": [{"range": a1(t, c), "values": rows} for t, c, rows in writes]}))

    def write(self, tab, cells, rows):
        # USER_ENTERED reads the values the way a paste does: numbers, dates, text
        self._run(self.api.values().update(spreadsheetId=self.id, range=a1(tab, cells),
                                           valueInputOption="USER_ENTERED", body={"values": rows}))


def _trim(rows):
    """Like the Sheets API: no trailing empty cells, no trailing empty rows."""
    out = []
    for row in rows:
        while row and row[-1] == "":
            row = row[:-1]
        out.append(row)
    while out and not out[-1]:
        out.pop()
    return out


class XlsxSheet:
    """A copy of the sheet downloaded as .xlsx, read only.

    Google formulas do not recalculate outside Google, so this replays the result the sheet
    had when it was downloaded: enough to test everything that happens after the paste."""

    writable = False

    def __init__(self, path: Path):
        from openpyxl import load_workbook

        self.wb = load_workbook(path, data_only=True)
        self.title = path.stem
        self.titles = self.wb.sheetnames

    def get_many(self, ranges):
        return [self.get(t, c) for t, c in ranges]

    def get(self, tab, cells):
        from openpyxl.utils import column_index_from_string

        m = re.fullmatch(r"([A-Z]+)(\d*)(?::([A-Z]+)(\d*))?", cells)
        if not m:
            raise ValueError(f"range not understood: {cells}")
        c1, r1, c2, r2 = m.groups()
        ws = self.wb[tab]
        min_col = column_index_from_string(c1)
        max_col = column_index_from_string(c2) if c2 else min_col
        min_row = int(r1) if r1 else 1
        max_row = int(r2) if r2 else (min_row if r1 and not c2 else ws.max_row)
        rows = [[cell_text(v) for v in row] for row in ws.iter_rows(
            min_row=min_row, max_row=max_row, min_col=min_col, max_col=max_col, values_only=True)]
        return _trim(rows)


def read_results(sheet, tabs) -> dict:
    values = sheet.get_many([(tabs[k], cells) for k, cells in RESULT_RANGES])
    return dict(zip((k for k, _ in RESULT_RANGES), values))


STABLE_SANS_BAC = 7   # equal reads in a row after the first (~30 s at 4 s) before an unbinned order is believed


def wait_for_sheet(sheet, tabs, orders, first_bin, timeout=120.0, pause=4.0,
                   sleep=time.sleep, now=time.monotonic) -> dict:
    """Read until the sheet has taken the pasted export into account and stopped moving.

    Taken into account: every order it gave a bin is one of the orders pasted (yesterday's
    orders are gone), and the first order has the first bin typed (the same export clicked
    again with another first bin shows the same orders with the old bins until the sheet
    recalculates). Stopped moving: two reads in a row give the same result; while a pasted
    order still has no bin, the sheet may still be binning, so the result must hold
    STABLE_SANS_BAC reads (~30 s) first. An order still unbinned then is a warning (run()),
    no longer a stop (2026-10-06), so a read taken too early must not get that far."""
    deadline, last, same = now() + timeout, None, 0
    while True:
        snap = read_results(sheet, tabs)
        binned = {r[0] for r in snap["order_bins"] if r and r[0]}
        bins = {r[1].replace(GIFT, "") for r in snap["order_bins"] if len(r) > 1}
        fresh = bool(binned) and binned <= orders and first_bin in bins
        same = same + 1 if fresh and snap == last else 0
        if same >= (1 if binned >= orders else STABLE_SANS_BAC):
            return snap
        if now() >= deadline:
            if same:   # stable at last, an order the sheet will not bin: run() names it
                return snap
            raise LabelError(f"la feuille n'a pas fini de calculer après {int(timeout)} s. "
                             "Rien n'est produit : relancez le bouton.")
        last = snap if fresh else None
        sleep(pause)


# --------------------------------------------------------------------------------------
# Steps 4, 4.b and the final check
# --------------------------------------------------------------------------------------

def parse_boxes(rows) -> dict:
    """"ContenuBox - pour étiquettes", the catalogue of every box: a title row (the box name in
    A, the box's own label in B..I), one row per bag in B..I, then a blank row. A report line
    names a box as in A ("BOX WENEED 5G") or as in B ("BOX DECOUVERTE WENEED 20G"); B only when
    no other box shares it ("BOX SIGNATURE" is the 5, 10 and 20 g)."""
    found, current = [], None
    for row in rows[1:]:
        row = pad(row, 9)
        if row[0]:
            current = {"title": row[0], "row": row, "bags": [], "pos": len(found)}
            found.append(current)
        elif row[1] and current is not None:
            current["bags"].append(row)
        else:
            current = None
    boxes = {}
    for box in found:
        boxes.setdefault(norm(box["title"]), box)
    b_names = [norm(box["row"][1]) for box in found]
    for box, name in zip(found, b_names):
        if name.startswith(("BOX ", "PACK ")) and b_names.count(name) == 1:
            boxes.setdefault(name, box)
    return boxes


def box_suffix(title: str, overrides: dict | None = None) -> str:
    """The code after the bin on a box's labels (C26.BSD): config.json first, then the codes the
    team uses, else the box's initials (BOX PARTAGE = BP)."""
    for codes in (overrides or {}, BOX_CODES):
        wanted = {norm(k): v for k, v in codes.items()}
        if norm(title) in wanted:
            return wanted[norm(title)]
    words = norm(re.split(r"\s+-\s+|\(", title)[0]).split()
    return "".join(w[0] for w in words if w[0].isalpha())


def _batch_key(batch: str):
    if re.fullmatch(r"\d+([.,]\d+)?", batch):
        return (0, float(batch.replace(",", ".")))
    return (1, batch)


UNPLACED = 5   # a category Lukas did not place: after all the others


def _category(row) -> tuple:
    """Lukas, 2026-09-30 ("Export 2"): Résines, then fleur CBD, then Hydro, then AAAA+ ("aaaa+
    go after hydro"), then Small bud. Categories he did not place (TRIM, CBN-CBD, CBG...)
    follow, one block each."""
    type1, type2 = norm(row[4]), norm(row[6])
    if type1.startswith("RESINE"):
        return (0, "")
    if "AAAA" in type1 or "AAAA" in type2:
        return (3, "")
    if type1.startswith("FLEUR"):
        if "HYDRO" in type2:
            return (2, "")
        if "SMALL" in type2:
            return (4, "")
        # Lukas, 2026-10-06: "Both Snow White must be with cbd flowers product (and not small
        # buds)": SNOW WHITE CBN is "Fleur | CBN-CBD". TRIM keeps its own block after (30/09).
        if type2 == "CBD" or "CBN" in type2:
            return (1, "")
    return (UNPLACED, f"{type1}|{type2}")


def type_label(type1, type2) -> str:
    """The doypack label's middle line, from the two "Catégorie de produit" columns (Lukas,
    2026-09-30): "AAAA+" without "CBD", "Hydroponique" for hydro, plain "CBD" for fleur, résine
    and small bud. What he did not list prints the sub-type as ZDesigner did ("TRIM", "CBN-CBD",
    "CBG"); none, nothing (never "Fleur": a gift row often has no sub-type)."""
    t1, t2 = norm(type1), norm(type2)
    if "AAAA" in t1 or "AAAA" in t2:   # a WeNeed box's bags carry it in type 2
        return "AAAA+"
    if "HYDRO" in t2:
        return "Hydroponique"
    if "SMALL" in t2:
        return "CBD"
    t2 = cell_text(type2).strip()
    return "" if t2 in MISSING else t2


def _grams(weight) -> float:
    try:
        return float(str(weight).replace(",", "."))
    except ValueError:
        return float("inf")


def _sort_bags(labels: list) -> None:
    """Category, then BATCH from the lowest, then variety, then grammage. Category so LUMECAV sees
    at once which labels to set up (Lukas: "Hash 1 : 1g x4, Hash 2 : 10g x2, Fleur CBD 1 : 1g x1,
    4g x10"); batch because the strains are shelved by batch number, lowest to highest, so the
    labels come out in the order the bags are picked (Lukas, 2026-10-05). A gift bag's row often
    has no type 2: it takes the category of the same product in the order."""
    known = {norm(r[7]): _category(r) for r in labels if _category(r)[0] < UNPLACED}

    def key(row):
        cat = _category(row)
        if cat[0] == UNPLACED:
            cat = known.get(norm(row[7]), cat)
        return (*cat, _batch_key(cell_text(row[3])), norm(row[7]), _grams(row[8]))

    labels.sort(key=key)


GRAMMAGE = re.compile(r"\d+(?:[.,]\d+)?\s*(?:g\b|gramme)", re.I)
def accessoire(row) -> bool:
    """A product without weight: a grinder, rolling papers (B14, 2026-10-05, they blocked the whole
    export). Saad: products without weight get no bag label. So: no batch, no category, no weight
    in the stock base and no grammage in its name. Not a doypack: no label, a warning, and it stays
    on the bench's list (commandes_de_la_feuille) so it still goes in the parcel. A CBD product
    missing from the base keeps "- 10 grammes" in its name and still stops the print; an unknown
    "BOX ..."/"PACK ..." is stopped before (build_labels)."""
    row = pad(row, LABEL_WIDTH)
    if _boite(row):   # a box's own label has no batch nor category by design: never an accessory
        return False
    nom = f"{cell_text(row[1])} {cell_text(row[7])}"
    return (bool(cell_text(row[0])) and all(cell_text(row[i]) in MISSING for i in (3, 4, 8))
            and not GRAMMAGE.search(nom))


def _nom(lab) -> str:
    """How the operator knows a label, and the key a typed answer applies to: a box by its unique
    catalogue title (column B is shared by the 5, 10 and 20 g BOX SIGNATURE), else "Produit
    report", else the name, else what is left of it (two unknown bags of a bin never share one)."""
    if isinstance(lab, BoxTitle):
        return lab.titre
    connu = next((cell_text(lab[i]) for i in (1, 7) if cell_text(lab[i]) not in MISSING), "")
    return connu or ", ".join([f"produit inconnu, bac {cell_text(lab[0])}"] + [
        f"{nom} {cell_text(lab[i])}" for i, nom in ((3, "batch"), (8, "poids")) if cell_text(lab[i]) not in MISSING])


def _bac(lab) -> str:
    """The order's bin of a label: "B25🎁", "C26.BSD" and "A14.nt" are B25, C26 and A14."""
    return cell_text(lab[0]).replace(GIFT, "").strip().partition(".")[0]


def _boite(lab) -> bool:
    """A box's row ("C26.BSD"): they come last, after the bags and the gift bags (".nt"). A renvoi's
    bag (".rv", cbdoo/renvois.py) is no box either."""
    return cell_text(lab[0]).replace(GIFT, "").strip().partition(".")[2] not in ("", "nt", "rv")


def _box_inconnue(lab) -> bool:
    """A "BOX ..."/"PACK ..." line the catalogue could not open: still a bin code without ".CODE"."""
    return not _boite(lab) and norm(cell_text(lab[1])).startswith(("BOX ", "PACK "))


# How "Produit report" names a bag: the report's "WHITE WIDOW - 10 grammes" (a variable gift's
# "SMALL BUD OG - 30 grammes grammes" too), a box bag's "4 grammes de WENEED - TOAD VENOM", a gift
# note's "2g BIG BUDDHA CHEESE"
TITRE_REPORT = re.compile(r"(.+?)\s+-\s+(\d+(?:[.,]\d+)?)(?:\s*(?:grammes?|g)\b)+", re.I)
TITRE_SACHET = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:grammes?|g)\b\s*(?:de\s+)?(.+)", re.I)


def _titre(produit) -> tuple:
    """(name, grams, spelt the report's way) read off "Produit report"; ("", "", False) when it
    names no bag (a box, a grinder): nothing is guessed from it."""
    produit = cell_text(produit)
    m = TITRE_REPORT.fullmatch(produit)
    if m:
        return m[1].strip(), m[2], True
    m = TITRE_SACHET.fullmatch(produit)
    return (m[2].strip(), m[1], False) if m else ("", "", False)


def _propose(lab, champ) -> str:
    """What the label already says for a missing field: the name and the grams of "Produit
    report" ("WHITE WIDOW - 10 grammes"), the middle line a sub-type alone still prints."""
    if champ == "catégorie":   # a sub-type alone ("CBD hydro") already says the family
        t = type_label(lab[4], lab[6])
        return t if norm(t) in CATEGORIES else ""
    # anything _titre cannot read proposes nothing rather than a wrong name
    nom, g, _ = _titre(lab[1])
    return {"nom produit": nom, "poids": g}.get(champ, "")


def completer(labels, valeurs=None) -> tuple[list, list]:
    """The fields the sheet left empty, typed on the page instead of stopping the whole export
    (Saad, 2026-10-06). `valeurs` = {product: {field: value}}: one value for every label of that
    product (norm of _nom). A field sent back empty was seen and left blank on purpose: it prints
    blank, never "#N/A". Fills `labels` in place; returns (what is still to ask, one dict per
    product, and one line per product completed, to say and to keep in the journal)."""
    # one line, trimmed, no longer than its box on the label: a pasted newline would vanish off the label
    tapes = {norm(k): {c: " ".join(cell_text(v).split())[:LONGUEUR.get(c, 40)] for c, v in (d or {}).items()}
             for k, d in (valeurs or {}).items()}
    demandes, dits = {}, {}
    for lab in labels:
        cle = norm(_nom(lab))
        tape = tapes.get(cle, {})
        for i, champ in (A_TAPER_BOX if isinstance(lab, BoxTitle) else A_TAPER):
            if cell_text(lab[i]) not in MISSING:
                continue
            if champ not in tape:
                d = demandes.setdefault(cle, {"cle": cle, "produit": _nom(lab), "bacs": [],
                                              "champs": [], "proposes": {}})
                if _bac(lab) not in d["bacs"]:
                    d["bacs"].append(_bac(lab))
                if champ not in d["champs"]:
                    d["champs"].append(champ)
                    d["proposes"][champ] = _propose(lab, champ)
                continue
            lab[i] = tape[champ]
            if i == 4 and tape[champ]:   # the middle line prints from both category columns (type_label)
                lab[4], lab[6] = CATEGORIES.get(norm(tape[champ]), (tape[champ], tape[champ]))
            dits.setdefault(cle, (_nom(lab), {}))[1][champ] = tape[champ]
    if dits:   # a typed category or batch moves the bag in Lukas's order
        _sort_bags(labels)
    for d in demandes.values():
        d["champs"].sort(key=[c for _, c in A_TAPER].index)
    dits = [f"« {nom} » complété ici, pas dans la feuille : "
            + ", ".join(f"{c} « {v} »" if v else f"{c} laissé vide" for c, v in champs.items()) + "."
            for nom, champs in dits.values()]
    return sorted(demandes.values(), key=lambda d: d["produit"]), dits


def build_labels(report, kdo, boxes, box_suffixes=None):
    """The list the team builds by hand in EXPORT ÉTIQUETTE, as read off their file of
    2026-09-14: every bag of the report plus the gift bags (".nt" after the bin), sorted
    category, variety, grammage (Lukas 2026-09-30, _sort_bags); then every box at the end, its
    own label then its bags, "bin.CODE", in ContenuBox order.

    Returns (header, labels, warnings). Nothing here stops the print any more (2026-10-06): a
    box the catalogue does not know is said and left to the hands, a missing field is asked
    afterwards (completer)."""
    header = pad(report[0], HEADER_WIDTH) if report else [""] * HEADER_WIDTH
    labels, blocks, warnings = [], [], []
    groupes, inconnues = {}, {}   # (bin, box) -> the report rows naming that box in that bin

    def nombre(rows, part=None) -> int:
        """How many boxes rows stand for. The report gives one row per box, its quantity in C (the
        team's 14/09 file), or one row per doypack inside it (2026-10-06): the most of any one name,
        over its share of the box (`part`: how many times the catalogue lists it). A quantity the
        sheet left empty counts 1; a refund's 0 stays 0, so run() drops the box like any bag."""
        par_nom = Counter()
        for r in rows:
            par_nom[product_key(r[7])] += 1 if cell_text(r[2]) in MISSING else _qty(r[2])
        return max(-(-q // (part or {}).get(k, 1)) for k, q in par_nom.items())

    def ouvrir(box, row, n):
        if not box["bags"]:
            warnings.append(f"{row[0]} « {row[1]} » : la box n'a aucun contenu dans « ContenuBox » : "
                            "seule l'étiquette de la box sort, ses sachets sont à faire à la main.")
        code = f"{row[0].replace(GIFT, '')}.{box_suffix(box['title'], box_suffixes)}"
        rows = [[code, r[1], row[2], r[3], r[4], "", r[5], r[6], r[7], ""] for r in [box["row"]] + box["bags"]]
        titre = BoxTitle(rows[0])
        titre.titre = box["title"]
        blocks.append((box["pos"], n, [titre] + rows[1:]))

    for n, row in enumerate(report[1:]):
        row = pad(row, LABEL_WIDTH)
        if not row[0]:
            continue  # the "sum" line under the header: the row the document deletes
        box = boxes.get(norm(row[1]))
        if box is not None:
            groupes.setdefault((row[0].replace(GIFT, ""), box["pos"]), (n, box, []))[2].append(row)
        elif _box_inconnue(row):
            inconnues.setdefault((row[0].replace(GIFT, ""), norm(row[1])), []).append(row)
        else:
            labels.append(row)
    # The report now opens a box itself: one row per doypack, the box's name in B, the bag's batch
    # and name after (A35, 2026-10-06). Opened again per row, one box printed 5 times its 6 labels
    # and the bench counted 5 boxes. So a box is opened ONCE per bin, from the catalogue. A row with
    # a batch or a catalogue bag's name is such a doypack row; one with neither (a doypack missing
    # from the product base) never opens it again, it is said.
    for (bac, _), (n, box, rows) in groupes.items():
        part = Counter(product_key(b[6]) for b in box["bags"])
        sachets = [r for r in rows if cell_text(r[3]) not in MISSING or product_key(r[7]) in part]
        if sachets and len(sachets) < len(rows):
            warnings.append(f"{bac} « {rows[0][1]} » : une ligne de la box ne correspond à aucun sachet de "
                            "« ContenuBox » : vérifiez cette box.")
        r0 = (sachets or rows)[0]
        ouvrir(box, r0[:2] + [str(nombre(sachets, part) if sachets else nombre(rows))] + r0[3:], n)
    # a box the catalogue does not know: said once, and ONE line for the bench's list and
    # Catherine's check (run() prints nothing for it), however many rows the report gave it
    for rows in inconnues.values():
        warnings.append(f"{rows[0][0]} « {rows[0][1]} » : box absente de « ContenuBox », pas "
                        "d'étiquettes pour elle : à faire à la main.")
        une = pad([rows[0][0], rows[0][1], str(nombre(rows))], LABEL_WIDTH)
        une[7] = rows[0][1]
        labels.append(une)
    # the report may list a gift note itself (05/10: "B26🎁 10g California Dream" in both tabs, two
    # labels for one bag). Only the very same row is one bag: the KDO spelling ("10g X") is never
    # how a bought bag is written ("X - 10 grammes"), so a bought bag and a gift both stay.
    deja = Counter()
    for r in labels:
        deja[(_bac(r), norm(r[1]), cell_text(r[8]))] += max(1, _qty(r[2]))
    for row in kdo:
        row = pad(row, LABEL_WIDTH)
        if not row[1] and row[0] in MISSING:
            continue  # "#N/A" alone: no gift note in these orders
        if deja[(_bac(row), norm(row[1]), cell_text(row[8]))] > 0:
            deja[(_bac(row), norm(row[1]), cell_text(row[8]))] -= 1
            continue
        if row[0] not in MISSING:
            row[0] = f"{row[0].replace(GIFT, '')}.nt"
        if _box_inconnue(row):   # a box given as a gift is never opened: said, done by hand
            warnings.append(f"{row[0]} « {row[1]} » : box en cadeau, pas d'étiquettes pour elle : à faire à la main.")
        labels.append(row)
    _sort_bags(labels)
    for _, _, rows in sorted(blocks, key=lambda b: b[:2]):
        labels += rows
    return header, labels, warnings


# --------------------------------------------------------------------------------------
# Jay's SAV changes. Since 2026-09-27 the CRM never touches an order's lines in WooCommerce
# (github SaadLab06/crm-cbdoo 7fd0383, a line rewrite once changed a paid total): "Modifier"
# only appends a sentence to the customer note, redigerNoteModification's grammar, e.g.
# "Ajouter 10 g WHITE WIDOW V3 ; échantillon 2 × 1 g GORILLA GLUE ; retirer 20 g AMNESIA HAZE."
# Since 2026-10-07 (crm-cbdoo e9377f1) the grams are the line's TOTAL; "N ×" is left only on a
# product without weight ("Retirer 2 × Grinder."). Jay's own comment follows a "\u2014".
# So the export's lines are what was PAID and the note says what to SEND. A note already in the
# export changes the labels (Lukasz, 2026-09-30); « Préparer » reads it on the shop (2026-10-08),
# so one written before the click does too; one written after it is the bench's to show.
# --------------------------------------------------------------------------------------

NOTE_COL = 3                # "Customer Note" in the export
# The sheet's IMPORTRANGE of the product base: batch, VT, types, name, DDM. It was "Sheet70" until
# it was renamed on 2026-09-30 (real sheet and copy); the old name is still accepted.
PRODUCT_DB_TAB = "Report note -Base de donnée produit -"
# A "|" ends a line only when a verb follows it: WeNeed names carry one ("WeNeed | LEGENDARY SKUNK"),
# and cutting there made "WeNeed" alone, unknown to the base, so 458620's gift got no sticker (2026-10-08)
SAV = re.compile(r"(?:^|[;.!?|\n])\s*(ajouter|[ée]chantillon|[ée]change|retirer)\s+"
                 r"(?:(\d+)\s*[×x]\s*)?(?:(\d+)\s*g\s+)?"
                 r"([^;.!?|\n\u2014]+(?:\|(?!\s*(?:ajouter|[ée]chantillon|[ée]change|retirer)\b)[^;.!?|\n\u2014]+)*)",
                 re.IGNORECASE)
# Jay's comment, to the end of ITS line: "\u2014 merci. Retirer le grinder si possible" is no order
COMMENT = re.compile(r"(?:\u2014|[ \t]--[ \t])[^\n]*")


def sav_lines(note) -> list[tuple]:
    """Jay's lines in a customer note: (verb, count, grams or None, name, text as written),
    verb "ajouter" (ajouter, échantillon, échange) or "retirer". Only the CRM's own grammar at
    the start of a sentence; the team's gift lines ("Ajouter KDO1: 2g ...") are the sheet's."""
    out = []
    for m in SAV.finditer(COMMENT.sub("", str(note or ""))):
        verbe, n, g, nom = m.group(1).lower(), m.group(2), m.group(3), m.group(4).strip()
        if nom and not nom.upper().startswith("KDO"):
            out.append(("retirer" if verbe == "retirer" else "ajouter", int(n or 1),
                        int(g) if g else None, nom, m.group(0).strip(" ;.!?|\r\n\t")))
    return out


def product_key(nom) -> str:
    """One product however it is spelt: the CRM's "WENEED - TARMAC", the sheet's
    "WeNeed | TARMAC" and the shop's "WeNeed – Tarmac" are the same bag."""
    return re.sub(r"[^A-Z0-9]", "", norm(html.unescape(str(nom))))


def _sans_marque(nom) -> str:
    """The key without the brand: "WeNeed | DRIZZLE IN DAM" -> "DRIZZLEINDAM"; "" when none is written."""
    parts = re.split(r"\s*\|\s*|\s+[-–]\s+", html.unescape(str(nom)), maxsplit=1)
    return product_key(parts[1]) if len(parts) == 2 else ""


def same_product(nom, noms) -> str | None:
    """The key, among {key: name}, of the product a note names: its own, else the ONE product left
    when the brand is added or dropped (458488's "Drizzle In Dam" is "WeNeed | DRIZZLE IN DAM")."""
    k, nu = product_key(nom), _sans_marque(nom)
    if k in noms:
        return k
    hits = [c for c, n in noms.items() if _sans_marque(n) == k or nu and c == nu]
    return hits[0] if len(hits) == 1 else None


def bags_to_remove(n, g, present) -> tuple | None:
    """(k, w): the k bags of w grams a "retirer n × g g" takes out of present = {w: bags}. Since
    2026-10-07 the CRM writes the TOTAL ("Retirer 20 g X" for 2 × 10 g): the bags as written first
    (one bag of the total), else k bags of ONE weight with k × w = the total, the heaviest first.
    None: the order does not hold them."""
    total = n * g
    choix = [(n, g)] + [(int(total // w), w) for w in sorted((w for w in present if 0 < w < float("inf")),
                                                           reverse=True) if w != g and total % w == 0]
    return next(((k, w) for k, w in choix if 0 < k <= present.get(w, 0)), None)


def _meme_produit(a, b) -> bool:
    """Two spellings of one product, the brand written or not (same_product); never two empty names."""
    return bool(product_key(a)) and bool(product_key(b)) and same_product(a, {product_key(b): b}) is not None


def gift_lines(export_rows) -> dict[str, list]:
    """{order: [(product, quantity)]}: the export's gift lines, what the sheet's 🎁 rows come from
    ("&#x1f381; - SMALL BUD OG (2 grammes achetés = 1 gramme offert ; 30 g max)", "🎁 - COOKIE KUSH
    FROZEN (hydroponique) - 1 gramme"). Every order of the export is there, one without a gift with []."""
    out = {}
    for r in export_rows[1:]:
        o = cell_text(r[0]) if r else ""
        if not o:
            continue
        lignes = out.setdefault(o, [])
        nom = html.unescape(cell_text(r[ITEM])) if len(r) > ITEM else ""
        if GIFT in nom[:3]:
            nom = re.sub(r"\([^)]*\)", " ", nom.replace(GIFT, ""))
            nom = re.sub(r"\s+-\s+\d+(?:[.,]\d+)?\s*(?:grammes?|g)\s*$", "", nom, flags=re.I)
            q = cell_text(r[QTY]) if len(r) > QTY else ""
            lignes.append((nom.strip(" -\u2013|\ufe0f"), 1 if q in MISSING else _qty(q)))
    return out


def _doublons(bags, notes, bins, cadeaux, imprimable=lambda nom: True) -> tuple[list, list, dict]:
    """(bags, [(order, warning)], {(order, line number): [the sheet's rows kept]}): the sheet's own row for
    a line of Jay's, taken out BEFORE any line is applied, so a "retirer" never uses it up. Since 2026-10-09
    the team's sheet also turns "Ajouter N g X" into a row, with the batch and the name of the order's gift:
    one bag, two stickers, one of them another product (A13 / 458679 printed AMNESIA HAZE for QUEEN CALI
    HAZE). The station owns those lines (docs/CONTRAT_NOTE_COMMANDE.md) and prints them from the product
    base. The sheet's row is spelt "X - N grammes" in the order's bin, X the line's product and N its grams:
    a ".nt" row goes (the team's own "KDO1:" gifts are spelt "2g X"); a 🎁 row goes when it prints another
    product, or when it is one 🎁 bag of X more than the export's gift lines give (`cadeaux`; not known:
    one). Only the 🎁 rows spelt that way are counted: a team KDO1 gift the report lists with 🎁 ("4g X")
    is no echo and no export gift line covers it. A lone gift row printing its own name is the order's
    real gift and stays: 458552's gift SMALL BUD OG 30 g plus "Ajouter 30 g SMALL BUD OG" is two bags.
    Only for a line the station really prints (`imprimable(name)`: the base reads and knows it): else the
    sheet's row is that bag's only sticker and stays, returned so the warning names it."""
    code = lambda lab: cell_text(lab[0]).replace(GIFT, "").partition(".")[2]          # noqa: E731
    faux = lambda lab: not _meme_produit(_titre(lab[1])[0], lab[7])                   # noqa: E731
    bags, dits, gardes = list(bags), [], {}
    for order, note in sorted(notes.items()):
        b = bins.get(order)
        for ligne, (verbe, n, g, nom, texte) in enumerate(sav_lines(note) if b else []):
            if verbe != "ajouter" or g is None:   # a removal or a weightless line: the sheet makes no row
                continue
            # a line the station cannot print: its rows are only looked for, on a copy, and stay
            pris = bags if imprimable(nom) else list(bags)

            def vise(lab):   # spelt "X - N grammes" in the bin, X the line's product, N its grams
                x, w, report = _titre(lab[1])
                return report and _bac(lab) == b and _grams(w) == g and _meme_produit(x, nom)

            for _ in range(n):   # the station adds n bags: n rows of the sheet at most
                lab = next((l for l in pris if vise(l) and code(l) == "nt"), None)
                if lab is None:
                    de_x = [l for l in pris if _bac(l) == b and not code(l) and GIFT in cell_text(l[0])
                            and _titre(l[1])[2] and _meme_produit(_titre(l[1])[0], nom)]
                    donnes = (sum(q for p, q in cadeaux[order] if _meme_produit(p, nom))
                              if cadeaux is not None and order in cadeaux else None)
                    total, propres = sum(max(1, _qty(l[2])) for l in de_x), sum(not faux(l) for l in de_x)
                    # a wrong name first, else the last row (two rows printing one gift sticker: either)
                    choix = sorted((l for l in reversed(de_x) if vise(l)), key=lambda l: not faux(l))
                    if not choix:
                        break
                    lab = choix[0]
                    # a wrong name goes unless the export's gift lines give every such bag (the gift itself,
                    # misnamed: _noms_sains fixes it); its own name only past them, never the last one
                    if (total <= (donnes or 0)) if faux(lab) else (total <= max(donnes or 0, 1) or propres < 2):
                        break
                i = next(i for i, l in enumerate(pris) if l is lab)
                q = _qty(lab[2])
                pris[i:i + 1] = [lab[:2] + [str(q - 1)] + lab[3:]] if q > 1 else []
                if pris is not bags:
                    gardes.setdefault((order, ligne), []).append(f"« {cell_text(lab[0])} {cell_text(lab[1])} »")
                    continue
                # plain words, nothing to do (Michal 2026-10-14: "doublon retiré, base produit" confused the team)
                imprime = f", au nom de « {cell_text(lab[7])} » (erreur de la feuille)" if faux(lab) else ""
                dits.append((order, f"commande {order} ({b}), note SAV « {texte} » : 1 seule étiquette imprimée. "
                                    f"La feuille en ajoutait une 2e pour ce sachet{imprime} : retirée. Rien à faire."))
    return bags, dits, gardes


EN_DOUBLE = ", pas d'étiquette en double."   # how _noms_sains ends a drop apply_sav keeps off the page


def _noms_sains(rows, base, ajoutes, catalogue=False) -> tuple[list, list]:
    """(rows, [(bin, warning)]): a bag whose "Nom produit" is another product than its own "Produit
    report" never prints silently (the 4 such rows of 1,999 since 2026-09-25 were all echoes of a note).
    Left by _doublons it is printed as its title says, from the product base (`base()` = (base, why it
    cannot be read)); a product the base does not know keeps the title's name, its batch and category
    asked on the page (completer). The same bag already added from a note in that bin is an echo after
    all: it goes, never a correct-looking second bag. The team's own spellings ("2g Lifter USA", a box's
    "4 grammes de TOAD VENOM") may shorten a name: one key inside the other is the same product.
    `catalogue`: a box's bags, from « ContenuBox », never from a note. The planning prints the same row,
    so a row naming two products is said and printed as it is: the picker and the sticker agree."""
    out, dits = [], []
    for lab in rows:
        x, g, report = _titre(lab[1])
        nom = cell_text(lab[7])
        kx, kn = product_key(x), product_key(nom)
        if (isinstance(lab, BoxTitle) or not x or nom in MISSING or _meme_produit(x, nom)
                or not report and (kx in kn or kn in kx)
                or any(norm(s).startswith(("BOX ", "PACK ")) for s in (x, nom))):
            out.append(lab)
            continue
        ici = f"{cell_text(lab[0])} « {cell_text(lab[1])} » imprimait « {nom} »"
        if catalogue:
            out.append(lab)
            dits.append((_bac(lab), f"{cell_text(lab[0])} « {cell_text(lab[1])} » imprime « {nom} » : cette ligne de "
                                    "« ContenuBox » nomme deux produits, étiquette faite telle quelle (le planning dit "
                                    "pareil) : vérifiez ce sachet et le catalogue."))
            continue
        if any(_bac(a) == _bac(lab) and _grams(a[8]) == _grams(g) and _meme_produit(a[7], x) for a in ajoutes):
            dits.append((_bac(lab), f"{ici} : déjà fait d'après la note de la commande{EN_DOUBLE}"))
            continue
        db, illisible = base()
        p = db.get(same_product(x, {k: r[4] for k, r in db.items()}))
        lab = pad(lab, LABEL_WIDTH)
        if p is not None:
            batch, vt, t1, t2, name, _ = p
            out.append(lab[:3] + [batch, t1, vt, t2, name] + lab[8:])
            dits.append((_bac(lab), f"{ici} : étiquette faite au nom de « {name} » (batch {batch}) depuis la "
                                    "base produit, vérifiez ce sachet."))
        else:
            out.append(lab[:3] + ["", "", lab[5], "", x] + lab[8:])
            pourquoi = f"base produit illisible ({illisible})" if illisible else "produit absent de la base produit"
            dits.append((_bac(lab), f"{ici} : {pourquoi}, imprimé « {x} », batch et catégorie à compléter ici."))
    return out, dits


def order_notes(export_rows) -> dict[str, str]:
    """{order: its customer note} from the export (the note is on the order's first line)."""
    notes = {}
    for r in export_rows[1:]:
        if r and cell_text(r[0]) and len(r) > NOTE_COL and cell_text(r[NOTE_COL]).strip():
            notes.setdefault(cell_text(r[0]), cell_text(r[NOTE_COL]))
    return notes


def with_live_notes(export_rows, live: dict) -> tuple[list, list]:
    """(the export with each order's Customer Note replaced by the shop's on EVERY row of the
    order, the orders whose note the export did not have). « Préparer » reads the shop anyway, so
    a note Jay writes after the download reaches the labels, the sheet's gifts and the bench's
    list (458625, 2026-10-08: written 15 min after the export, its bag was never printed). An
    order the shop did not return keeps the export's note."""
    # \r\n, spaces, entities: the same note on both sides is no change
    plat = lambda s: " ".join(html.unescape(cell_text(s)).split())  # noqa: E731
    avant, rows, autres = order_notes(export_rows), export_rows[:1], set()
    for r in export_rows[1:]:
        o = cell_text(r[0]) if r else ""
        if o in live:
            # as typed: an entity's ";" would cut the sheet's "KDO1: ..." gift; through the formula guard
            note = _export_value(html.unescape(live[o]))
            if plat(note) != plat(avant.get(o, "")):
                autres.add(o)
            r = pad(r, max(len(r), NOTE_COL + 1))
            r[NOTE_COL] = note
        rows.append(r)
    return rows, sorted(autres)


def read_products(sheet) -> dict:
    """{product key: [batch, VT, type 1, type 2, name, DDM]}, the first row of each product."""
    out = {}
    tab = "Sheet70" if "Sheet70" in sheet.titles and PRODUCT_DB_TAB not in sheet.titles else PRODUCT_DB_TAB
    for r in sheet.get(resolve_tab(sheet.titles, tab), "A2:F"):
        r = [cell_text(v) for v in pad(r, 6)]
        if r[4]:
            out.setdefault(product_key(r[4]), r)
    return out


def apply_sav(labels, notes, bins, products, cadeaux=None, par_commande=None) -> tuple[list, list]:
    """(labels, warnings) with each order's note applied to its bags: a bag added gets its
    label from the product base, a removal takes its bags out (bags_to_remove). The sheet's own
    row for such a line goes first (_doublons; `cadeaux` = gift_lines of the export), and a row
    printing another product than its title is caught last (_noms_sains). `products` is called
    once, and only if a note adds a bag or a row needs it (it reads the sheet). A line that
    matches nothing (a product unknown to the base, a bag the order does not have, a base that
    cannot be read) is a warning: a customer can write "ajouter ..." too, and printing nothing
    for it is what happens today. `par_commande`, a dict, gets {order: [what was done to the
    sheet's rows]} for journal.csv."""
    bins = {cell_text(k): cell_text(v).replace(GIFT, "") for k, v in bins.items()}
    bac = lambda lab: lab[0].replace(GIFT, "").partition(".")[0]          # noqa: E731
    boite = lambda lab: lab[0].replace(GIFT, "").partition(".")[2] not in ("", "nt")  # noqa: E731
    bags = [lab for lab in labels if not boite(lab)]
    boxes = [lab for lab in labels if boite(lab)]
    lu, warnings, added = {}, [], []
    par_commande = {} if par_commande is None else par_commande

    def base():   # the product base, read once; {} and why when it cannot be read
        if not lu:
            try:
                lu["db"], lu["illisible"] = products(), ""
            except LabelError as err:
                lu["db"], lu["illisible"] = {}, str(err)
        return lu["db"], lu["illisible"]

    def imprimable(nom):   # a line printed from the base: the sheet's row for it may go (_doublons)
        db, _ = base()
        return same_product(nom, {k: r[4] for k, r in db.items()}) is not None

    bags, dits, gardes = _doublons(bags, notes, bins, cadeaux, imprimable)
    # nothing to do for the team: the order's journal line only, never the page (Michal 2026-10-15: "the
    # guys preparing the order don't need the technical information if it changes nothing for them")
    for order, dit in dits:
        par_commande.setdefault(order, []).append(dit)
    for order, note in sorted(notes.items()):
        b = bins.get(order)
        for ligne, (verbe, n, g, nom, texte) in enumerate(sav_lines(note) if b else []):
            dit = f"commande {order} : la note dit « {texte} »"
            if verbe == "retirer":   # spelt as the order's own labels: a brand left out still finds it
                ici = [lab for lab in (boxes if g is None else bags) if bac(lab) == b]
                cle = same_product(nom, {product_key(lab[7] or lab[1]): lab[7] or lab[1] for lab in ici}) \
                    or product_key(nom)
            if verbe == "retirer" and g is None:   # a box goes whole; an accessory has no label
                titre = next((lab[0] for lab in boxes if bac(lab) == b and not lab[3]
                              and product_key(lab[7] or lab[1]) == cle), None)
                boxes = [lab for lab in boxes if lab[0] != titre]
            elif verbe == "retirer":
                present = Counter()
                for lab in ici:
                    if product_key(lab[7] or lab[1]) == cle:
                        present[_grams(lab[8])] += max(1, _qty(lab[2]))
                kw = bags_to_remove(n, g, present)
                if kw is None:
                    warnings.append(f"{dit}, mais ce sachet n'est pas dans la commande.")
                    continue
                for _ in range(kw[0]):
                    i = next(i for i, lab in enumerate(bags) if bac(lab) == b and _grams(lab[8]) == kw[1]
                             and product_key(lab[7] or lab[1]) == cle)
                    q = _qty(bags[i][2])
                    bags[i:i + 1] = [bags[i][:2] + [str(q - 1)] + bags[i][3:]] if q > 1 else []
            elif g is None:   # an accessory, or a sample without its weight: done by hand
                warnings.append(f"{dit}, sans grammage : pas d'étiquette, à faire à la main.")
            else:
                db, illisible = base()
                p = db.get(same_product(nom, {k: r[4] for k, r in db.items()}))
                if p is None:
                    pourquoi = (f"mais la base produit est illisible ({illisible})" if illisible
                                else "produit absent de la base produit")
                    garde = gardes.get((order, ligne))
                    if garde:   # the sheet's own row for it stays: the bag keeps that sticker
                        dit = (f"{dit}, {pourquoi} : l'étiquette que la feuille en donne ({', '.join(garde)}) "
                               "est gardée, vérifiez ce sachet.")
                        par_commande.setdefault(order, []).append(dit)
                    warnings.append(dit if garde else f"{dit}, {pourquoi} : pas d'étiquette, à faire à la main."
                                    if illisible else f"{dit}, {pourquoi} : pas d'étiquette.")
                    continue
                batch, vt, t1, t2, name, _ = p
                # no DDM: the report leaves it empty on every label today (2026-09-15 sheet). ".nt" as
                # the sheet's own row had it: the sticker says « NT B12 » (Lukas, 2026-10-20, zpl._champ)
                added.append([f"{b}.nt", f"{name} - {g} gramme{'s' if g > 1 else ''}", str(n), batch, t1, vt,
                              t2, name, str(g), ""])
    bags, dits = _noms_sains(bags, base, added)
    boxes, dits_box = _noms_sains(boxes, base, [], catalogue=True)
    commande = {b: o for o, b in bins.items()}
    for b, dit in dits + dits_box:
        if not dit.endswith(EN_DOUBLE):   # an echo dropped: nothing to do, the journal only (as _doublons)
            warnings.append(dit)
        if b in commande:
            par_commande.setdefault(commande[b], []).append(dit)
    bags += added
    _sort_bags(bags)
    return bags + boxes, warnings


def check_first_bin(active_rows, first_bin: str, n_orders: int) -> None:
    active = [cell_text(r[0]) for r in active_rows if r and cell_text(r[0])]
    if first_bin not in active:
        raise LabelError(f"le bac {first_bin} n'est pas coché dans « Technical - BACS OK ».")
    room = len(active) - active.index(first_bin)
    if n_orders > room:
        raise LabelError(f"{n_orders} commandes mais seulement {room} bacs actifs à partir de {first_bin}.")


def run(sheet, export_rows, first_bin: str, box_suffixes=None, wait=wait_for_sheet,
        paste=True) -> dict:
    """Paste, let the sheet calculate, read the result back. A downloaded copy cannot
    recalculate, so it is replayed as it was instead of written to."""
    tabs = {k: resolve_tab(sheet.titles, name) for k, name in TABS.items()}
    orders = orders_in(export_rows)
    active_rows = sheet.get(tabs["active_bins"], "A1:A")
    check_first_bin(active_rows, first_bin, len(orders))
    if sheet.writable and paste:
        # First bin and export in ONE write: the bench reads this sheet every 30 s, and the new
        # first bin with yesterday's paste gave yesterday's orders today's bins (review
        # 2026-09-25). Blank rows wipe what is left of a longer old paste.
        old = len(sheet.get(tabs["paste"], "A1:AR"))
        rows = export_rows + [[""] * EXPORT_WIDTH] * max(0, old - len(export_rows))
        sheet.write_many([(tabs["first_bin"], "B3", [[first_bin]]), (tabs["paste"], "A1", rows)])
        snap = wait(sheet, tabs, orders, first_bin)
    else:
        snap = read_results(sheet, tabs)
    header, labels, warnings = build_labels(snap["report"], snap["kdo"],
                                            parse_boxes(snap["boxes"]), box_suffixes)
    # a "#N/A" bin is no bin: no physical bin carries it
    bins = {r[0]: r[1] for r in snap["order_bins"]
            if len(r) > 1 and r[0] and cell_text(r[1]).replace(GIFT, "").strip() not in MISSING}
    par_commande = {}   # the sheet's rows dropped or redone, kept on the order's journal line
    labels, sav_warnings = apply_sav(labels, order_notes(export_rows), bins, lambda: read_products(sheet),
                                     gift_lines(export_rows), par_commande)
    warnings += sav_warnings
    # an order the sheet gave no bin has nowhere the bench knows to go: said, done by hand (it
    # used to stop every other order of the export, 2026-10-06)
    sans_bac = sorted(orders - set(bins))
    warnings += [f"commande {o} : la feuille ne lui a pas donné de bac : à préparer à la main (le poste "
                 "d'emballage ne la verra pas)." for o in sans_bac]
    gardees = []
    for l in labels:
        if _box_inconnue(l):   # said by build_labels; the bench still lists it
            continue
        if accessoire(l):   # no bag label printed, said once, packed from the bench's list
            warnings.append(f"{cell_text(l[0])} « {cell_text(l[1]) or cell_text(l[7])} » : accessoire, "
                            "pas d'étiquette sachet (à mettre dans le colis).")
        elif _bac(l) in MISSING:   # "#N/A" in the bin column: never print a bin the bench does not know
            a_qui = (f"commande(s) sans bac : {', '.join(sans_bac)}" if sans_bac
                     else "un cadeau sans bac : voir l'onglet KDO")
            warnings.append(f"« {_nom(l)} » : pas de bac dans la feuille ({a_qui}), étiquette pas faite : "
                            "à faire à la main.")
        elif cell_text(l[2]) not in MISSING and _qty(l[2]) <= 0:   # "Quantity (- Refund)" at 0: not sent
            warnings.append(f"{cell_text(l[0])} « {_nom(l)} » : remboursé (quantité 0), pas d'étiquette.")
        else:
            if cell_text(l[2]) in MISSING:   # one label and the bench counts one: the order may say more
                warnings.append(f"{cell_text(l[0])} « {_nom(l)} » : quantité absente dans la feuille, "
                                "1 seule étiquette : vérifiez la commande.")
            gardees.append(l)
    # Lukas, 2026-10-06: "les résines doivent se trouver avec les résines même si ils sont dans une
    # box": a box's doypacks print in their category (their "bin.CODE" says the box), the box's own
    # label, which has none, after them
    _sort_bags(gardees)
    return {"orders": orders, "header": header, "labels": gardees, "warnings": warnings,
            "bins": bins, "active": active_bins(active_rows), "par_commande": par_commande}


def from_sheet(sheet, box_suffixes=None) -> dict:
    """The team already pasted the export and set the first bin by hand: read what the sheet
    calculated, never write. What the station's "Étiquettes du jour" runs on the REAL sheet
    (Lukas, 2026-09-15: never paste into it; the robot is Viewer there anyway)."""
    tabs = {k: resolve_tab(sheet.titles, name) for k, name in TABS.items()}
    export_rows = [pad(r, EXPORT_WIDTH) for r in sheet.get(tabs["paste"], "A1:AR")]
    if not orders_in(export_rows):
        raise LabelError("l'onglet « Commande du jour - export commande - » est vide : "
                         "collez d'abord l'export du jour dans la feuille.")
    first = sheet.get(tabs["first_bin"], "B3")
    first_bin = cell_text(first[0][0]).strip().upper() if first and first[0] else ""
    if not first_bin:
        raise LabelError("pas de premier bac dans « Paramètre - 1er bac à définir » (B3).")
    return run(sheet, export_rows, first_bin, box_suffixes, paste=False)


# --------------------------------------------------------------------------------------
# Version A (Lukas's spec, html/table-export-etiquettes-lumecav-v1.html): the button pastes
# the team's export itself. What it produced is remembered ("Commandes imprimées B4"), so a
# second click on the same export never makes the same labels twice.
# --------------------------------------------------------------------------------------

#: the memo is read by every page call and replaced by « Préparer ». On Windows os.replace fails (WinError 5)
#: on a file another thread holds open, and an open fails during the replace: both servers (8000, 8001) run
#: in this one process, so every read and write of it takes this lock (re-entrant: a write reads under it)
_memo_lock = threading.RLock()


def _occupe_reessaye(faire, essais=10, pause=0.05):
    """faire(), tried again for about half a second while Windows says the file is in use (an antivirus,
    the indexer, another process: no lock of ours reaches them). Still busy after that: raised."""
    for essai in range(essais):
        try:
            return faire()
        except PermissionError:
            if essai == essais - 1:
                raise
            time.sleep(pause)


def load_printed(path: Path) -> dict:
    """{"commandes": {order: "2026-09-25 09:14"}, "dernier_bac": "A23", "ecartees": {export file:
    [orders left out of it]}}. A broken file stops the button instead of being read as empty:
    empty would print every order again."""
    try:
        with _memo_lock:
            memo = json.loads(_occupe_reessaye(lambda: path.read_text(encoding="utf-8")))
    except FileNotFoundError:
        return {"commandes": {}, "dernier_bac": "", "ecartees": {}}
    except ValueError as err:
        raise LabelError(f"{path} est illisible : le renommer, puis recliquer ({err}).") from err
    return {"commandes": memo.get("commandes", {}), "dernier_bac": memo.get("dernier_bac", ""),
            "ecartees": memo.get("ecartees", {})}


def export_key(export: Path) -> str:
    """One export FILE: an order left out of it is left out of this file only, never of the next
    export that carries it once the shop is corrected."""
    return f"{export.name}|{int(export.stat().st_mtime)}"


def mark_printed(path: Path, orders, last_bin: str, when: str, ecartees=None) -> None:
    """ecartees = {export_key: [orders]}: the orders this click left out of that file. Only the
    newest export file matters, so another file's list replaces the old one."""
    # ponytail: grows by ~40 orders a day (a few KB a month); prune by date if it ever matters
    with _memo_lock:   # read and replaced as one: no page call opens it in between (files-concurrency#2)
        memo = load_printed(path)
        memo["commandes"].update({o: when for o in orders})
        memo["dernier_bac"] = last_bin
        for cle, sans in (ecartees or {}).items():
            if sans:
                memo["ecartees"] = {cle: sorted(set(memo["ecartees"].get(cle, [])) | set(sans))}
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(memo, ensure_ascii=False, indent=1), encoding="utf-8")
        _occupe_reessaye(lambda: tmp.replace(path))   # a crash mid-write never leaves half a file


def drop_printed(export_rows, printed) -> list:
    """The export without the orders already produced, header kept (spec step 4: a second
    click on the same export is safe)."""
    return export_rows[:1] + [r for r in export_rows[1:] if cell_text(r[0]) not in printed]


def active_bins(rows) -> list[str]:
    return [cell_text(r[0]) for r in rows if r and cell_text(r[0])]


def last_bin(active: list[str], used) -> str:
    """The furthest active bin among `used`: a run's bins follow each other from the first bin."""
    at = [active.index(b) for b in {cell_text(u).replace(GIFT, "").strip() for u in used} if b in active]
    return active[max(at)] if at else ""


# --------------------------------------------------------------------------------------
# Lukas, 2026-09-25: "there should be a data tracking, and double check with website"
# --------------------------------------------------------------------------------------

SKU, ITEM, QTY = 29, 31, 32   # export columns: SKU, Item Name, Quantity (- Refund)
# shop statuses that must never get labels, in the shop's own French words
REFUSED = {"cancelled": "annulée", "refunded": "remboursée", "failed": "échouée",
           "pending": "en attente de paiement", "on-hold": "en attente", "trash": "supprimée"}


def _qty(v) -> int:
    try:
        return int(float(str(v).replace(",", ".")))
    except ValueError:
        return 0


def _items(pairs) -> Counter:
    """{sku or name: quantity}; the name only when a line has no SKU."""
    out = Counter()
    for key, q in pairs:
        out[key] += q
    return +out   # drops lines at 0 (fully refunded in the export)


def check_website(export_rows, site_orders, open_orders=(), done=()) -> tuple[list, list, list]:
    """The export against the shop, BEFORE anything is pasted: (problems, warnings, the orders
    the problems are about: the page offers to go on without them, 2026-10-06).
    site_orders: the shop's copy of the export's orders; open_orders: every « En cours »
    order on the shop created before the export; done: orders the button already made."""
    ours: dict[str, list] = {}
    for r in export_rows[1:]:
        if cell_text(r[0]):
            key = cell_text(r[SKU]) or html.unescape(cell_text(r[ITEM]))
            ours.setdefault(cell_text(r[0]), []).append((key, _qty(r[QTY])))
    site = {str(o.get("number") or o["id"]): o for o in site_orders}
    problems, warnings, flagged = [], [], []
    show = lambda c: ", ".join(f"{q} x {k}" for k, q in sorted(c.items()))  # noqa: E731
    for num, lines in sorted(ours.items()):
        o = site.get(num)
        if o is None:
            problem = f"commande {num} introuvable sur le site."
        elif o["status"] in REFUSED:
            problem = f"commande {num} est « {REFUSED[o['status']]} » sur le site."
        else:
            if o["status"] != "processing":
                warnings.append(f"commande {num} est déjà « {o['status']} » sur le site.")
            theirs = _items((li.get("sku") or html.unescape(li["name"]), li["quantity"])
                            for li in o["line_items"])
            if theirs == _items(lines):
                continue
            problem = f"commande {num} : le site dit {show(theirs)}, l'export dit {show(_items(lines))}."
            if o.get("refunds"):   # a partial refund lowers the export's quantity, not the shop's line
                warnings.append(problem)
                continue
        problems.append(problem)
        flagged.append(num)
    missing = sorted({str(o.get("number") or o["id"]) for o in open_orders} - set(ours) - set(done))
    if missing:
        warnings.append(f"{len(missing)} commande(s) « En cours » sur le site ne sont pas dans cet "
                        f"export : {', '.join(missing)}.")
    return problems, warnings, flagged


JOURNAL_HEAD = ["date", "export", "commande", "bac", "étiquettes", "site", "résultat"]


def journal_rows(when: str, export: str, orders, bins: dict, labels, site: str, result: str,
                 par_commande=None) -> list:
    """One line per order of a click; the labels counted on the order's bin. `par_commande` =
    run()'s {order: [the sheet's rows dropped or redone]}, said on that order's line only."""
    per_bin = Counter(cell_text(lab[0]).replace(GIFT, "").split(".")[0] for lab in labels)
    rows = []
    for o in sorted(orders):
        b = cell_text(bins.get(o, "")).replace(GIFT, "")
        dit = "".join(f" | {d}" for d in (par_commande or {}).get(o, []))
        rows.append([when, export, o, b, per_bin.get(b, 0) if b else "", site, result + dit])
    return rows or [[when, export, "", "", "", site, result]]


def write_journal(path: Path, rows) -> None:
    """Appends to journal.csv (";" so a French Excel opens it in columns)."""
    import csv

    new = not path.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    # the BOM only at the start of the file: Excel then reads the accents right
    with path.open("a", newline="", encoding="utf-8-sig" if new else "utf-8") as f:
        w = csv.writer(f, delimiter=";")
        if new:
            w.writerow(JOURNAL_HEAD)
        w.writerows(rows)


def next_bin(active: list[str], last: str, n_orders: int = 1) -> str:
    """The bin after `last`; the first active bin when the day's orders do not fit before the
    end of the list (a run never wraps: check_first_bin)."""
    if not active:
        return ""
    at = active.index(last) + 1 if last in active else 0
    return active[at] if len(active) - at >= n_orders else active[0]


# --------------------------------------------------------------------------------------
# The click
# --------------------------------------------------------------------------------------

def load_config(path: Path) -> dict:
    """config.json is only needed for the real run (the copy's ID): offline tests and --who
    work without it."""
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def guard_copy(sheet, allow_live: bool) -> None:
    """Until the button is given access to the real sheet, it only writes to a copy.
    File > Make a copy names it "Copy of ..." (or "Copie de ...")."""
    if sheet.writable and not allow_live and not re.match(r"(?i)(copy of|copie de) ", sheet.title):
        raise LabelError(f"« {sheet.title} » n'est pas une copie. Le bouton n'écrit que dans une copie "
                         "tant que l'accès à la vraie feuille n'est pas donné.")


def _as_number(v: str):
    return int(v) if re.fullmatch(r"-?\d+", v or "") else v


def write_label_file(header, labels, out_dir: Path) -> Path:
    """The team's own file: same name, tab and layout, so their ZDesigner label prints it
    unchanged. It replaces the previous one, as the team pastes over yesterday's list."""
    out_dir.mkdir(parents=True, exist_ok=True)
    from openpyxl import Workbook

    path = out_dir / LABEL_FILE
    wb = Workbook()
    ws = wb.active
    ws.title = LABEL_TAB
    ws.append([v or None for v in header])
    for lab in labels:
        ws.append([_as_number(v) if v else None for v in lab])
    wb.save(path)
    return path


# PROCESS CBDOO section 10, étape 1: the picking list, one A4 landscape page set per poste.
# The tab is the team's pivot table; its carrier filter is redone here, not trusted.
LISTING_TAB = "Report - Résumé (aide Preparation commande) - V3"
LISTING_WIDTH = 13  # A:M, what the team selects before Ctrl+P
NOT_A_CARRIER = MISSING | {"Total", "Shipping Method Title", "(vides)"}


def read_listing(sheet) -> tuple[list, dict]:
    """The planning tab, and the box catalogue its boxes are opened from: the labels' own
    (« ContenuBox - pour étiquettes »), so the planning never lists another content than the
    labels print. No catalogue (tab renamed): the planning reads the box's own cell."""
    rows = sheet.get(resolve_tab(sheet.titles, LISTING_TAB), "A1:M")
    try:
        boxes = parse_boxes(sheet.get(resolve_tab(sheet.titles, TABS["boxes"]), "A1:I"))
    except LabelError:
        boxes = {}
    return rows, boxes


SACHET_DE = re.compile(r"(\d+(?:[.,]\d+)?)\s*grammes?\s+de\s+(.+)", re.I)   # "2 grammes de SUPREME 50%"


def _ouvrir_au_planning(r, boxes) -> list:
    """A box on the planning, one line per doypack, the box's name in front (Lukas, 2026-10-06:
    "Box doit être plus visible, par exemple une ligne par produit avec le mot box devant"). The
    sheet gives one row whose product cell lists the doypacks, one per line, the box's name at the
    end ("…2 grammes de ORIGINAL AFGHAN.    BOX PARTAGE" on the live sheet)."""
    texte = cell_text(r[6])
    fin = re.search(r"\b(?:BOX|PACK)\s+[^\n]*$", texte, re.I)   # the box's name ends the cell
    if not fin or "CADEAU" in norm(texte):   # a gift line keeps its « /!\CADEAUX » as the sheet wrote it
        return [r]
    nom, box = fin.group(0).strip(), boxes.get(norm(fin.group(0)))
    if box and box["bags"]:
        contenu = [(cell_text(b[6]), cell_text(b[7])) for b in box["bags"]]
    else:
        lignes = [l.strip(" .") for l in texte[:fin.start()].splitlines()]
        contenu = [(m.group(2).strip(), m.group(1)) for m in map(SACHET_DE.fullmatch, lignes) if m]
    if not contenu:
        return [r]
    out = []
    for i, (produit, g) in enumerate(contenu):
        x = list(r)
        x[6] = f"{nom} · {produit}"
        x[7] = f"{g} gramme{'s' if _grams(g) > 1 else ''}" if g else ""
        if i:
            x[1] = ""   # the order number shows on its first line only, as in the sheet
        out.append(x)
    return out


def picking_list(rows, boxes=None) -> dict[str, list[list[str]]]:
    """{poste letter: rows}, the poste being the bin's letter (A11 is poste A). Row 1 of the
    pivot is its header, row 2 its "Total"; rows without a valid carrier or bin are dropped,
    as the doc's filter says. A box is opened into its doypacks (`boxes`: read_listing)."""
    postes: dict[str, list[list[str]]] = {}
    for r in rows[1:]:
        r = pad(r, LISTING_WIDTH)[:LISTING_WIDTH]
        if r[0] in NOT_A_CARRIER or r[4] in MISSING:
            continue
        postes.setdefault(r[4][0].upper(), []).extend(_ouvrir_au_planning(r, boxes or {}))
    return dict(sorted(postes.items()))


def listing_html(header, postes, export: str, imprimer: str = "/listing/imprimer") -> str:
    """One printable page: Ctrl+P once prints every poste (A4 landscape, a new page per poste,
    "Export <n> - Poste X" on top). The export number is typed once at the top of the screen.
    `imprimer`: where its button sends the print; a past export's kept planning (2026-10-14) prints
    itself again, never the sheet's planning of the day."""
    e = html.escape
    vis = [i for i, h in enumerate(header) if cell_text(h).strip()]   # the team's print leaves the "A11-4" column out
    qty = {i for i in vis if norm(header[i]).startswith("QUANTIT")}
    head = "".join(f"<th>{e(header[i])}</th>" for i in vis)

    def cell(r, i):
        big = i in qty and _qty(r[i]) > 1
        return f'<td class="q2">{e(r[i])}</td>' if big else f"<td>{e(r[i])}</td>"

    parts = []
    for poste, rows in postes.items():
        body, grey, before = [], False, None   # the first order grey, as on the team's print
        for r in rows:
            grey, before = (grey if r[5] == before else not grey), r[5]
            body.append(f'<tr class="{"g" if grey else ""}">' + "".join(cell(r, i) for i in vis) + "</tr>")
        body = "".join(body)
        orders = len({r[5] for r in rows})
        parts.append(f'<section><h1>Export <span class="exp">{e(export)}</span> - Poste {e(poste)}'
                     f'<small>{orders} commande(s)</small></h1>'
                     f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></section>")
    if not parts:
        parts.append("<p>Aucune commande dans le listing.</p>")
    return f"""<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Listing de commandes</title>
<style>
@page {{ size: A4 landscape; margin: 12mm; }}
body {{ font: 10pt Arial, sans-serif; margin: 0; }}
.bar {{ padding: 10px; background: #eee; font-size: 14px; }}
.bar input {{ font-size: 14px; width: 12em; }}
section {{ break-after: page; }} section:last-child {{ break-after: auto; }}
h1 {{ font-size: 16pt; margin: 6px 0; }} h1 small {{ font-weight: normal; margin-left: 12px; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border: 1px solid #666; padding: 3px 5px; text-align: left; vertical-align: top; }}
th {{ background: #c8c8c8; }} tr.g td {{ background: #f3f3f3; }}
td.q2 {{ background: #3c3c3c !important; color: #fff; font-weight: bold; }}
* {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
thead {{ display: table-header-group; }} tr {{ break-inside: avoid; }}
@media print {{ .bar {{ display: none; }} }}
</style></head><body>
<div class="bar">N° de l'export : <input value="{e(export)}"
 oninput="document.querySelectorAll('.exp').forEach(s => s.textContent = this.value)">
 <button onclick="imprimer(this)">Imprimer sur l'Imprimante Logistique</button> <span id="imp"></span></div>
{''.join(parts)}
<script>
// Straight to "Imprimante Logistique" through the station (POST /listing/imprimer, or a kept planning's
// own route): no print window. Opened from a file (--listing --out), there is no station: the browser's
// own print window then.
async function imprimer(b) {{
  const out = document.getElementById("imp"), exp = document.querySelector(".bar input").value;
  b.disabled = true; out.textContent = "Impression…"; out.style.color = "";
  try {{
    const r = await (await fetch({json.dumps(imprimer)}, {{method: "POST",
      headers: {{"Content-Type": "application/json"}}, body: JSON.stringify({{export: exp}})}})).json();
    out.textContent = r.ok ? `Imprimé sur ${{r.imprimante}} : ${{r.pages}} page(s), poste(s) ${{r.postes.join(", ")}}.`
                           : r.problems.join(" ");
    out.style.color = r.ok ? "#15803d" : "#b91c1c";
  }} catch (e) {{ out.textContent = ""; print(); }}
  b.disabled = false;
}}
</script>
</body></html>"""


def ask_first_bin(sheet, tab: str) -> str:
    rows = sheet.get(tab, "B3")
    default = rows[0][0] if rows and rows[0] else ""
    return input(f"Premier bac [{default}] : ").strip() or default


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):  # the Windows console cannot print 🎁 otherwise
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Bouton étiquettes doypack (PROCESS CBDOO, section 8).")
    ap.add_argument("--export", type=Path, nargs="?", const=AUTO, metavar="EXPORT.xlsx",
                    help="export WooCommerce .xlsx (défaut : le plus récent des Téléchargements). "
                         "Sans chemin : la copie de la feuille téléchargée, pour tester")
    ap.add_argument("--first-bin", help="premier bac, ex. A11 (défaut : demandé)")
    ap.add_argument("--offline", type=Path, nargs="?", const=AUTO, metavar="FEUILLE.xlsx",
                    help="test sans Google : rejoue une copie téléchargée de la feuille "
                         "(sans chemin : la plus récente des Téléchargements)")
    ap.add_argument("--who", action="store_true",
                    help="affiche l'adresse Google du bouton : c'est avec elle qu'on partage la copie")
    ap.add_argument("--listing", action="store_true",
                    help="listing de commandes par poste (section 10, étape 1), à imprimer")
    ap.add_argument("--config", type=Path, default=HERE / "config.json")
    ap.add_argument("--out", type=Path, help="dossier du fichier produit (défaut : label_button/out)")
    args = ap.parse_args(argv)
    try:
        cfg = load_config(args.config)
        downloads = Path(cfg.get("downloads") or Path.home() / "Downloads")
        credentials = HERE / cfg.get("credentials", "private/service_account.json")
        if args.who:
            print(robot_email(credentials))
            return 0
        if args.listing:
            # read only: works on the real sheet without allow_live_sheet
            sheet = GoogleSheet(cfg["spreadsheet_id"], credentials)
            rows, boxes = read_listing(sheet)
            path = (args.out or HERE / cfg.get("out_dir", "out")) / "listing.html"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(listing_html(rows[0], picking_list(rows, boxes), datetime.now().strftime("%d/%m")),
                            encoding="utf-8")
            print(f"Listing : {path}")
            return 0
        if args.offline:
            path = find_sheet_copy(downloads) if args.offline is AUTO else args.offline
            sheet = XlsxSheet(path)
            paste = resolve_tab(sheet.titles, TABS["paste"])
            export_rows = [pad(r, EXPORT_WIDTH) for r in sheet.get(paste, "A1:AR")]
            source = f"{path.name} (hors ligne : résultat de la feuille tel que téléchargé)"
        else:
            export = (find_sheet_copy(downloads) if args.export is AUTO
                      else args.export or find_export(downloads))
            export_rows = read_export(export)
            if not cfg.get("spreadsheet_id"):
                raise LabelError(f"pas d'ID de feuille : copiez config.example.json en "
                                 f"{args.config.name} et collez l'ID de votre copie (voir PLAN.md).")
            sheet = GoogleSheet(cfg["spreadsheet_id"], credentials)
            guard_copy(sheet, bool(cfg.get("allow_live_sheet")))
            source = export.name
        print(f"Export : {source}, {len(orders_in(export_rows))} commande(s)")
        first_bin = args.first_bin or ask_first_bin(sheet, resolve_tab(sheet.titles, TABS["first_bin"]))
        result = run(sheet, export_rows, first_bin.strip().upper(), cfg.get("box_suffixes"))
    except (LabelError, SansInternet) as err:
        print(f"\nRIEN N'EST PRODUIT : {err}")
        return 1
    for warning in result["warnings"]:
        print(f"  ⚠ {warning}")
    reste, _ = completer(result["labels"])   # the station asks on its page; this test tool stops
    if reste:
        print("\nRIEN N'EST PRODUIT. À corriger dans la feuille, puis relancer :")
        for d in reste:
            print(f"  - « {d['produit']} » ({', '.join(d['bacs'])}) : {', '.join(d['champs'])} manquant.")
        return 1
    out_dir = args.out or HERE / cfg.get("out_dir", "out")
    try:
        path = write_label_file(result["header"], result["labels"], out_dir)
    except PermissionError:
        print(f"\nRIEN N'EST PRODUIT : {out_dir / LABEL_FILE} est ouvert (Excel ou ZDesigner). "
              "Fermez-le, puis relancez.")
        return 1
    bins = sorted({b.replace(GIFT, "") for b in result["bins"].values()})
    span = f", bacs {bins[0]} à {bins[-1]}" if bins else ""
    print(f"\nOK : {len(result['labels'])} étiquette(s) pour {len(result['orders'])} commande(s){span}.")
    print(f"Fichier : {path}")
    print("Rien n'a été imprimé (version test).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
