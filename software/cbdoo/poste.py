"""Le poste d'expédition v1, as Lukas drew it (html/poste-expedition-lot1-6.html).

One parcel at a time. Three things drive it: the bin QR under the scanner and the pedal
(both on the laptop), the checkboxes, "Valider la photo" and "Ne part pas aujourd'hui"
(touched on the tablet). The state lives here and not in a page because the scanner is on
one machine and the finger on another: both pages only draw `etat()`.

Orders, bins and the bags in each bin come from the client's Google Sheet, through the
label button's own reader (label_button/button.py). The list on the tablet is the list of
labels that were printed, so a gift bag or a box's bags cannot be left out, and the bin is
the sheet's, never one this station invents.
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
import threading
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Callable

from . import zpl
from .journal import EXPEDIE, NEPART, charge as ligne_journal
from .service import StationError

try:                  # bundled into cbdoo-station.exe (cbdoo-station.spec)
    import button
except ImportError:   # a checkout: the label button sits next to software/
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "label_button"))
    import button

TRANSPORTEURS = ["Colissimo", "Chronopost", "GLS"]
RAISONS = ["Produit manquant", "Autre"]
OK, ERREUR = "OK", "Erreur"
CTRL_VIDE = {"e1": None, "etape": 0, "erreur": False, "sel": [], "note": ""}
FLASH_S = 3.0
RECHARGE_S = 10.0      # an unknown bin re-reads the sheet at most this often
RELIRE_S = 30.0        # and read again this often anyway (suivre): ~6 Sheets calls a minute of 60
MAX_PHOTO = 30_000_000   # a full 4K still, uncompressed by us (poste.html cliche): ~3-12 MB


def _apercu(fichier: str) -> str:
    """453615_1.jpg -> 453615_1.apercu.jpg: the light copy the laptop makes of the same still."""
    return fichier[:-4] + ".apercu.jpg"

SCHEMA = """
CREATE TABLE IF NOT EXISTS poste_commandes (
    e1 TEXT PRIMARY KEY,   -- N° commande
    e2 TEXT NOT NULL,      -- transporteur
    e4 TEXT NOT NULL,      -- bac
    lignes TEXT NOT NULL,  -- JSON [[nom, variation, cadeau], ...], one line per unit (E3)
    coches TEXT NOT NULL,  -- JSON [bool, ...] (E5)
    lot INTEGER NOT NULL,  -- the DAY the sheet last gave us this order (date.toordinal())
    e7 TEXT,               -- colis terminé: time of the FIRST validation
    e10 TEXT,              -- ne part pas aujourd'hui: the reason
    e10_jour TEXT,
    e8 TEXT,               -- contrôle: NULL = still in Catherine's queue, "OK" | "Erreur"
    e9 TEXT,               -- note d'erreur: the products she picked, plus her note
    e8_a TEXT,             -- when she answered
    file_t TEXT,           -- entered her queue at: the queue is oldest first
    prio INTEGER NOT NULL DEFAULT 0,      -- 1 = corrected, goes back to the front
    corrige INTEGER NOT NULL DEFAULT 0,   -- came back after an error, shown as "Corrigé"
    lu INTEGER,            -- number of the last reading of the sheet that listed this order
    attendu INTEGER        -- bags the packer should count in the bin: a box is one, a gift is one
);
CREATE TABLE IF NOT EXISTS poste_photos (
    id INTEGER PRIMARY KEY,
    e1 TEXT NOT NULL,
    fichier TEXT NOT NULL,
    prise TEXT NOT NULL,
    validee INTEGER NOT NULL DEFAULT 0,  -- E6: every shot is kept, one is validated
    de INTEGER,            -- the shipping-label camera's shot: id of the parcel photo of the same press
    sans_etiquette INTEGER -- 1 = the label camera gave no still; 2 = its still is the next pedal press
);
CREATE TABLE IF NOT EXISTS poste_numeros (
    e1 TEXT PRIMARY KEY,   -- the last photo number used for an order: kept when a test parcel is deleted,
    n INTEGER NOT NULL     -- or the repacked order's photos would reuse its names (and its cached pictures)
);
"""


COLONNES_CONTROLE = [("e8", "TEXT"), ("e9", "TEXT"), ("e8_a", "TEXT"), ("file_t", "TEXT"),
                     ("prio", "INTEGER NOT NULL DEFAULT 0"),
                     ("corrige", "INTEGER NOT NULL DEFAULT 0"), ("lu", "INTEGER"),
                     ("attendu", "INTEGER"),
                     ("note_export", "TEXT"),   # Jay's customer note as the export carried it
                     ("client", "TEXT")]        # the name on the parcel, for Catherine's red band


def _ajouter_colonnes(conn: sqlite3.Connection) -> None:
    """CREATE TABLE IF NOT EXISTS leaves an existing table alone, so the control station's
    columns (and `lu`) are added here. Runs every start-up, does nothing once they are there."""
    a = {r["name"] for r in conn.execute("PRAGMA table_info(poste_commandes)")}
    for nom, decl in COLONNES_CONTROLE:
        if nom not in a:
            conn.execute(f"ALTER TABLE poste_commandes ADD COLUMN {nom} {decl}")
    photos = {r["name"] for r in conn.execute("PRAGMA table_info(poste_photos)")}
    for nom in ("de", "sans_etiquette"):   # the second camera, 2026-10-04
        if nom not in photos:
            conn.execute(f"ALTER TABLE poste_photos ADD COLUMN {nom} INTEGER")
    conn.commit()


def transporteur(titre: str) -> str:
    """WooCommerce's "Shipping Method Title" to one of the three carriers' sacks."""
    t = (titre or "").lower()
    for nom in TRANSPORTEURS:
        if nom.lower() in t:
            return nom
    # ponytail: the shop's untitled "(24h)" options ("Point Relais (24h): Offert") are
    # taken as Chronopost, the only 24 h carrier of the three. Unconfirmed by CBDOO.
    return "Chronopost" if "24h" in t else ((titre or "").strip() or "?")


def _libelle(nom: str, var: str, cadeau: bool) -> str:
    return ("🎁 " if cadeau else "") + f"{nom} {var}".strip()


def _etapes(row) -> list[dict]:
    """Catherine's checklist for one parcel: the order, the carrier, how many products, then
    one step per product. Two of the same product make two steps, "1 sur 2" and "2 sur 2",
    because the photo shows two bags and she has to see both."""
    lignes = json.loads(row["lignes"])
    total, vus = Counter(map(tuple, lignes)), Counter()
    # the customer's name too (Michal, 2026-10-08): on a far or blurred label photo the order
    # number cannot be read, and Catherine checked the name instead
    client = (row["client"] or "") if "client" in row.keys() else ""
    out = [{"q": f"Commande {row['e1']}{' ' + client if client else ''} ?", "n": ""},
           {"q": f"Transporteur {row['e2']} ?", "n": ""},
           {"q": f"{len(lignes)} produit(s) sur la photo ?", "n": ""}]
    for ligne in lignes:
        k = tuple(ligne)
        vus[k] += 1
        out.append({"q": _libelle(*ligne),
                    "n": f"{vus[k]} sur {total[k]}" if total[k] > 1 else ""})
    return out


def _note_erreur(row, ctrl: dict) -> str:
    """What lands in the sheet's "Note d'erreur": the products she picked, plus her note.
    Stopped on a question rather than a product, the question itself is the note."""
    lignes = json.loads(row["lignes"])
    note = (ctrl["note"] or "").strip()
    noms = [_libelle(*lignes[i]) for i in sorted(ctrl["sel"]) if 0 <= i < len(lignes)]
    if noms:
        manque = "il manque " + ", ".join(noms)
        return f"{', '.join(noms)} : {note}" if note else manque
    i, etapes = ctrl["etape"], _etapes(row)
    if i >= len(etapes):          # seen at the recap: her note is all there is
        return note
    base = {0: f"ce n'est pas la commande {row['e1']}",
            1: f"ce n'est pas le bon transporteur, attendu {row['e2']}",
            2: "le nombre de produits ne correspond pas"}.get(i, etapes[i]["q"])
    return f"{base} : {note}" if note else base


def commandes_de_la_feuille(sheet, box_suffixes=None) -> list[dict]:
    """Every order the sheet gave a bin: {e1, e2, e4, lignes}, lignes from the labels."""
    tabs = {k: button.resolve_tab(sheet.titles, n) for k, n in button.TABS.items()}
    snap = button.read_results(sheet, tabs)
    _, labels, _ = button.build_labels(snap["report"], snap["kdo"],
                                       button.parse_boxes(snap["boxes"]), box_suffixes)
    export = sheet.get(tabs["paste"], "A1:AR")
    # Jay's note, as the export carried it: the same bags as the labels the button printed
    notes = button.order_notes(export)
    # a "#N/A" bin is no bin, as for the labels: no physical bin carries it, and taken for one it
    # lumped every unbinned order together and made a later paste drop the earlier one (2026-10-06)
    bins = {r[0]: r[1] for r in snap["order_bins"] if len(r) > 1 and r[0]
            and button.cell_text(r[1]).replace(button.GIFT, "").strip() not in button.MISSING}
    labels, _ = button.apply_sav(labels, notes, bins, lambda: button.read_products(sheet))
    par_bac, attendu = defaultdict(list), Counter()
    for lab in labels:
        bac, _, code = lab[0].replace(button.GIFT, "").partition(".")   # A12🎁, A13.BSD, A14.nt
        if button.cell_text(bac) in button.MISSING:
            continue
        n = int(lab[2]) if str(lab[2]).isdigit() else 1
        poids = lab[8] or ""
        var = f"{poids} g" if re.fullmatch(r"\d+(?:[.,]\d+)?", poids) else ""
        # a product missing from the base has "#N/A" for its name: the tablet shows "Produit report"
        nom = lab[7] if button.cell_text(lab[7]) not in button.MISSING else lab[1]
        # the tablet lists the bin smallest bag first (Saad, 2026-10-07); a box stays one block (its
        # name, then its bags, one code A13.BSD) after the bags; what has no weight (a grinder) last
        g = re.fullmatch(r"(\d+(?:[.,]\d+)?) g", var)
        rang = (1, code) if code and code != "nt" else (0, float(g[1].replace(",", "."))) if g else (2, "")
        par_bac[bac] += [(rang, [nom, var, button.GIFT in lab[0]]) for _ in range(n)]
        # what the packer counts in the bin: a box is one thing (its own label, never its bags, even
        # a bag with no batch now that a missing batch no longer stops the labels), a gift note is
        # one more bag (Lukas, 2026-09-24)
        if not code or code == "nt" or isinstance(lab, button.BoxTitle):
            attendu[bac] += n

    head = export[0] if export else []
    col = head.index("Shipping Method Title") if "Shipping Method Title" in head else -1
    titres = {button.cell_text(r[0]): r[col] for r in export[1:]
              if col >= 0 and len(r) > col and r[0]}
    # the name on the parcel, shipping name else billing (Lukas, 2026-10-05: the red band says
    # bin, customer, order and problem)
    paires = [[head.index(n) if n in head else -1 for n in (f"First Name ({q})", f"Last Name ({q})")]
              for q in ("Shipping", "Billing")]
    clients: dict[str, str] = {}
    for r in export[1:]:
        e1 = button.cell_text(r[0]) if r else ""
        for p in paires:
            nom = " ".join(button.cell_text(r[i]).strip() for i in p if 0 <= i < len(r)).strip()
            if e1 and nom:
                clients.setdefault(e1, nom)
                break

    out = []
    for o, b in bins.items():
        e1, e4 = button.cell_text(o), b.replace(button.GIFT, "")
        out.append({"e1": e1, "e2": transporteur(titres.get(e1, "")), "e4": e4,
                    "lignes": [l for _, l in sorted(par_bac.get(e4, []), key=lambda x: x[0])],
                    "attendu": attendu.get(e4, 0),
                    "note": notes.get(e1, ""), "client": clients.get(e1, "")})
    return out


def source_depuis_config(path: Path) -> Callable[[], list[dict]] | None:
    """The label button's config.json says which sheet and which key: one place for both
    tools. None when the button is not set up on this machine."""
    if not path.exists():
        return None
    cfg = json.loads(path.read_text(encoding="utf-8"))
    if not cfg.get("spreadsheet_id"):
        return None
    key = path.parent / cfg.get("credentials", "private/service_account.json")
    return lambda: commandes_de_la_feuille(button.GoogleSheet(cfg["spreadsheet_id"], key),
                                           cfg.get("box_suffixes"))


class Poste:
    def __init__(self, conn: sqlite3.Connection, photos_dir: str | Path,
                 source: Callable[[], list[dict]] | None = None,
                 publish: Callable[[dict], None] = lambda etat: None,
                 now: Callable[[], float] = time.time,
                 etiquette: Callable[[str], str] | None = None,
                 imprimer: Callable[[str], None] = lambda z: None,
                 journal=None,
                 note_site: Callable[[str], str] | None = None):
        self.conn, self.photos = conn, Path(photos_dir)
        self.source, self.publish, self.now = source, publish, now
        # v2 of Lukas's table: the carrier label prints on the bin scan. `etiquette` reads the
        # shop's own label for an order (carrier.from_env().zpl_for). None until the WordPress
        # snippet is live, and then nothing prints at all, which is v1.
        self.etiquette, self.imprimer = etiquette, imprimer
        # cbdoo/journal.py: each finished parcel's row and photo for CBDOO's sheet. None = off.
        self.journal = journal
        self.label = None      # the open parcel's label: {kind, raison}; None = nothing tried
        # Jay's changes AFTER the export (Lukasz, 2026-09-30: today a Signal message): note_site
        # reads the shop's customer note for an order, sav is what it added for the open parcel
        self.note_site, self.sav = note_site, None
        conn.executescript(SCHEMA)
        _ajouter_colonnes(conn)   # a bench installed before the control station
        # ponytail: the open parcel is kept in memory; after a restart the packer scans the
        # bin again and finds the ticks and photos where he left them (they are in the DB)
        self.lock = threading.RLock()
        self.mode, self.cur, self.flash = "scan", None, None
        # "Nombre de produit ?" for the open parcel, in memory like the parcel itself
        self.compte = None
        self.qr = None         # the camera's bags seen for the open parcel, see camera()
        self.bascule = None    # another bin scanned while a parcel is open: "Passer au bac X ?"
        # ponytail: Catherine's cursor is in memory like the packer's open parcel. A restart
        # restarts her checklist on the same parcel; nothing is committed before she answers.
        self.ctrl = dict(CTRL_VIDE)
        self.chargement = {"commandes": None, "a": None,
                           "erreur": None if source else "feuille non configurée"}
        self._essai = float("-inf")
        self._lecture = threading.Lock()

    # -- the sheet --------------------------------------------------------------------

    def charger(self) -> dict:
        """Read the sheet: at start-up, every RELIRE_S (suivre), and when a scanned bin is
        unknown. One reading at a time: an older answer landing after a newer one would hand
        the bins back to the paste before."""
        if not self._lecture.acquire(blocking=False):
            with self._lecture:                         # one is under way: its answer will do
                return self.etat()
        try:
            self._essai = self.now()
            if self.source is None:
                return self.etat()
            try:
                commandes = self.source()              # the network, outside the lock
            except Exception as e:                      # noqa: BLE001  the bench keeps running
                with self.lock:                         # on what it read last
                    self.chargement["erreur"] = f"{type(e).__name__}: {e}"
                return self._change()
            with self.lock:
                lot = self._lot()
                n = self.conn.execute("SELECT COALESCE(MAX(lu), 0) + 1 FROM poste_commandes").fetchone()[0]
                # the whole reading or none of it (2026-10-07): a row that raised halfway left the
                # write transaction open until some later commit, and the journal waited on it
                with self.conn:
                    for c in commandes:
                        lignes = json.dumps(c["lignes"], ensure_ascii=False)
                        vide = json.dumps([False] * len(c["lignes"]))
                        row = self._row(c["e1"])
                        if row is None:
                            self.conn.execute(
                                "INSERT INTO poste_commandes (e1, e2, e4, lignes, coches, lot, lu, attendu,"
                                " note_export, client) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                (c["e1"], c["e2"], c["e4"], lignes, vide, lot, n, c.get("attendu"),
                                 c.get("note", ""), c.get("client", "")))
                        elif row["e7"] or row["lignes"] == lignes or c["e1"] == self.cur:
                            self.conn.execute("UPDATE poste_commandes SET e2=?, e4=?, lot=?, lu=?, attendu=?,"
                                              " note_export=?, client=? WHERE e1=?",
                                              (c["e2"], c["e4"], lot, n, c.get("attendu"), c.get("note", ""),
                                               c.get("client", ""), c["e1"]))
                        else:   # new lines for this order (a new export): old ticks no longer apply
                            self.conn.execute(
                                "UPDATE poste_commandes SET e2=?, e4=?, lignes=?, coches=?, lot=?, lu=?,"
                                " attendu=?, note_export=?, client=? WHERE e1=?",
                                (c["e2"], c["e4"], lignes, vide, lot, n, c.get("attendu"), c.get("note", ""),
                                 c.get("client", ""), c["e1"]))
                    self._remplacer({c["e1"]: c["e4"] for c in commandes}, lot)
                self.chargement = {"commandes": len(commandes), "erreur": None,
                                   "a": datetime.fromtimestamp(self.now()).strftime("%H:%M")}
            return self._change()
        finally:
            self._lecture.release()

    def _remplacer(self, nouveaux: dict, lot: int) -> None:
        """A paste that starts again on bins an earlier paste still holds (2026-09-24: 36 orders
        in A11..A46, packed by hand, then 7 new ones in A11..A17, and A11 opened a morning order).
        The team never pastes while bins of an earlier paste still wait (Saad, 2026-09-15), so a
        paste taking a bin from an order still waiting in it means that whole earlier paste is
        gone: its unfinished orders leave the day (lot 0). An earlier paste whose bins were not
        reused stays (Lukas, 2026-09-18). Finished parcels, photos and journal rows: untouched."""
        bacs = set(nouveaux.values())
        restes = [r for r in self.conn.execute(
            "SELECT * FROM poste_commandes WHERE lot=? AND e7 IS NULL", (lot,)) if r["e1"] not in nouveaux]
        vieux = {r["lu"] for r in restes if r["e4"] in bacs
                 and not (r["e10"] and r["e10_jour"] == self._jour())}   # set aside: bin freed
        for r in restes:
            if r["lu"] not in vieux:
                continue
            if r["e1"] == self.cur:
                if self.mode != "ouverte" or any(json.loads(r["coches"])) or self._photo(r["e1"]):
                    continue              # ticks or a photo on it: the packer finishes what he started
                self.mode, self.cur, self.label = "scan", None, None
                self._flasher(f"Nouvelle commande dans le bac {r['e4']} : scannez-le à nouveau")
            self.conn.execute("UPDATE poste_commandes SET lot=0 WHERE e1=?", (r["e1"],))

    def suivre(self, dormir: Callable[[float], None] = time.sleep) -> None:
        """The background reading, for as long as the station runs (a daemon thread, api.py).
        A new paste reuses bins the bench already knows, and a known bin never asks for a
        reading: without this, A11 kept opening the order of the paste before (2026-09-24).
        A failed reading keeps the last good one and the next try comes RELIRE_S later."""
        while True:
            attente = self._essai + RELIRE_S - self.now()
            if attente > 0:
                dormir(attente)
            else:
                try:
                    self.charger()
                except Exception as e:                  # noqa: BLE001  a dead thread reads no more
                    self.chargement["erreur"] = f"{type(e).__name__}: {e}"

    # -- the packer's actions ---------------------------------------------------------

    def scan(self, code: str, alt: str = "") -> dict:
        brut, alt = code.strip().upper(), alt.strip().upper()
        # an ORDER number typed on the laptop (Jay's notes name orders, the team works by bin,
        # 2026-10-05): "which bin is it?" said on both screens, nothing opened, nothing printed
        num = next((c for c in (brut, alt) if re.fullmatch(r"\d{5,9}", c)), None)
        if num is not None:
            return self.quel_bac(num)
        with self.lock:
            code = self._choisir(brut, alt)
            refus = self._autre_bac(code)
            if refus is not None:
                return refus
            relire = not self._connu(code)   # finished or freed bins are known: no reading
        if relire and self.now() - self._essai >= RECHARGE_S:
            self.charger()                   # a bin never heard of: maybe a newer export
        with self.lock:
            code = self._choisir(brut, alt)
            refus = self._autre_bac(code)    # a parcel may have opened during the reading
            if refus is not None:
                return refus
            row = self._par_bac(code)
            if row is None:
                fini = self._fini_par_bac(code)
                if fini is None:             # unknown bin: ignored, as in the mockup
                    return self.etat()
                # a bin packed today, scanned again: the photo was not good enough (Saad,
                # 2026-09-24). It reopens for a new photo only, like Catherine's red band; scanning
                # another bin before a new photo leaves it as it was.
                self.mode, self.cur, self.label, self.sav = "correction", fini["e1"], None, None
                self.compte = {"essais": 0, "fait": True, "ecart": None}
                return self._change()
            self.mode, self.cur, self.label, self.bascule, self.sav = "ouverte", row["e1"], None, None, None
            # counted already if the parcel has a photo: the count comes before it, no recount
            deja = self._photo(row["e1"]) is not None
            self.compte = {"essais": 0, "fait": deja, "ecart": None}
            etat = self._change()            # the tablet shows the order before the shop answers
        if self.note_site is not None:       # the shop answers on its own time, never the scan's
            threading.Thread(target=self._verifier_sav,
                             args=(row["e1"], row["note_export"] or "", row["lignes"]), daemon=True).start()
        if self.etiquette is None:
            return etat
        return self._imprimer_etiquette(row["e1"], row["e4"], row["e2"])

    def client(self, e1: str) -> str:
        """The name on the parcel as the sheet gave it, "" when unknown (« Réimprimer une ancienne
        commande » shows it beside the bin, Saad 2026-10-08)."""
        with self.lock:
            row = self._row(e1)
        return (row["client"] or "") if row is not None else ""

    def quel_bac(self, e1: str) -> dict:
        """« Commande 458298 → bac B23 », 8 s on the tablet and the laptop, the open parcel untouched."""
        with self.lock:
            row = self._row(e1)
            if row is None or row["lot"] != self._lot():
                self._flasher(f"Commande {e1} : pas dans les bacs du jour", 8.0)
            else:
                etat = (" (déjà emballée)" if row["e7"] else
                        " (ne part pas aujourd'hui)" if row["e10"] and row["e10_jour"] == self._jour() else "")
                self._flasher(f"Commande {e1} → bac {row['e4']}{etat}", 8.0, info=True)
            return self._change()

    def reimprimer(self) -> dict:
        """The tablet's "Réimprimer": the label jammed, or the printer was off at the scan."""
        with self.lock:
            row = self._ouverte()
        if row is None or self.etiquette is None:
            return self.etat()
        return self._imprimer_etiquette(row["e1"], row["e4"], row["e2"])

    def _imprimer_etiquette(self, e1: str, e4: str, e2: str) -> dict:
        """Called outside the lock: the shop may take its 4 s to answer. Never raises, since a
        dead shop or printer must not stop a packer who still has the label in the bin. Same
        rules as the old bench (service.py _print_carrier_label): a failed fetch prints the
        marked placeholder with the reason on the paper, never nothing, and the tablet says
        which of the two came out."""
        kind, raison = "carrier", None
        try:
            z = self.etiquette(e1)
        except Exception as e:                          # noqa: BLE001
            kind, raison = "placeholder", f"{type(e).__name__}: {e}"
            z = zpl.build_carrier_placeholder(e1, e4, e2, raison)
        try:
            self.imprimer(z)
        except Exception as e:                          # noqa: BLE001
            kind, raison = "none", f"imprimante : {e}"
        with self.lock:
            if self.cur == e1:
                self.label = {"kind": kind, "raison": raison}
            return self._change()

    def _verifier_sav(self, e1: str, avant: str, lignes: str = "[]") -> None:
        """Jay's lines in the shop's note NOW that the export did not carry: a red band on the
        tablet, and the bag count follows them. Never raises: a shop that does not answer
        leaves the parcel as the export made it."""
        try:
            maintenant = self.note_site(e1)
        except Exception:                               # noqa: BLE001
            return
        cle = lambda l: (l[0], l[1], l[2], button.product_key(l[3]))   # noqa: E731
        deja = Counter(cle(l) for l in button.sav_lines(avant))
        nouvelles = []
        for l in button.sav_lines(maintenant):
            if deja[cle(l)] > 0:
                deja[cle(l)] -= 1
            else:
                nouvelles.append(l)
        if not nouvelles:
            return
        # the packer counts everything in the bin, a box as one and a grinder as one (attendu):
        # what is added counts, what is removed counts only if the order really has it
        present = Counter(button.product_key(n) for n, _, _ in json.loads(lignes))
        delta = 0
        for verbe, n, _, nom, _ in nouvelles:
            if verbe == "ajouter":
                delta += n
            else:
                pris = min(n, present[button.product_key(nom)])
                present[button.product_key(nom)] -= pris
                delta -= pris
        with self.lock:
            if self.cur == e1:
                self.sav = {"lignes": [l[4] for l in nouvelles], "delta": delta}
                self._change()

    def _attendu(self, row) -> int | None:
        """Bags to count in the bin: the export's, plus what Jay changed after it."""
        if row["attendu"] is None:
            return None
        return row["attendu"] + (self.sav["delta"] if self.sav and self.cur == row["e1"] else 0)

    def _autre_bac(self, code: str) -> dict | None:
        """One parcel at a time: with a parcel open, its own bin changes nothing and any
        other bin is refused for 3 s. None when no parcel is open."""
        ouverte = self._ouverte()
        if self.mode != "ouverte" or ouverte is None:
            return None
        if ouverte["e4"] == code:
            if self.bascule is None:
                return self.etat()
            self.bascule = None        # his own bin again: he stays, the question goes
            return self._change()
        if self._connu(code):          # a real bin: ask rather than refuse (Saad, 2026-09-26)
            self.bascule = code
        else:
            self._flasher("Terminez le colis en cours")
        return self._change()

    def _fermer(self) -> None:
        self.mode, self.cur, self.label, self.compte, self.bascule = "scan", None, None, None, None

    def quitter(self) -> dict:
        """"Retour au scan": the open parcel closes and nothing is recorded. Its ticks and photo
        are in the database, so scanning its bin again picks it up where it was."""
        with self.lock:
            if self.mode in ("ouverte", "correction"):
                self._fermer()
            return self._change()

    def basculer(self, oui: bool) -> dict:
        """The answer to "Passer au bac X ?". Yes: this parcel is left as it is, X opens."""
        with self.lock:
            code, self.bascule = self.bascule, None
            if not (oui and code and self.mode == "ouverte"):
                return self._change()
            self._fermer()
        return self.scan(code)          # outside the lock: scan takes it, and may print

    def _choisir(self, code: str, alt: str) -> str:
        """A scanner in its factory US layout on a French AZERTY PC types "Qà&" for A01 (the
        local, 2026-09-15). The page also sends the keys as the scanner meant them: keep
        whichever one is a bin, the typed text first."""
        if alt and alt != code and not self._connu(code) and self._connu(alt):
            return alt
        return code

    def _lot(self) -> int:
        """The day, as one number. The team exports only the orders that are new since the last
        run (Lukas, 2026-09-18) and moves the starting bin, so a reading is never the whole day:
        an order stays scannable until it is finished, the day turns or a later paste takes its
        bin (_remplacer, lot 0), not merely until the next export.
        Yesterday's orders carry yesterday's day and drop out by themselves."""
        return datetime.fromtimestamp(self.now()).toordinal()

    def _connu(self, code: str) -> bool:
        return self.conn.execute("SELECT 1 FROM poste_commandes WHERE e4=? AND lot=?",
                                 (code, self._lot())).fetchone() is not None

    def compter(self, n: int) -> dict:
        """"Nombre de produit ?" (Lukas, 2026-09-24), asked LAST (Saad, 2026-09-26): once every
        line is ticked, the packer counts the bags in the bin, a box being one and a gift one.
        Wrong: recount. Wrong twice: the photo is allowed anyway with the gap in red, since a
        bag is then really missing or extra and Catherine sees it on the photo."""
        with self.lock:
            row = self._ouverte()
            if (row is None or self.mode != "ouverte" or self._compte_fait(row)
                    or not all(json.loads(row["coches"]))):
                return self.etat()
            self.compte["essais"] += 1
            if n == self._attendu(row):
                self.compte["fait"] = True
            elif self.compte["essais"] >= 2:
                self.compte.update(fait=True, ecart={"compte": n, "attendu": self._attendu(row)})
            else:
                self._flasher(f"{n} ne correspond pas : recomptez les produits du bac")
            return self._change()

    def _compte_fait(self, row) -> bool:
        # an order read before this version has no count: it goes straight to the list
        return row["attendu"] is None or not self.compte or self.compte["fait"]

    def coche(self, i: int) -> dict:
        with self.lock:
            row = self._ouverte()
            if row is None or self.mode != "ouverte":
                return self.etat()   # in correction the list is read-only, as in the mockup
            coches = json.loads(row["coches"])
            if not 0 <= i < len(coches):
                raise StationError(f"Ligne {i} inconnue")
            coches[i] = not coches[i]                  # a second touch unticks
            # every write commits or rolls back on its own (2026-10-07): a write that failed left the
            # connection inside its transaction, and every later one failed until a restart
            with self.conn:
                self.conn.execute("UPDATE poste_commandes SET coches=? WHERE e1=?",
                                  (json.dumps(coches), row["e1"]))
            return self._change()

    def camera(self, b: dict) -> dict | None:
        """What the laptop camera read on the bench (qrcam.bilan of one frame). Bags seen add up
        over the frames, so one the packer covers later still counts. Every bag of the open
        order seen, and its labels agree with the order's line count: all lines ticked and the
        count done, the packer goes straight to the photo. Returns the state only when something
        changed: the laptop sends several frames a second and the tablet must not flicker."""
        with self.lock:
            row = self._ouverte()
            if row is None or self.mode != "ouverte" or all(json.loads(row["coches"])):
                return None
            e1, n = row["e1"].upper(), len(json.loads(row["lignes"]))
            if self.qr is None or self.qr["e1"] != e1:
                self.qr = {"e1": e1, "vus": set(), "autres": set(), "total": None}
            q, avant = self.qr, (len(self.qr["vus"]), len(self.qr["autres"]))
            mien = b["commandes"].get(e1)
            if mien:
                q["vus"] |= set(mien["vus"])
                q["total"] = mien["n"]
            for autre in sorted(set(b["commandes"]) - {e1} - q["autres"]):
                q["autres"].add(autre)
                self._flasher(f"Sachet de la commande {autre} : il n'est pas de ce colis !")
            if (len(q["vus"]), len(q["autres"])) == avant:
                return None
            if q["total"] is not None and q["total"] != n:
                self._flasher(f"Les étiquettes disent {q['total']} sachets, la commande en a {n} :"
                              " vérifiez à la main")
            elif q["vus"] >= set(range(1, n + 1)):
                with self.conn:
                    self.conn.execute("UPDATE poste_commandes SET coches=? WHERE e1=?",
                                      (json.dumps([True] * n), row["e1"]))
                if self.compte is not None:
                    self.compte.update(fait=True, ecart=None)
            return self._change()

    def pedale(self, jpeg: bytes, apercu: bytes | None = None, etiquette: bytes | None = None,
               etiquette_apercu: bytes | None = None, etiquette_manque: bool | str = False,
               suite_etiquette: bool = False) -> dict:
        """`apercu` is the laptop's light copy (~300 KB) of the same still, for the screens.
        `etiquette` is the second camera's still of the shipping label, taken by the same press
        (2026-10-04), kept beside the parcel photo for Catherine. A bad label still never costs
        the parcel photo: it is said, and the pedal can be pressed again."""
        with self.lock:
            row = self._ouverte()
            if row is None or self.mode not in ("ouverte", "vert", "correction"):
                return self.etat()
            if not all(json.loads(row["coches"])):
                self._flasher("Validez les produits de la commande d'abord !")
                return self._change()
            if self.mode == "ouverte" and not self._compte_fait(row):
                self._flasher("Comptez les produits du bac d'abord !")
                return self._change()
            if jpeg[:3] != b"\xff\xd8\xff":
                raise StationError("Ce n'est pas une photo JPEG : la caméra tourne-t-elle ?")
            if len(jpeg) > MAX_PHOTO:
                raise StationError("Photo trop lourde")
            n = max(self.conn.execute("SELECT COUNT(*) FROM poste_photos WHERE e1=? AND de IS NULL",
                                      (row["e1"],)).fetchone()[0],
                    (self.conn.execute("SELECT n FROM poste_numeros WHERE e1=?", (row["e1"],)).fetchone() or [0])[0]) + 1
            base = f"{re.sub(r'[^A-Za-z0-9_-]', '', row['e1'])}_{n}"
            fichier = base + ".jpg"
            # the files first, then every row in one transaction (2026-10-07): a file that could not
            # be written (disk full, a JPEG held by the antivirus) left the INSERT's write lock open,
            # the journal's next UPDATE waited on it, failed, and its thread died until a restart
            self.photos.mkdir(parents=True, exist_ok=True)
            (self.photos / fichier).write_bytes(jpeg)
            if apercu and apercu[:3] == b"\xff\xd8\xff" and len(apercu) <= MAX_PHOTO:
                (self.photos / _apercu(fichier)).write_bytes(apercu)   # a bad copy never costs the photo
            else:   # a failed press reuses n: its copy was shown and sent to Drive for this one (2026-10-07)
                (self.photos / _apercu(fichier)).unlink(missing_ok=True)
            f2 = None
            if etiquette is not None:
                if etiquette[:3] == b"\xff\xd8\xff" and len(etiquette) <= MAX_PHOTO:
                    f2 = base + "_etiquette.jpg"
                    (self.photos / f2).write_bytes(etiquette)
                    if (etiquette_apercu and etiquette_apercu[:3] == b"\xff\xd8\xff"
                            and len(etiquette_apercu) <= MAX_PHOTO):
                        (self.photos / _apercu(f2)).write_bytes(etiquette_apercu)
                    else:
                        (self.photos / _apercu(f2)).unlink(missing_ok=True)
                else:
                    etiquette_manque = "illisible"
            with self.conn:   # committed together, or rolled back together
                self.conn.execute("INSERT OR REPLACE INTO poste_numeros (e1, n) VALUES (?, ?)", (row["e1"], n))
                cur = self.conn.execute("INSERT INTO poste_photos (e1, fichier, prise) VALUES (?, ?, ?)",
                                        (row["e1"], fichier, self._heure()))
                if f2 is not None:
                    self.conn.execute("INSERT INTO poste_photos (e1, fichier, prise, de) VALUES (?, ?, ?, ?)",
                                      (row["e1"], f2, self._heure(), cur.lastrowid))
                if etiquette_manque:   # said on the tablet (the push), and Catherine gets an empty frame
                    self._sans_etiquette(cur.lastrowid, etiquette_manque)
                elif suite_etiquette and etiquette is None:   # the label still is the next press (2026-10-05)
                    self.conn.execute("UPDATE poste_photos SET sans_etiquette=2 WHERE id=?", (cur.lastrowid,))
            if self.mode != "correction":
                self.mode = "ouverte"  # on the green screen the pedal reopens the photo screen
            return self._change()

    def _sans_etiquette(self, photo_id: int, raison) -> None:
        self.conn.execute("UPDATE poste_photos SET sans_etiquette=1 WHERE id=?", (photo_id,))
        quoi = {"NotReadableError": "caméra 2 occupée ou port USB saturé : branchez-la sur un autre port du portable",
                "OverconstrainedError": "caméra 2 débranchée : branchez-la",
                "NotAllowedError": "caméra 2 refusée par Chrome"}.get(str(raison), "vérifiez la caméra 2")
        self._flasher(f"Pas de photo de l'étiquette ({quoi}), puis appuyez de nouveau sur la pédale")

    def pedale_etiquette(self, jpeg: bytes, apercu: bytes | None = None, manque: str = "") -> dict:
        """The second press (Saad, 2026-10-05): two cameras streaming at once did not fit on the
        laptop, so the label camera has its own press, right after the parcel photo. Its still joins
        the parcel's last photo; `manque` = the camera gave nothing (said, and « Valider » allowed)."""
        with self.lock:
            row = self._ouverte()
            if row is None or self.mode not in ("ouverte", "vert", "correction"):
                return self.etat()
            photo = self._photo(row["e1"])
            if photo is None:
                self._flasher("Prenez d'abord la photo du colis (pédale)")
                return self._change()
            if manque:
                with self.conn:
                    self._sans_etiquette(photo["id"], manque)
            else:
                if jpeg[:3] != b"\xff\xd8\xff" or len(jpeg) > MAX_PHOTO:
                    raise StationError("Photo de l'étiquette illisible : appuyez de nouveau sur la pédale")
                k = self.conn.execute("SELECT COUNT(*) FROM poste_photos WHERE de=?", (photo["id"],)).fetchone()[0]
                f2 = photo["fichier"][:-4] + "_etiquette" + (f"{k + 1}" if k else "") + ".jpg"   # a retake: a new name
                (self.photos / f2).write_bytes(jpeg)
                if apercu and apercu[:3] == b"\xff\xd8\xff" and len(apercu) <= MAX_PHOTO:
                    (self.photos / _apercu(f2)).write_bytes(apercu)
                else:   # a failed press reuses the name (2026-10-07, see pedale)
                    (self.photos / _apercu(f2)).unlink(missing_ok=True)
                with self.conn:   # the files first, then both rows together (2026-10-07, see pedale)
                    self.conn.execute("INSERT INTO poste_photos (e1, fichier, prise, de) VALUES (?, ?, ?, ?)",
                                      (row["e1"], f2, self._heure(), photo["id"]))
                    self.conn.execute("UPDATE poste_photos SET sans_etiquette=NULL WHERE id=?", (photo["id"],))
            if self.mode != "correction":
                self.mode = "ouverte"
            return self._change()

    def valider(self) -> dict:
        with self.lock:
            row = self._ouverte()
            photo = self._photo(row["e1"]) if row is not None else None
            if (row is None or self.mode not in ("ouverte", "correction") or photo is None
                    or not all(json.loads(row["coches"]))):
                return self.etat()
            if photo["sans_etiquette"] == 2:   # Catherine gets both photos, or a label camera said broken
                self._flasher("Appuyez encore sur la pédale : il manque la photo de l'étiquette")
                return self._change()
            correction = self.mode == "correction"
            # "Corrigé" and the front of Catherine's queue only for a parcel she sent back; a
            # packer's own retake just goes back into her queue with its new photo
            renvoye = 1 if correction and row["e8"] == ERREUR else 0
            with self.conn:
                self.conn.execute("UPDATE poste_photos SET validee = (id = ?) WHERE e1=?",
                                  (photo["id"], row["e1"]))
                self.conn.execute(
                    "UPDATE poste_commandes SET e7 = COALESCE(e7, ?), e8 = NULL, e8_a = NULL,"
                    " file_t = ?, prio = ?, corrige = ? WHERE e1=?",
                    (self._heure(), self._heure(), renvoye, renvoye, row["e1"]))
            self._journal(self._row(row["e1"]), EXPEDIE, photo["fichier"])
            if correction:                 # the bin is already freed: back to scanning
                self.mode, self.cur = "scan", None
            else:
                self.mode = "vert"
            return self._change()

    def ne_part_pas(self, raison: str) -> dict:
        if raison not in RAISONS:
            raise StationError(f"Raison inconnue : {raison}")
        with self.lock:
            row = self._ouverte()
            if row is None or self.mode != "ouverte" or row["e7"]:
                return self.etat()
            with self.conn:
                self.conn.execute("UPDATE poste_commandes SET e10=?, e10_jour=? WHERE e1=?",
                                  (raison, self._jour(), row["e1"]))
            self._journal(row, NEPART, raison=raison)
            self.mode, self.cur = "scan", None
            return self._change()

    def termines(self) -> list[dict]:
        """Today's finished parcels, newest first: what « Test du poste » offers to delete."""
        with self.lock:
            return [{"e1": r["e1"], "e4": r["e4"], "e2": r["e2"], "e7": r["e7"], "e8": r["e8"]}
                    for r in self.conn.execute(
                        "SELECT * FROM poste_commandes WHERE lot=? AND e7 IS NOT NULL ORDER BY e7 DESC",
                        (self._lot(),))]

    def supprimer(self, e1: str) -> dict:
        """A test parcel off the bench: its row, its photos (files too), its journal rows not yet
        sent. Still in the sheet's paste, it comes back at the next reading as an order to pack.
        A row already sent stays in the journal sheet: that one is deleted by hand."""
        with self.lock:
            row = self._row(e1)
            if row is None:
                return {"ok": False, "probleme": f"Colis {e1} inconnu sur ce poste."}
            if self.cur == e1:
                self.mode, self.cur, self.label, self.compte, self.qr, self.bascule = "scan", None, None, None, None, None
            for (f,) in self.conn.execute("SELECT fichier FROM poste_photos WHERE e1=?", (e1,)).fetchall():
                for nom in (f, _apercu(f)):
                    (self.photos / nom).unlink(missing_ok=True)
            envoye = False
            with self.conn:
                self.conn.execute("DELETE FROM poste_photos WHERE e1=?", (e1,))
                self.conn.execute("DELETE FROM poste_commandes WHERE e1=?", (e1,))
                try:   # the journal's table exists only once the journal was switched on
                    envoye = self.conn.execute("SELECT 1 FROM poste_journal WHERE ref IN (?, ?) AND envoye IS NOT NULL",
                                               (f"{e1}-expedie", f"{e1}-nepart")).fetchone() is not None
                    self.conn.execute("DELETE FROM poste_journal WHERE ref IN (?, ?) AND envoye IS NULL",
                                      (f"{e1}-expedie", f"{e1}-nepart"))
                except sqlite3.OperationalError:
                    pass
            self._change()
            return {"ok": True, "e1": e1, "journal_envoye": envoye}

    # -- le contrôle des colis (Catherine, son ordinateur) ----------------------------
    # html/controle-des-colis-checklist-7.html. A parcel reaches her when the packer validates
    # it, and she answers one question at a time. Its bin is shown too (Lukas, 2026-10-05).

    def _file(self):
        """Her queue: finished, not yet answered. Corrected parcels first, then oldest."""
        return self.conn.execute(
            "SELECT * FROM poste_commandes WHERE lot=? AND e7 IS NOT NULL AND e8 IS NULL"
            " ORDER BY prio DESC, file_t, e7", (self._lot(),)).fetchall()

    def _tete(self):
        f = self._file()
        return f[0] if f else None

    def _ctrl_suivant(self, row) -> None:
        """The checklist starts again whenever the parcel at the head changes."""
        e1 = row["e1"] if row is not None else None
        if self.ctrl["e1"] != e1:
            self.ctrl = {"e1": e1, "etape": 0, "erreur": False, "sel": [], "note": ""}

    def controle_etat(self) -> dict:
        with self.lock:
            file = self._file()
            row = file[0] if file else None
            self._ctrl_suivant(row)
            colis = None
            if row is not None:
                photo = self._photo_validee(row["e1"])
                colis = {"e1": row["e1"], "e2": row["e2"], "e4": row["e4"], "corrige": bool(row["corrige"]),
                         **self._photos(photo),   # light copies; the originals for her zoom
                         "lignes": [{"nom": n, "var": v, "cadeau": g}
                                    for n, v, g in json.loads(row["lignes"])],
                         "etapes": _etapes(row)}
            erreurs = [{"e1": r["e1"], "e2": r["e2"], "e4": r["e4"], "e9": r["e9"], "corrige": bool(r["corrige"])}
                       for r in self.conn.execute(
                           "SELECT * FROM poste_commandes WHERE lot=? AND e8='Erreur' ORDER BY e8_a",
                           (self._lot(),))]
            faits = [{"h": r["e8_a"], "e1": r["e1"], "e2": r["e2"], "e4": r["e4"], "r": r["e8"],
                      "note": (r["e9"] or "") if r["e8"] == ERREUR else ""}
                     for r in self.conn.execute(
                         "SELECT * FROM poste_commandes WHERE lot=? AND e8 IS NOT NULL"
                         " ORDER BY e8_a DESC", (self._lot(),))]
            # the next parcel's photo, loaded by her page before she gets there
            nxt = self._photos(self._photo_validee(file[1]["e1"])) if len(file) > 1 else {}
            return {"attente": len(file), "colis": colis, "suivante": nxt.get("photo"),
                    "suivante_etiquette": nxt.get("photo_etiquette"), "etape": self.ctrl["etape"],
                    "erreur": self.ctrl["erreur"], "sel": list(self.ctrl["sel"]),
                    "note": self.ctrl["note"], "en_erreur": erreurs, "journal": faits}

    def ctrl_cocher(self) -> dict:
        """One step answered yes. Past the last one she gets the recap and the last word."""
        with self.lock:
            row = self._tete()
            self._ctrl_suivant(row)
            if row is None or self.ctrl["erreur"]:
                return self.controle_etat()
            self.ctrl["etape"] = min(self.ctrl["etape"] + 1, len(_etapes(row)))
            return self._change_ctrl()

    def ctrl_erreur(self, ouvrir: bool = True) -> dict:
        """The red panel: which products, and a note. Closing it keeps the checklist where
        it was, so answering "no" by mistake costs nothing."""
        with self.lock:
            row = self._tete()
            self._ctrl_suivant(row)
            if row is None:
                return self.controle_etat()
            etapes, i = _etapes(row), self.ctrl["etape"]
            self.ctrl["erreur"] = bool(ouvrir)
            self.ctrl["note"] = ""
            # stopped on a product: that product is pre-picked, as in the mockup
            self.ctrl["sel"] = [i - 3] if ouvrir and 3 <= i < len(etapes) else []
            return self._change_ctrl()

    def ctrl_choisir(self, i: int) -> dict:
        with self.lock:
            row = self._tete()
            self._ctrl_suivant(row)
            if row is None or not self.ctrl["erreur"]:
                return self.controle_etat()
            if not 0 <= i < len(json.loads(row["lignes"])):
                raise StationError(f"Produit {i} inconnu")
            sel = self.ctrl["sel"]
            sel.remove(i) if i in sel else sel.append(i)
            return self._change_ctrl()

    def ctrl_note(self, note: str) -> dict:
        with self.lock:
            self._ctrl_suivant(self._tete())
            self.ctrl["note"] = note[:300]
            return self._change_ctrl()

    def ctrl_repondre(self, verdict: str) -> dict:
        """"OK" closes the parcel. "Erreur" writes the note and puts the red band on the
        packer's tablet. Either way the next parcel comes up."""
        if verdict not in (OK, ERREUR):
            raise StationError(f"Verdict inconnu : {verdict}")
        with self.lock:
            row = self._tete()
            self._ctrl_suivant(row)
            if row is None:
                return self.controle_etat()
            # « Erreur » only from her red panel, « Valider » only at the recap, both for this head:
            # the head changing under a click in flight (a test parcel deleted) resets ctrl
            if (verdict == ERREUR and not self.ctrl["erreur"]) or (verdict == OK and self.ctrl["etape"] < len(_etapes(row))):
                return self.controle_etat()
            note = _note_erreur(row, self.ctrl) if verdict == ERREUR else None
            if verdict == ERREUR and not note:
                self._flasher("Dites ce qui ne va pas")
                return self._change_ctrl()
            # an OK keeps the last error note: the 18h recap lists the parcels corrected today
            with self.conn:
                self.conn.execute(
                    "UPDATE poste_commandes SET e8=?, e9=COALESCE(?, e9), e8_a=?, corrige=? WHERE e1=?",
                    (verdict, note, self._heure(), 0, row["e1"]))
            self._journal(self._row(row["e1"]), EXPEDIE, self._nom_photo(row["e1"]))
            self.ctrl = dict(CTRL_VIDE)
            return self._change_ctrl()

    def corriger(self, e1: str) -> dict:
        """The packer touches the red band. The parcel reopens for a new photo only: its bin
        was freed when it was validated, so the bags are wherever he put them."""
        with self.lock:
            if self.mode in ("ouverte", "correction"):
                self._flasher("Terminez le colis en cours")
                return self._change()
            row = self._row(e1)
            if row is None or row["e8"] != ERREUR:
                return self.etat()
            self.mode, self.cur, self.label = "correction", e1, None
            return self._change()

    def _photo_validee(self, e1: str):
        return self.conn.execute(
            "SELECT * FROM poste_photos WHERE e1=? AND validee=1 AND de IS NULL ORDER BY id DESC LIMIT 1",
            (e1,)).fetchone()

    def _etiquette_de(self, photo):
        """The shipping-label still taken by the same press as this parcel photo, or None."""
        if photo is None:
            return None
        return self.conn.execute("SELECT * FROM poste_photos WHERE de=? ORDER BY id DESC LIMIT 1",
                                 (photo["id"],)).fetchone()

    def _photos(self, photo) -> dict:
        """The screens' four links for one press: parcel and label, light copy and original."""
        etq = self._etiquette_de(photo)
        return {"photo": self._url(photo),
                "photo_hd": f"/photos/{photo['fichier']}" if photo else None,
                "photo_etiquette": self._url(etq),
                "photo_etiquette_hd": f"/photos/{etq['fichier']}" if etq else None,
                "etiquette_manque": bool(photo is not None and etq is None and photo["sans_etiquette"] == 1),
                "etiquette_attendue": bool(photo is not None and etq is None and photo["sans_etiquette"] == 2)}

    def _nom_photo(self, e1: str) -> str | None:
        p = self._photo_validee(e1)
        return p["fichier"] if p else None

    def _change_ctrl(self) -> dict:
        """Her own screen gets the answer it just asked for; the push is for the tablet,
        whose red bands change the moment she sends an error."""
        self.publish(self.etat())
        return self.controle_etat()

    # -- what both screens draw -------------------------------------------------------

    def etat(self) -> dict:
        with self.lock:
            row = self._ouverte()
            commande = None
            if row is not None:
                photo = self._photo(row["e1"])
                commande = {
                    "e1": row["e1"], "e2": row["e2"], "e4": row["e4"],
                    "lignes": [{"nom": n, "var": v, "cadeau": g}
                               for n, v, g in json.loads(row["lignes"])],
                    "coches": json.loads(row["coches"]),
                    **self._photos(photo),   # parcel and label: light copies, originals for the zoom
                    # the order's note as the export carried it (Saad, 2026-10-04): shown when there is one
                    "note": (row["note_export"] or "").strip() or None,
                    "termine": row["e7"] is not None,
                    "correction": self.mode == "correction",
                    "e9": row["e9"] if self.mode == "correction" else None,
                    "etiquette": self.label,
                    "sav": self.sav if self.cur == row["e1"] else None,
                    # a correction reopens a parcel already counted: no question then
                    "camera": ({"vus": sorted(self.qr["vus"]), "n": len(json.loads(row["lignes"]))}
                               if self.qr and self.qr["e1"] == row["e1"].upper() and self.qr["vus"]
                               else None),
                    "compte": {"fait": self.mode != "ouverte" or self._compte_fait(row),
                               "ecart": (self.compte or {}).get("ecart")},
                }
            reste = self.flash[1] - self.now() if self.flash else 0
            # the red bands: what Catherine sent back, waiting for the packer to touch one; the bin
            # first, the team works by bin (Lukas, 2026-10-05: "which bin, which order, what problem")
            bandes = [{"e1": r["e1"], "e4": r["e4"], "client": r["client"] or "", "e9": r["e9"]}
                      for r in self.conn.execute(
                "SELECT e1, e4, client, e9 FROM poste_commandes WHERE lot=? AND e8=? ORDER BY e8_a",
                (self._lot(), ERREUR))]
            return {"mode": self.mode if row is not None else "scan",
                    "bandes": bandes,
                    "flash": {"texte": self.flash[0], "ms": int(reste * 1000), "info": self.flash[2]} if reste > 0 else None,
                    "commande": commande, "compteur": self._compteur(),
                    "bascule": self.bascule if self.mode == "ouverte" and row is not None else None,
                    "chargement": dict(self.chargement),
                    "journal": self.journal.statut() if self.journal else None}

    def _compteur(self) -> dict:
        par = {t: {"fait": 0, "total": 0} for t in TRANSPORTEURS}
        fait = total = 0
        for r in self.conn.execute("SELECT e2, e7, e10, e10_jour FROM poste_commandes WHERE lot=?",
                                   (self._lot(),)):
            if r["e10"] and r["e10_jour"] == self._jour() and not r["e7"]:
                continue               # leaves today's count, as the mockup does
            done = r["e7"] is not None
            t = par.setdefault(r["e2"], {"fait": 0, "total": 0})
            t["total"] += 1
            t["fait"] += done
            total += 1
            fait += done
        return {"fait": fait, "total": total, "transporteurs": par}

    # -- plumbing ---------------------------------------------------------------------

    def _change(self) -> dict:
        etat = self.etat()
        self.publish(etat)
        return etat

    def _flasher(self, texte: str, duree: float = FLASH_S, info: bool = False) -> None:
        self.flash = (texte, self.now() + duree, info)

    def _row(self, e1: str):
        return self.conn.execute("SELECT * FROM poste_commandes WHERE e1=?", (e1,)).fetchone()

    def _ouverte(self):
        return self._row(self.cur) if self.cur else None

    def _photo(self, e1: str):
        return self.conn.execute("SELECT * FROM poste_photos WHERE e1=? AND de IS NULL ORDER BY id DESC LIMIT 1",
                                 (e1,)).fetchone()

    def _url(self, photo) -> str | None:
        """The screens get the light copy: the tablet was pulling the 3-12 MB original over Wi-Fi
        at every pedal press (Saad, 2026-09-26). The original stays on disk for the control's
        zoom and the journal. A photo taken before the copies existed shows as it is."""
        if photo is None:
            return None
        a = _apercu(photo["fichier"])
        return f"/photos/{a if (self.photos / a).exists() else photo['fichier']}"

    def _fini_par_bac(self, code: str):
        """The parcel packed last today from this bin, for a retake of its photo."""
        return self.conn.execute(
            "SELECT * FROM poste_commandes WHERE e4=? AND lot=? AND e7 IS NOT NULL"
            " ORDER BY e7 DESC LIMIT 1", (code, self._lot())).fetchone()

    def _par_bac(self, code: str):
        # ponytail: the oldest unfinished parcel wins, so a bin freed this morning and given to
        # a new order this afternoon opens the new one, the morning's being finished.
        for row in self.conn.execute("SELECT * FROM poste_commandes WHERE e4=? AND lot=?",
                                     (code, self._lot())):
            if row["e7"] is None and not (row["e10"] and row["e10_jour"] == self._jour()):
                return row
        return None

    def _journal(self, row, statut: str, photo: str | None = None, raison: str = "") -> None:
        if self.journal is None:
            return
        n = self.conn.execute("SELECT COUNT(*) FROM poste_photos WHERE e1=? AND de IS NULL",
                              (row["e1"],)).fetchone()[0]
        # the label still of the same press as the parcel photo sent (second camera, 2026-10-05)
        p = self.conn.execute("SELECT * FROM poste_photos WHERE e1=? AND fichier=?",
                              (row["e1"], photo)).fetchone() if photo else None
        etq = self._etiquette_de(p)
        self.journal.noter(ligne_journal(row, statut, datetime.fromtimestamp(self.now()), n, photo, raison,
                                         etq["fichier"] if etq else None,
                                         bool(p is not None and etq is None and p["sans_etiquette"] == 1)))

    def _jour(self) -> str:
        return datetime.fromtimestamp(self.now()).strftime("%Y-%m-%d")

    def _heure(self) -> str:
        return datetime.fromtimestamp(self.now()).strftime("%Y-%m-%d %H:%M:%S")
