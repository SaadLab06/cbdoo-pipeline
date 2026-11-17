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

import contextlib
import html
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

from . import douchette, qrcam, zpl
from .journal import A_LA_MAIN, EXPEDIE, NEPART, charge as ligne_journal
from .renvois import est_renvoi
from .service import StationError

try:                  # bundled into cbdoo-station.exe (cbdoo-station.spec)
    import button
except ImportError:   # a checkout: the label button sits next to software/
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "label_button"))
    import button

TRANSPORTEURS = ["Colissimo", "Chronopost", "GLS"]
RAISONS = ["Produit manquant", "Autre", A_LA_MAIN]   # A_LA_MAIN: it left, outside the station
OK, ERREUR = "OK", "Erreur"
CTRL_VIDE = {"e1": None, "photo": None, "etape": 0, "erreur": False, "sel": [], "note": ""}
FLASH_S = 3.0
RECHARGE_S = 10.0      # an unknown bin re-reads the sheet at most this often
RELIRE_S = 30.0        # and read again this often anyway (suivre): ~6 Sheets calls a minute of 60
NOTES_S = 60.0         # the shop's notes of the day's lot, one batched call this often (suivre_notes)
# a renvoi's carrier label is the PDF Jay puts on it in the CRM (api._etiquette_renvoi, 2026-11-17)
RENVOI_SANS_PDF = "{e1} est un renvoi : son étiquette transporteur n'est pas encore dans le CRM (Jay la dépose sur le renvoi)"
IMPRIME_S = 60.0       # one sticker of a bag Jay added per tap, and none for this long after it is out (imprimer_sav)
EN_ROUTE = float("inf")   # _imprimes: a sticker still on its way, any second tap refused until it is out
LECTURE_S = 3.0          # the tablet's « la caméra lit… »: said again this often while frames come (Lukas, 2026-11-13)
CAMERA_STABLE_S = 2.0     # every bag seen: this long with nothing wrong before the camera closes the count
MAX_PHOTO = 30_000_000   # a full 4K still, uncompressed by us (poste.html cliche): ~3-12 MB
VEILLE_S = 600.0       # Catherine's page silent this long while parcels wait for her: said on the bench
# the bench window reports its cameras every 30 s (guards, 2026-11-16): this long with none, the status bar says
# « inconnue » rather than an ok that may be minutes old (the window closed, reloading, paused for the test)
CAM_SILENCE_S = 90.0
CAMERAS = {"cam1": "caméra du colis", "cam2": "caméra de l'étiquette"}   # as the device journal names them
# an earlier day's unfinished work comes into today's lot for this many days (_reporter): Friday's is
# still there on a Tuesday after a long weekend; older work left long ago
REPORT_JOURS = 4


def _duree(s: float) -> str:
    """« 45 s », « 4 min 10 s », « 2 h 05 »: how long, as the device journal says it."""
    s = max(0, int(s))
    if s < 60:
        return f"{s} s"
    if s < 3600:
        return f"{s // 60} min {s % 60} s"
    return f"{s // 3600} h {s % 3600 // 60:02d}"


def _apercu(fichier: str) -> str:
    """453615_1.jpg -> 453615_1.apercu.jpg: the light copy the laptop makes of the same still."""
    return fichier[:-4] + ".apercu.jpg"


def _carte(fichier: str) -> str:
    """453615_1.jpg -> 453615_1.carte.jpg: the bench card's small copy (2026-11-03), made by the station at
    its first request (api.photo_file); the light copy stays for the zoom."""
    return fichier[:-4] + ".carte.jpg"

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
    sans_etiquette INTEGER, -- 1 = the label camera gave no still; 2 = its still is the next pedal press; 3 = no label camera chosen
    note TEXT              -- the note the parcel was packed from at the press (Jay's changes, 2026-10-08)
);
CREATE TABLE IF NOT EXISTS poste_numeros (
    e1 TEXT PRIMARY KEY,   -- the last photo number used for an order: kept when a test parcel is deleted,
    n INTEGER NOT NULL     -- or the repacked order's photos would reuse its names (and its cached pictures)
);
CREATE TABLE IF NOT EXISTS poste_jour (
    jour TEXT PRIMARY KEY, -- « Fin de journée » (Michal, 2026-10-12): one row per day, so tomorrow starts open
    fin TEXT NOT NULL,     -- when the team tapped it
    commandes TEXT NOT NULL  -- JSON: the day's orders then; a new one (a late export) reopens the day
);
"""


COLONNES_CONTROLE = [("e8", "TEXT"), ("e9", "TEXT"), ("e8_a", "TEXT"), ("file_t", "TEXT"),
                     ("prio", "INTEGER NOT NULL DEFAULT 0"),
                     ("corrige", "INTEGER NOT NULL DEFAULT 0"), ("lu", "INTEGER"),
                     ("attendu", "INTEGER"),
                     # Jay's customer note as the export carried it: the first paste that listed the
                     # order, kept against later pastes (see _prendre_note); NULL = not known yet
                     ("note_export", "TEXT"),
                     ("client", "TEXT"),        # the name on the parcel, for Catherine's red band
                     # Jay's changes after the export (2026-10-08): the shop's note as last read
                     # (NULL = never), the ticks of the bags he added, the note the parcel was validated with
                     ("note_site", "TEXT"), ("sav_coches", "TEXT"), ("note_emballe", "TEXT"),
                     # JSON: the names (_nom_ligne) of the lines she picked at her last « Erreur »
                     ("e9_sel", "TEXT"),
                     # JSON [[place, bags], ...]: a box's own label in `lignes` and how many of its bags follow
                     # it (Lukas, 2026-10-13): their heading on the tablet, nothing to tick, never counted
                     ("titres", "TEXT"),
                     # the ⚠ list's text when the team touched « Enlever » (Lukas, 2026-10-20, gone 2026-10-27 for
                     # « Cas réglé »): a line hidden then stays hidden while it reads the same
                     ("bande_cachee", "TEXT"),
                     # the check the TEAM gave instead of Catherine (Michal, 2026-10-26), e8 then OK: an error
                     # closed from its order (regler) or a day she could not check (controler_jour). Said in the
                     # journal's « Contrôle », on her page and in the recap, never passed off as hers
                     ("equipe", "TEXT"),
                     # « Manquant » tapped (Michal, 2026-10-26): the products not ticked then, and the day. The order
                     # stays in its bin and in the day's count until it is validated, the next days too (_reporter)
                     ("manquant", "TEXT"), ("manquant_jour", "TEXT")]

# who gave the OK instead of Catherine (column equipe): recap.py reads the two by their first word
REGLE, MARQUE = "cas réglé par l'équipe", "marqué contrôlé par l'équipe, sans Catherine"


def _ajouter_colonnes(conn: sqlite3.Connection) -> None:
    """CREATE TABLE IF NOT EXISTS leaves an existing table alone, so the control station's
    columns (and `lu`) are added here. Runs every start-up, does nothing once they are there."""
    a = {r["name"] for r in conn.execute("PRAGMA table_info(poste_commandes)")}
    for nom, decl in COLONNES_CONTROLE:
        if nom not in a:
            conn.execute(f"ALTER TABLE poste_commandes ADD COLUMN {nom} {decl}")
    photos = {r["name"] for r in conn.execute("PRAGMA table_info(poste_photos)")}
    # the second camera, 2026-10-04; the note a photo was taken under, 2026-10-08
    for nom, decl in (("de", "INTEGER"), ("sans_etiquette", "INTEGER"), ("note", "TEXT")):
        if nom not in photos:
            conn.execute(f"ALTER TABLE poste_photos ADD COLUMN {nom} {decl}")
    conn.commit()
    # etat() runs on every push, tap and 15 s look of the tablet, and it read the whole history each time
    # (2026-11-03: 18 ms with 30 days of parcels, 60 ms with 90; 2.5 and 8 ms with these). After the columns:
    # `de` is one of them. Partial on `de`: a plain index made the planner walk every parcel photo for `de IS NULL`
    conn.executescript("""
        CREATE INDEX IF NOT EXISTS ix_poste_commandes_lot ON poste_commandes(lot);
        CREATE INDEX IF NOT EXISTS ix_poste_commandes_bac ON poste_commandes(e4, lot);
        CREATE INDEX IF NOT EXISTS ix_poste_photos_e1 ON poste_photos(e1, de);
        CREATE INDEX IF NOT EXISTS ix_poste_photos_de ON poste_photos(de) WHERE de IS NOT NULL;
        CREATE INDEX IF NOT EXISTS ix_poste_photos_prise ON poste_photos(prise);
    """)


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


def _cle_bac(e4: str) -> tuple:
    """A bin as the shelves read: by letter, then by number (A2 before A11). Whatever the sheet's cell
    holds, a line break too, it sorts (re.S): this runs in every push (« À garder »)."""
    m = re.fullmatch(r"([A-Za-z]*)(\d*)(.*)", e4 or "", re.S)
    return m[1].upper(), int(m[2]) if m[2] else -1, m[3]


def _du_jour(r, jour: str) -> bool:
    """In the footer's count of `jour` (the day, a sack): not packed yet, packed that day, or packed again
    that day (a correction, as « À garder » says it). Not one packed on an earlier day: Catherine had not
    answered it, so _reporter carried it into today's lot for her queue and « À garder », and Monday
    9 Nov started at « 5 / 5 » with Saturday's (Lukas). It was counted on its own day (the recap too counts by
    the packing day, but keeps a correction redone today in its first day)."""
    return not r["e7"] or r["e7"][:10] == jour or (r["file_t"] or "")[:10] == jour


def _au_sac(r, jour: str) -> bool:
    """In a carrier's box and its report: today's work (_du_jour), and an earlier day's parcel cleared today (her OK,
    « Cas réglé », « Marquer contrôlés » all write e8_a): it goes into today's sack, so the box says what the sack
    holds (Saad, 2026-11-10). Never in « Aujourd'hui »."""
    return _du_jour(r, jour) or (r["e8"] == OK and (r["e8_a"] or "")[:10] == jour)


def _par_sac(colis: list[dict]) -> list[dict]:
    """[{transporteur, colis}], one per sack: the bench's three carriers in the footer's order, then
    « ? » for any other title (it has no sack), each by bin. Empty sacks are left out."""
    sacs = defaultdict(list)
    for c in colis:
        sacs[c["e2"] if c["e2"] in TRANSPORTEURS else "?"].append(c)
    return [{"transporteur": t, "colis": sorted(sacs[t], key=lambda c: (_cle_bac(c["e4"]), c["e1"]))}
            for t in TRANSPORTEURS + ["?"] if sacs[t]]


def _nom_ligne(l) -> str:
    """A line [name, weight, gift, sav] as Catherine and the journal read it."""
    return _libelle(*l[:3]) + (" (ajouté par Jay)" if l[3:4] == ["ajout"] else "")


# A team gift in the note, as the sheet's KDO tab reads it ("KDO1: ([^;]+)"): "Ajouter KDO1: 2g Lifter USA;"
KDO = re.compile(r"KDO1:\s*([^;\n]+)", re.IGNORECASE)


def _changements(note, cle=button.product_key) -> list[tuple]:
    """A note's lines, each (verb, product, weighed, gift, gift grams, total, n, g, name, text): Jay's
    CRM lines (button.sav_lines) and the team's gifts, which sav_lines leaves to the sheet. `cle` = the
    product's key. A CRM line on a gift ("Retirer 🎁 SMALL BUD OG") is the gift's, not the paid bag's."""
    out = []
    for v, n, g, nom, texte in button.sav_lines(note):
        cadeau = nom.startswith(button.GIFT)
        nom = nom.replace(button.GIFT, "").strip(" -\u2013|") if cadeau else nom
        out.append((v, cle(nom), g is not None, cadeau, None, n * (g or 1), n, g, nom, texte))
    for m in KDO.finditer(button.COMMENT.sub("", str(note or ""))):
        x = m.group(1).strip(" .!?\t\r")
        p = re.fullmatch(r"(\d+(?:[.,]\d+)?)\s*g(?:rammes?)?\.?\s+(.+)", x, re.IGNORECASE)
        g, nom = (float(p[1].replace(",", ".")), p[2]) if p else (None, x)
        out.append(("ajouter", cle(nom), g is not None, True, g, 1, 1, g, nom, f"Cadeau : {x}"))
    return out


def _dire(verbe: str, n: int, g, nom: str) -> str:
    """A change in the CRM's own words: "Ajouter 4 g X", "Retirer 2 × Grinder"."""
    q = f"{g:g} g " if g is not None else f"{n} × " if n > 1 else ""
    return f"{verbe.capitalize()} {q}{nom}"


def sav_de(avant, maintenant, lignes) -> dict:
    """What Jay changed between the note the labels were built from (`avant`, the export's) and the
    shop's note now (`maintenant`; None = not read: nothing), against the parcel's `lignes`:
    {"ajouts": [{nom, var, cadeau, texte, g, cle (product), id}] one per bag, "retraits": {line index: text},
    "lignes": the band's texts, "delta": bags more (or fewer) in the bin}.
    Per (verb, product) by TOTAL grams: the CRM's pencil rewrites the lines already there ("2 × 1 g"
    becomes "2 g"), so only another total is a change. A line gone from the note (the pencil replaces
    it whole) is undone: a cancelled ajouter takes its bag out, a cancelled retirer puts it back. A
    removal takes only the bags the order has (button.bags_to_remove). A gift line new since the
    export is a gift bag more; one the export had is the sheet's, already on the list. A product is the
    parcel's own however the note spells it, brand or not (the pencil writes "WENEED - DRIZZLE IN DAM"
    for "Drizzle In Dam"). An ajouter with no grams is Jay's comment (the CRM never writes one): band only.
    A retirer takes back a bag he added after the export before any of the export's.
    Never raises: a note it cannot read changes nothing and says so on the band, the bench keeps running
    (bench-states#0: one TypeError here answered 500 to every request of the bench, restart or not)."""
    try:
        return _sav_de(avant, maintenant, lignes)
    except Exception as e:                              # noqa: BLE001  one odd note, never the whole bench
        return {"ajouts": [], "retraits": {}, "delta": 0,
                "lignes": [f"Note de Jay illisible par le poste ({type(e).__name__}) : lisez-la, faites à la main"]}


def _sav_de(avant, maintenant, lignes) -> dict:
    s = {"ajouts": [], "retraits": {}, "lignes": [], "delta": 0}
    if maintenant is None:
        return s
    noms = {button.product_key(l[0]): l[0] for l in lignes}
    cle = lambda nom: (button.same_product(nom, noms) or button._sans_marque(nom)   # noqa: E731
                       or button.product_key(nom))
    groupes: dict = {}
    for cote, note in ((1, maintenant), (0, avant)):   # the note's own order on the band
        for l in _changements(note, cle):
            groupes.setdefault(l[:5], ([], []))[cote].append(l)
    faits = []   # (verb, n, g, name, gift, text, product, as Jay wrote it): what the packer does now
    for (verbe, k, pese, cadeau, _), (av, ma) in groupes.items():
        av, ma = list(av), list(ma)
        for l in list(av):             # the same total on both sides is the same line, however spelt
            j = next((j for j, x in enumerate(ma) if x[5] == l[5]), None)
            if j is not None:
                av.remove(l)
                ma.pop(j)
        autre = "retirer" if verbe == "ajouter" else "ajouter"
        if not av:                     # new lines, as written: n bags of g, as apply_sav labels them
            faits += [(verbe, x[6], x[7], x[8], cadeau, x[9], k, True) for x in ma]
        elif not ma:                   # gone from the note: undone
            faits += [(autre, x[6], x[7], x[8], cadeau, f"annulé : {x[9]}", k, False) for x in av]
        else:                          # another total: the difference, one bag
            d = sum(x[5] for x in ma) - sum(x[5] for x in av)
            v, q = (verbe, d) if d > 0 else (autre, -d)
            n, g = (1, q) if pese else (q, None)
            if d:
                faits.append((v, n, g, ma[0][8], cadeau, _dire(v, n, g, ma[0][8]), k, True))
    poids = lambda v: button._grams(v[:-2]) if str(v).endswith(" g") else float("inf")   # noqa: E731
    for verbe, n, g, nom, cadeau, texte, k, ecrit in faits:
        s["lignes"].append(texte)
        if verbe == "ajouter" and not (ecrit and g is None and not cadeau):
            s["ajouts"] += [{"nom": nom, "var": f"{g:g} g" if g is not None else "", "cadeau": cadeau,
                             "texte": texte, "g": g, "cle": k} for _ in range(n)]
            s["delta"] += n
    for verbe, n, g, nom, cadeau, texte, k, _ in faits:
        if verbe != "retirer":
            continue
        # his own bag first: added after the export, taken back by a « Retirer » appended since. A weighed
        # one takes only his weighed bags: a gift line has no grams (« Ajouter 🎁 SMALL BUD OG »), and
        # bags_to_remove sorted its None against the grams (bench-states#0)
        miens = sorted((a for a in s["ajouts"] if a["cle"] == k and (g is None or a["g"] is not None)),
                       key=lambda a: a["cadeau"] != cadeau)
        kw = button.bags_to_remove(n, g, Counter(a["g"] for a in miens)) if g is not None else None
        repris = miens[:n] if g is None else [a for a in miens if a["g"] == kw[1]][:kw[0]] if kw else []
        for a in repris:
            s["ajouts"].remove(a)
        s["delta"] -= len(repris)
        if repris:
            continue
        libres = sorted((i for i, l in enumerate(lignes) if i not in s["retraits"]
                         and button.product_key(l[0]) == k), key=lambda i: lignes[i][2] != cadeau)
        if g is None:                  # a box, a grinder: as many as the order has
            pris = libres[:n]
        else:
            kw = button.bags_to_remove(n, g, Counter(poids(lignes[i][1]) for i in libres))
            pris = [i for i in libres if poids(lignes[i][1]) == kw[1]][:kw[0]] if kw else []
        for i in pris:
            s["retraits"][i] = texte
        s["delta"] -= len(pris)
    vus = Counter()                    # a tick follows its bag, not its place in the list
    for a in s["ajouts"]:
        i = f"{a['cle']}|{a['var']}|{int(a['cadeau'])}"
        a["id"] = f"{i}|{vus[i]}"
        vus[i] += 1
    return s


def _titres(row) -> dict[int, int]:
    """{place of a box's own label in `lignes`: how many of its bags follow it} (Lukas, 2026-10-13).
    None for a row read before; Setup 2026.10.13.1108 kept the places alone (its bags: 0)."""
    brut = json.loads(row["titres"] or "[]") if "titres" in row.keys() else []
    return dict(e if isinstance(e, list) else (e, 0) for e in brut)


def _code_ligne(l) -> str | None:
    """A bench line's product code (qrcam.code_produit). A product missing from the base is listed in the
    report's own words ("LE ROYAL - 4 grammes", no weight) while its sticker was completed by hand with the
    name and the grams: read them off those words, or the camera would stop on that whole order. A box's
    name is no bag's, whatever grams it says."""
    if button.norm(l[0]).startswith(("BOX ", "PACK ")):
        return qrcam.code_produit(l[0], l[1])
    nom, g, _ = button._titre(l[0])
    return qrcam.code_produit(nom or l[0], g or l[1])


def _vue(row, note) -> tuple[list, dict]:
    """(the parcel's lines [name, weight, gift, sav], sav_de) with the shop's note `note`: the export's
    lines, one Jay removed marked "retrait", then the bags he added, "ajout"."""
    lignes = json.loads(row["lignes"])
    s = sav_de(row["note_export"] or "", note, lignes)
    # Jay removing a box (« Retirer BOX WENEED »): its label and every bag under it come out. The label is
    # never counted, its bags are: the count loses its bags, not one (review 2026-10-13)
    for t, k in _titres(row).items():
        if t in s["retraits"]:
            sacs = [i for i in range(t + 1, t + 1 + k) if i not in s["retraits"]]
            for i in sacs:
                s["retraits"][i] = s["retraits"][t]
            s["delta"] += 1 - len(sacs)
    return ([[n, v, g, "retrait" if i in s["retraits"] else None] for i, (n, v, g) in enumerate(lignes)]
            + [[a["nom"], a["var"], a["cadeau"], "ajout"] for a in s["ajouts"]]), s


def _de_la_note(row) -> set[int]:
    """The places in `lignes` of the bags the export's note added (« Ajouter 2 g BIG SKUNK »): the sheet
    made them a line, the tablet offers their sticker (Lukas, 2026-10-20: "a button that can print what is
    in note"). One line per bag the note names, matched by product and grams: the sheet drops the 🎁 of
    « Ajouter 2 g 🎁 X » (button.apply_sav), and a paid twin's sticker is the same sticker."""
    lignes = json.loads(row["lignes"])
    noms = {button.product_key(l[0]): l[0] for l in lignes}
    cle = lambda nom: (button.same_product(nom, noms) or button._sans_marque(nom)   # noqa: E731
                       or button.product_key(nom))
    pris: set[int] = set()
    try:
        changements = _changements(row["note_export"] or "", cle)
    except Exception:                                   # noqa: BLE001  an odd note: no button, never a 500
        return pris
    for v, k, _, _, _, _, n, g, _, _ in changements:
        if v != "ajouter" or g is None:
            continue
        # the 🎁 twin last: the note's bag is no gift (458552, B21: a gift SMALL BUD OG 30 g and « Ajouter
        # 30 g SMALL BUD OG » printed « CADEAU NT B21 », review 2026-10-20)
        libres = sorted((i for i, l in enumerate(lignes) if i not in pris and button.product_key(l[0]) == k
                         and l[1] == f"{g:g} g"), key=lambda i: lignes[i][2])
        pris.update(libres[:n])
    return pris


def _note(row) -> str:
    """The note the bench works from: the shop's as last read, else the export's."""
    return row["note_site"] if row["note_site"] is not None else row["note_export"] or ""


def _dans(row, note) -> Counter:
    """What goes in the parcel with the shop's note `note`: its lines but those Jay removed."""
    return Counter(tuple(l[:3]) for l in _vue(row, note)[0] if l[3] != "retrait")


def _vue_emballe(row) -> tuple[list, dict]:
    """_vue as the parcel was packed: Jay's changes as of the note it was validated with. Validated
    before 2026-10-08 (no such note): packed from the export's. Not validated: the shop's now."""
    if row["note_emballe"] is not None:
        return _vue(row, row["note_emballe"])
    return _vue(row, (row["note_export"] or "") if row["e7"] is not None else row["note_site"])


def _emballe(row) -> list:
    """The parcel as it was packed, for Catherine and the journal. Her answers index into this
    list, on both sides."""
    return _vue_emballe(row)[0]


def _controle(row) -> list:
    """What Catherine checks on the photo: the packed lines but those Jay removed."""
    return [l for l in _emballe(row) if l[3] != "retrait"]


def _etapes(row) -> list[dict]:
    """Catherine's checklist for one parcel: the order, the carrier, how many products, then
    one step per product. The same product five times is ONE step, « 5 × NAME » (Catherine,
    2026-10-12: the total once, not « 1 sur 5 », « 2 sur 5 »); a gift, or a bag Jay added, stays
    apart from a bought bag of the same product. "i" are the step's lines in _controle, the list
    her « Erreur » picker indexes. The count question stays the bags on the photo."""
    lignes = _controle(row)
    groupes: dict[tuple, list[int]] = {}
    for i, ligne in enumerate(lignes):
        groupes.setdefault(tuple(ligne), []).append(i)
    # the customer's name too (Michal, 2026-10-08): on a far or blurred label photo the order
    # number cannot be read, and Catherine checked the name instead
    client = (row["client"] or "") if "client" in row.keys() else ""
    # the bags on the photo, the bench's count: a box's own label is no product (Lukas, 2026-10-13)
    titres = _titres(row)
    sachets = sum(1 for i, l in enumerate(_emballe(row)) if l[3] != "retrait" and i not in titres)
    out = [{"q": f"Commande {row['e1']}{' ' + client if client else ''} ?", "n": ""},
           {"q": f"Transporteur {row['e2']} ?", "n": ""},
           {"q": f"{sachets} produit(s) sur la photo ?", "n": ""}]
    for ii in groupes.values():
        out.append({"q": _fois(len(ii), _nom_ligne(lignes[ii[0]])), "n": "", "i": ii})
    return out


def _fois(n: int, nom: str) -> str:
    return f"{n} × {nom}" if n > 1 else nom


def _manquants(liste) -> list[str]:
    """The bags not ticked in a list of Poste._liste, each once with its count: what « Manquant » says is
    missing (Michal, 2026-10-26: "the missing product = the one not ticked, nothing to type or choose")."""
    # never a box's heading, a bag Jay removed, nor one of his to take OUT of the bin (sav "sortir")
    n = Counter(("🎁 " if l["cadeau"] else "") + f"{l['nom']} {l['var']}".strip()
                for l in liste if not l["coche"] and not l.get("titre") and l["sav"] not in ("retrait", "sortir"))
    return [_fois(q, nom) for nom, q in n.items()]


def _choisis(lignes, sel) -> list[str]:
    """The names (_nom_ligne) of the lines of _controle she picked, in list order: her note, and what
    a corrected parcel tags. Kept by name, never by place: Jay changing the order before the
    correction is validated moves the lines (note_emballe)."""
    return [_nom_ligne(lignes[i]) for i in sorted(sel) if 0 <= i < len(lignes)]


def _note_erreur(row, ctrl: dict) -> str:
    """What lands in the sheet's "Note d'erreur": the products she picked, plus her note.
    Stopped on a question rather than a product, the question itself is the note."""
    lignes = _controle(row)
    note = (ctrl["note"] or "").strip()
    pris = Counter(_choisis(lignes, ctrl["sel"]))
    noms = [_fois(n, nom) for nom, n in pris.items()]   # two of five picked: « 2 × NAME »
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


def _plat(note) -> str:
    """A note as two readings compare it: entities, line breaks and spaces make no other note."""
    return " ".join(html.unescape(str(note or "")).split())


def _prendre_note(row, lue) -> bool:
    """Whether a reading of the sheet may replace the note the bench keeps for an order it already has
    (note_export) and, with it, the lines and the count it built from that note. `lue` = the reading's
    note for the order, None when its paste has no row for it (commandes_de_la_feuille).

    The bench keeps the note it first saw, whatever the day: the labels were printed from it, once per
    order (version A's memo never prints an order twice), and Jay's changes since reach the bench
    through the shop's note (note_site) and sav_de. A paste the team makes by hand, or a sheet version
    restored, carries another note or none, and rebuilt the list without Jay's bags:
    458679 (A13) was read with the station's paste on 9 Oct, then a hand paste on 10 Oct (bench reading
    37377) had no row for it and its note became "" (feedback 9-12 Oct, bug 2).

    The exact rule, in this order:
      1. no row for the order in this paste (None): keep;
      2. no note kept yet (NULL): take this one;
      3. the same note (_plat): take it;
      4. a note that is not empty and is the shop's note as the bench last read it (note_site): take
         it. Jay changed the note and this paste carries his change: the station's « Préparer »
         pastes the shop's live note and prints its labels from it (458625), also after a hand paste
         the bench read first;
      5. anything else, an empty note included: keep. Jay emptying his note still reaches the
         packer, as « annulé » lines from note_site.
    Kept, the reading gives the order only its bin, its day and its reading number."""
    if lue is None:
        return False
    if row["note_export"] is None or _plat(lue) == _plat(row["note_export"]):
        return True
    return bool(_plat(lue)) and row["note_site"] is not None and _plat(lue) == _plat(row["note_site"])


def commandes_de_la_feuille(sheet, box_suffixes=None) -> list[dict]:
    """Every order the sheet gave a bin: {e1, e2, e4, lignes}, lignes from the labels."""
    tabs = {k: button.resolve_tab(sheet.titles, n) for k, n in button.TABS.items()}
    snap = button.read_results(sheet, tabs)
    _, labels, _ = button.build_labels(snap["report"], snap["kdo"],
                                       button.parse_boxes(snap["boxes"]), box_suffixes)
    export = sheet.get(tabs["paste"], "A1:AR")
    # Jay's note, as the export carried it: the same bags as the labels the button printed
    notes = button.order_notes(export)
    # an order the paste has no row for knows no note at all, not an empty one: the 10 Oct hand paste
    # (bench reading 37377) gave 44 orders their bins and no row, and 458679's note was wiped (None
    # here: Poste.charger keeps the note it has, _prendre_note)
    dans_export = {button.cell_text(r[0]) for r in export[1:] if r and button.cell_text(r[0])}
    # a "#N/A" bin is no bin, as for the labels: no physical bin carries it, and taken for one it
    # lumped every unbinned order together and made a later paste drop the earlier one (2026-10-06)
    bins = {r[0]: r[1] for r in snap["order_bins"] if len(r) > 1 and r[0]
            and button.cell_text(r[1]).replace(button.GIFT, "").strip() not in button.MISSING}
    # the same guard as the labels: the sheet's own row for a line of Jay's is no bag more
    labels, _ = button.apply_sav(labels, notes, bins, lambda: button.read_products(sheet),
                                 button.gift_lines(export))
    par_bac, attendu = defaultdict(list), Counter()
    boites, avec_sachets = {}, set()   # (bin, box code) -> its labels; the boxes that have bags
    for lab in labels:
        bac, _, code = lab[0].replace(button.GIFT, "").partition(".")   # A12🎁, A13.BSD, A14.nt
        if button.cell_text(bac) in button.MISSING:
            continue
        n = int(lab[2]) if str(lab[2]).isdigit() else 1
        poids = "" if button._box_inconnue(lab) else lab[8] or ""   # such a box gets no sticker, so no QR
        var = f"{poids} g" if re.fullmatch(r"\d+(?:[.,]\d+)?", poids) else ""
        # a product missing from the base has "#N/A" for its name: the tablet shows "Produit report"
        nom = lab[7] if button.cell_text(lab[7]) not in button.MISSING else lab[1]
        # the tablet lists the bin smallest bag first (Saad, 2026-10-07); a box stays one block (its
        # name, then its bags, one code A13.BSD) after the bags; what has no weight (a grinder) last
        g = re.fullmatch(r"(\d+(?:[.,]\d+)?) g", var)
        rang = (1, code) if code and code != "nt" else (0, float(g[1].replace(",", "."))) if g else (2, "")
        titre = isinstance(lab, button.BoxTitle)
        cle = (bac, code) if code and code != "nt" else None   # the box a label belongs to
        par_bac[bac] += [(rang, [nom, var, button.GIFT in lab[0]], cle, titre) for _ in range(n)]
        # what the packer counts in the bin: every bag, a gift note one more (Lukas, 2026-09-24), and a
        # box's bags one by one, never the box's own label (Lukas, 2026-10-13: « Compté 9, attendu 4 »
        # on A28, a WeNeed box is 5 loose bags). A box the catalogue gives no bags is its label alone: one
        if titre:
            boites[(bac, code)] = boites.get((bac, code), 0) + n
        else:
            attendu[bac] += n
            if code and code != "nt":
                avec_sachets.add((bac, code))
    for (bac, code), n in boites.items():
        if (bac, code) not in avec_sachets:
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
        # a box with bags: its label ONCE, as their heading (ordered twice: one heading, its bags twice); a
        # box the catalogue gives no bags stays a line to tick and count, done by hand (review 2026-10-13)
        lignes, tete = [], {}   # box -> [its heading's place, its bags]
        for _, l, cle, titre in sorted(par_bac.get(e4, []), key=lambda x: x[0]):   # stable: the label first
            if titre and cle in avec_sachets:
                if cle in tete:
                    continue
                tete[cle] = [len(lignes), 0]
            elif cle in tete:
                tete[cle][1] += 1
            lignes.append(l)
        out.append({"e1": e1, "e2": transporteur(titres.get(e1, "")), "e4": e4,
                    "lignes": lignes, "titres": sorted(tete.values()),
                    "attendu": attendu.get(e4, 0),
                    "note": notes.get(e1, "") if e1 in dans_export else None,
                    "client": clients.get(e1, "")})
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
    _pour = threading.local()   # .poste: the Poste whose pour() runs on this thread, its lock held

    def __init__(self, conn: sqlite3.Connection, photos_dir: str | Path,
                 source: Callable[[], list[dict]] | None = None,
                 publish: Callable[[dict], None] = lambda etat: None,
                 now: Callable[[], float] = time.time,
                 etiquette: Callable[[str], str] | None = None,
                 imprimer: Callable[[str], None] = lambda z: None,
                 journal=None,
                 note_site: Callable[[str], str] | None = None,
                 notes_site: Callable[[list[str]], dict[str, str]] | None = None,
                 transporteur_actif: bool = False,
                 au_scan: Callable[[str], dict] | None = None,
                 au_scan_on: Callable[[], bool] = lambda: True,
                 camera_on: Callable[[], bool] = lambda: True,
                 camera_demande: Callable[[], bool] = lambda: False,
                 matin: Callable[[], bool] = lambda: False,
                 options: Callable[[], dict] = lambda: {},
                 fenetre: Callable[[], bool] = lambda: False,
                 noter: Callable[[str], None] = lambda texte: None,
                 matin_fini: Callable[[str], None] = lambda jour: None):
        self.conn, self.photos = conn, Path(photos_dir)
        # The guards against the team's own slips (Saad, 2026-11-16, PLAN_2026-11-16_gardes.md: « Vérifier les
        # appareils » left open under the bench, the bench not reopened after a camera change, nobody knowing which
        # switch is on, then « l'appli est cassée »). noter: one line of the device journal (api.journal_appareils);
        # options: the switches with their "modifie" times (api._options); fenetre: a bench window's socket is open
        # (api._bancs); matin: the morning check wanted (api: always; off by default so a test never meets it)
        self.noter, self.options, self.fenetre, self.matin_voulu = noter, options, fenetre, matin
        # the day the morning check ended, kept by the station (api._matin_fini: "matin_fait" in poste_options.json,
        # read back through options): a restart the same afternoon never asks it again (review S1, 2026-11-16)
        self.matin_fini = matin_fini
        self.test_ouvert, self._test_t0 = None, None   # « Vérifier les appareils » open since "HH:MM" (guard 1)
        self.cams = {}          # "cam1"/"cam2": the bench window's last report {etat, texte, nom, t, depuis} (guard 5)
        self.pedale_t = None    # the last pedal press, hot key or photo: the status bar's « Pédale » (guard 3)
        # the morning check (guard 7): None = done today, skipped, or not wanted; _matin_t1: its first step passed
        self.matin, self._matin_jour, self._matin_t1 = None, None, None
        self.source, self.publish, self.now = source, publish, now
        # v2 of Lukas's table: the carrier label prints on the bin scan. `etiquette` reads the
        # shop's own label for an order (carrier.from_env().zpl_for). None until the WordPress
        # snippet is live, and then nothing prints at all, which is v1.
        self.etiquette, self.imprimer = etiquette, imprimer
        # the shop's plugin makes the carrier labels on this station (api._boutique_etiquettes): the tablet
        # offers to reprint the open parcel's (reimprimer_transporteur); False, it shows no such button
        self.transporteur_actif = transporteur_actif
        # the shop's own label out by itself on the bin scan (api._etiquette_au_scan). au_scan_on and
        # camera_on are switches of « Vérifier les appareils », asked each time: no restart. camera_demande:
        # the third one, the camera ticks nothing and marks the lines it saw, the packer ticks (Lukas, 2026-11-13)
        self.au_scan, self.au_scan_on, self.camera_on = au_scan, au_scan_on, camera_on
        self.camera_demande = camera_demande
        # cbdoo/journal.py: each finished parcel's row and photo for CBDOO's sheet. None = off.
        self.journal = journal
        self.label = None      # the open parcel's label: {kind, raison}; None = nothing tried
        # Jay's changes AFTER the export (Lukasz, 2026-09-30: today a Signal message): note_site
        # reads the shop's customer note of one order at its scan, notes_site those of the day's lot
        # every minute (suivre_notes); what they say is kept per order (note_site column), never in memory
        self.note_site, self.notes_site = note_site, notes_site
        # (order, line key): when its sticker was sent (imprimer_sav); (order, "transporteur"): its carrier
        # label reprinted from the tablet (reimprimer_transporteur)
        self._imprimes: dict[tuple, float] = {}
        conn.executescript(SCHEMA)
        _ajouter_colonnes(conn)   # a bench installed before the control station
        # ponytail: the open parcel is kept in memory; after a restart the packer scans the
        # bin again and finds the ticks and photos where he left them (they are in the DB)
        self.lock = threading.RLock()
        self.mode, self.cur, self.flash = "scan", None, None
        # "Nombre de produit ?" for the open parcel, in memory like the parcel itself
        self.compte = None
        self.qr = None         # the camera's bags seen for the open parcel, see camera()
        self.lecture = None    # the last frame: {"e1", "t", "n" codes in view, "pousse" last said}, see camera()
        self.bascule = None    # another bin scanned while a parcel is open: "Passer au bac X ?"
        self.retour = False    # « Retour au scan » on a parcel photographed and not validated: asked first
        # ponytail: Catherine's cursor is in memory like the packer's open parcel. A restart
        # restarts her checklist on the same parcel; nothing is committed before she answers.
        self.ctrl = dict(CTRL_VIDE)
        # her page's last question to the station (controle_vu): in memory, her open page asks every 5 s
        self._vue, self._demarre = None, now()
        # her link dead as seen from the internet, {"depuis": "HH:MM"}, set by api._veiller_lien (2026-10-16)
        self.lien = None
        self.chargement = {"commandes": None, "a": None,
                           "erreur": None if source else "feuille non configurée"}
        self._essai = float("-inf")
        self._lecture = threading.Lock()
        self._reporte = None   # (lot, total_changes) of the last _reporter: nothing new, nothing to look at
        self._dernier_push = None   # the last state pushed, as _publier compares it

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
                self._reporter()   # yesterday's unfinished work first: _remplacer then sees it in today's lot
                lot, jour = self._lot(), self._jour()
                n = self.conn.execute("SELECT COALESCE(MAX(lu), 0) + 1 FROM poste_commandes").fetchone()[0]
                # the whole reading or none of it (2026-10-07): a row that raised halfway left the
                # write transaction open until some later commit, and the journal waited on it
                with self.conn:
                    for c in commandes:
                        lignes = json.dumps(c["lignes"], ensure_ascii=False)
                        vide = json.dumps([False] * len(c["lignes"]))
                        titres = json.dumps(c.get("titres") or [])
                        row = self._row(c["e1"])
                        if row is None:
                            self.conn.execute(
                                "INSERT INTO poste_commandes (e1, e2, e4, lignes, coches, lot, lu, attendu,"
                                " note_export, client, titres) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                (c["e1"], c["e2"], c["e4"], lignes, vide, lot, n, c.get("attendu"),
                                 c.get("note", ""), c.get("client", ""), titres))
                        elif row["e7"] and row["e7"][:10] < jour and row["e8"] == OK:
                            # packed on an earlier day, cleared by Catherine and listed again (the sheet still
                            # holding that paste at the morning's first reading, a restore, a hand paste): it
                            # left with its day. Moved into today's lot, 12 Oct's 80 parcels made 13 Oct's
                            # footer say 80 / 81 before anything was packed, « Test du poste » offered them and
                            # the recap counted them (verdict #23). Its day and lines stay; the bin and the
                            # reading number are the sheet's, as ever (every bin lookup is of today's lot).
                            # Not answered yet or sent back, it still joins today below: her queue, her red
                            # bands and the retake by bin only look at today's lot (458169, packed 4 Oct at
                            # 20:53, read into 5 Oct and checked there at 07:43).
                            # Cleared before today and in today's lot all the same: the build before this one
                            # moved it (it read all night). Back to the day she cleared it, the lot her queue
                            # had it in then; one cleared today stays, an older lot is history
                            rendre = row["lot"] == lot and row["e8_a"] and row["e8_a"][:10] < jour
                            self.conn.execute("UPDATE poste_commandes SET e4=?, lot=?, lu=? WHERE e1=?",
                                              (c["e4"], datetime.fromisoformat(row["e8_a"][:10]).toordinal()
                                               if rendre else row["lot"], n, c["e1"]))
                        elif not _prendre_note(row, c.get("note", "")):
                            # a paste the labels were not made from: the note the bench first saw stays,
                            # and so do the lines, the ticks and the count built from it (the reading's
                            # were built from the other note); the bin, the day and the reading number
                            # are the sheet's as ever (_remplacer works on them)
                            self.conn.execute("UPDATE poste_commandes SET e4=?, lot=?, lu=? WHERE e1=?",
                                              (c["e4"], lot, n, c["e1"]))
                        elif row["e7"] or row["lignes"] == lignes or c["e1"] == self.cur:
                            # lines kept (packed, or open on the bench): the note they were built from too,
                            # or sav_de would read Jay's lines against another note
                            note = c.get("note", "") if row["lignes"] == lignes else row["note_export"]
                            # the same lines, the same headings (a parcel read before 13 Oct gets them)
                            self.conn.execute("UPDATE poste_commandes SET e2=?, e4=?, lot=?, lu=?, attendu=?,"
                                              " note_export=?, client=?, titres=? WHERE e1=?",
                                              (c["e2"], c["e4"], lot, n, c.get("attendu"), note,
                                               c.get("client", ""),
                                               titres if row["lignes"] == lignes else row["titres"], c["e1"]))
                        else:   # new lines for this order (a new export): old ticks no longer apply
                            self.conn.execute(
                                "UPDATE poste_commandes SET e2=?, e4=?, lignes=?, coches=?, sav_coches=NULL,"
                                " lot=?, lu=?, attendu=?, note_export=?, client=?, titres=? WHERE e1=?",
                                (c["e2"], c["e4"], lignes, vide, lot, n, c.get("attendu"), c.get("note", ""),
                                 c.get("client", ""), titres, c["e1"]))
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
        jour = self._jour()
        vieux = {r["lu"] for r in restes if r["e4"] in bacs
                 and not (r["e10"] and r["e10_jour"] == jour)}   # set aside: bin freed
        for r in restes:
            if r["lu"] not in vieux:
                continue
            # photographed, never validated: it stays today's (counted, on the « pas validés » list) until it
            # is validated or set aside; the new order gets the bin (_par_bac), it opens by its number. Sent
            # to lot 0, 458527 left the count and could no longer be scanned (2026-10-08). Set aside today:
            # it stays today's too, or the 18h recap's « Pas expédiées » lost it (459301). « Manquant »: it waits
            # for its bag, counted, opened by its number (review 2026-10-27: lot 0 lost it for good)
            if self._photo(r["e1"]) or (r["e10"] and r["e10_jour"] == jour) or r["manquant"]:
                continue
            if r["e1"] == self.cur:
                if self.mode != "ouverte" or any(json.loads(r["coches"])) or json.loads(r["sav_coches"] or "{}"):
                    continue              # ticks (Jay's bags too): the packer finishes what he started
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

    def relire_notes(self) -> int:
        """One batched reading of the shop's notes for the day's lot, unfinished parcels and those
        packed today (2026-10-08): a note Jay writes later reaches a bin not scanned yet and a parcel
        already packed. The shop is asked outside the lock, a scan never waits on it. Returns how
        many notes changed."""
        if self.notes_site is None:
            return 0
        with self.lock:
            self._reporter()
            # packed TODAY: the sheet's paste of yesterday, read before the morning's, puts yesterday's
            # shipped parcels in today's lot too, and Jay's after-sales notes on them are no packing
            e1s = [r["e1"] for r in self.conn.execute(
                "SELECT e1 FROM poste_commandes WHERE lot=? AND (e7 IS NULL OR substr(e7, 1, 10)=?)"
                " ORDER BY e1", (self._lot(), self._jour()))]
        notes = self.notes_site(e1s) if e1s else {}
        with self.lock:
            n = sum(self._noter_site(e1, note) for e1, note in notes.items())
            if n:
                self._change()
        return n

    def suivre_notes(self, dormir: Callable[[float], None] = time.sleep) -> None:
        """relire_notes every NOTES_S, for as long as the station runs (a daemon thread, api.py). A
        shop that fails is asked again the next minute; the scan's own reading stays."""
        while True:
            try:
                self.relire_notes()
            except Exception:                           # noqa: BLE001  a dead thread reads no more
                pass
            dormir(NOTES_S)

    # -- the packer's actions ---------------------------------------------------------

    def scan(self, code: str, alt: str = "", fond: bool = False, interne: bool = False) -> dict:
        """`fond`: the COM scanner's reader thread (douchette.lire, one code at a time), which never waits
        on Google: an unknown code's reading goes to a thread of its own (_relire_puis_scanner). `interne`: a bin
        the station opens itself after a tap (« Passer au bac X ? », « Ne part pas » from it, a reading come in),
        never a scanner's code: the morning check never takes it (review S2, 2026-11-16)."""
        with self.lock:
            # the morning check (guard 7) takes every scan while it waits on the scan screen: the bin is never
            # opened, the check's first line ticks with how the code came (the COM port, or the keyboard)
            self._matin_voir()
            if self.matin is not None and not interne and self._ecran() == "scan":
                self._matin_t1 = self._matin_t1 or self.now()
                self.matin["etapes"]["scan"] = (douchette.port_lu or "COM") if fond else "clavier"
                self._matin_voir()
                return self._change()
        brut, alt = code.strip().upper(), alt.strip().upper()
        # an ORDER number typed on the laptop (Jay's notes name orders, the team works by bin,
        # 2026-10-05): "which bin is it?" said on both screens, nothing opened, nothing printed
        # a renvoi's name (RV1437, cbdoo/renvois.py) is asked the same way; two letters: never a bin
        num = next((c for c in (brut, alt) if re.fullmatch(r"\d{5,9}|RV\d+", c)), None)
        if num is not None:
            return self.quel_bac(num)
        with self.lock:
            code = self._choisir(brut, alt)
            refus = self._autre_bac(code)
            if refus is not None:
                return refus
            relire = not self._connu(code)   # finished or freed bins are known: no reading
        if relire and self.now() - self._essai >= RECHARGE_S:
            # the COM reader (network#4: read inline, a stray code such as a carrier's barcode held every
            # later scan 60 s), or a bin opened under pour()'s lock (charger would wait on a reading under
            # way, and that reading on the lock): the reading in a thread of its own
            if fond or getattr(Poste._pour, "poste", None) is self:
                self._essai = self.now()     # a burst of stray codes starts one reading, not one each
                threading.Thread(target=self._relire_puis_scanner, args=(brut, alt), daemon=True).start()
                return self.etat()
            self.charger()                   # a bin never heard of: maybe a newer export
        with self.lock:
            code = self._choisir(brut, alt)
            refus = self._autre_bac(code)    # a parcel may have opened during the reading
            if refus is not None:
                return refus
            row = self._par_bac(code)
            if row is None:
                fini = self._fini_par_bac(code)
                avant = self._emballee_avant(code) if fini is None else None
                if avant is not None:   # packed on an earlier day, listed again: it left then (verdict #23)
                    h = avant["e7"]
                    self._flasher(f"Commande {avant['e1']} déjà emballée le {h[8:10]}/{h[5:7]} à {h[11:16]}"
                                  " : rien à refaire", 8.0, info=True)
                    return self._change()
                return self._deja_emballee(fini)
            self.mode, self.cur, self.label, self.bascule, self.retour = "ouverte", row["e1"], None, None, False
            # counted already if the parcel has a photo: the count comes before it, no recount. Not
            # when Jay changed the order since that photo: what goes in changed, count again
            deja = self._photo_vue(row) is not None
            self.compte = {"essais": 0, "fait": deja, "ecart": None}
            if self.qr:                      # a wait left half-way never finishes on a later opening
                self.qr["stable"] = None
            etat = self._change()            # the tablet shows the order before the shop answers
        if self.note_site is not None:       # the shop answers on its own time, never the scan's
            threading.Thread(target=self._verifier_sav, args=(row["e1"],), daemon=True).start()
        # nor does the scan wait for the shop's PDF and the printer. A renvoi's label prints at its scan even with
        # the switch off: it is in no step-5 pile (no shop order), the scan is its only way out (2026-11-17)
        if self.au_scan is not None and (self.au_scan_on() or est_renvoi(row["e1"])):
            threading.Thread(target=self._imprimer_au_scan, args=(row["e1"],), daemon=True).start()
            return etat
        if self.etiquette is None:
            return etat
        return self._imprimer_etiquette(row["e1"], row["e4"], row["e2"])

    def _deja_emballee(self, fini) -> dict:
        """A scanned bin with nothing left to pack: `fini` = the parcel packed last from it (_fini_par_bac).
        None, an unknown bin: ignored, as in the mockup. Else the photo was not good enough (Saad,
        2026-09-24): it reopens for a NEW photo only, like Catherine's red band (_photo_vue); scanning
        another bin before one leaves it as it was. Said first: a double read, or a later paste moving the
        order to another bin, reopened it without a word, with its old photo, and one « Valider » took
        back Catherine's OK (bench-states#2)."""
        if fini is None:
            return self.etat()
        h = fini["e7"]
        quand = ("" if h[:10] == self._jour() else f"le {h[8:10]}/{h[5:7]} ") + f"à {h[11:16]}"
        self._flasher(f"Commande {fini['e1']} déjà emballée {quand}"
                      + (" et contrôlée OK" if fini["e8"] == OK else "")
                      + " : « Retour au scan », ou une nouvelle photo si elle n'était pas bonne", 8.0, info=True)
        self.mode, self.cur, self.label, self.bascule, self.retour = "correction", fini["e1"], None, None, False
        self.compte = {"essais": 0, "fait": True, "ecart": None}
        return self._change()

    def _relire_puis_scanner(self, brut: str, alt: str) -> None:
        """scan(fond=True)'s reading, in its own thread: the sheet read, then the code scanned again when
        it is a bin now and nothing opened meanwhile, as a keyboard scan opens it once its reading is in.
        Still unknown: nothing, it was ignored already. Never raises: a daemon thread dies silently."""
        try:
            self.charger()
            with self.lock:
                if self.mode in ("ouverte", "correction") or not self._connu(self._choisir(brut, alt)):
                    return
            self.scan(brut, alt, interne=True)   # the scanner's code went past the morning check already
        except Exception as err:                        # noqa: BLE001  said as douchette.lire says a refusal
            print(f"[cbdoo] douchette : {brut!r} refusé ({type(err).__name__}: {err})")

    def pour(self, e1: str | None, faire: Callable[[], dict]) -> dict:
        """A tablet's action (a tick, the count, « Valider », « Ne part pas », « Passer au bac X ? ») for the
        parcel its screen shows, `e1` (bench-states#6). Two tablets on one bench: a tap from a screen the
        other had already moved on landed on the next parcel (459101 validated « puis passer au bac A22 »,
        then 459102, just opened there, set aside by a « Ne part pas » meant for 459101). The check and the
        action under one hold of the lock, so no scan lands between them. The next bin of basculer or
        ne_part_pas is scanned under it too: never with a reading inline (scan, Poste._pour)."""
        with self.lock:
            refus = self._plus_ouvert(e1)
            if refus is not None:
                return refus
            avant, Poste._pour.poste = getattr(Poste._pour, "poste", None), self
            try:
                return faire()
            finally:
                Poste._pour.poste = avant

    def _plus_ouvert(self, e1) -> dict | None:
        """Under the lock: the tablet's parcel `e1` is no longer the open one (another, or none): said,
        nothing done, the state back. None when it is, or when the page named none (loaded before this
        version, or the laptop): as before."""
        e1 = str(e1 or "").strip()
        if not e1 or e1 == self.cur:
            return None
        self._flasher(f"Le colis {e1} n'est plus ouvert : rien n'est fait, regardez l'écran")
        return self._change()

    def client(self, e1: str) -> str:
        """The name on the parcel as the sheet gave it, "" when unknown (« Réimprimer une ancienne
        commande » shows it beside the bin, Saad 2026-10-08)."""
        with self.lock:
            row = self._row(e1)
        return (row["client"] or "") if row is not None else ""

    def dire(self, texte: str) -> dict:
        """A word on both screens from outside the bench window: the pedal pressed with no bench window
        to take the photo (api._appui_pedale, 2026-10-13)."""
        with self.lock:
            self._flasher(texte)
            return self._change()

    def quel_bac(self, e1: str) -> dict:
        """« Commande 458298 → bac B23 », 8 s on the tablet and the laptop, the open parcel untouched.
        A parcel its bin may no longer open opens by its number instead, with no parcel open (nothing
        printed: « Réimprimer » is on the tablet): one photographed and not validated (the « pas
        validés » list; a later paste may have given its bin to a new order, _par_bac), and one set
        aside in the last REPORT_JOURS days (« Ne part pas aujourd'hui » undone: the missing bag came)."""
        with self.lock:
            self._reporter()
            row = self._row(e1)
            rouvrir = row is not None and self._a_rouvrir(row)
            if rouvrir and self.mode == "correction" and self._reprise(self._ouverte()):
                # a correction photographed again and not validated: never left by a number, as its bin scan
                # and « Retour au scan » ask first (bench-states#8); typed again, still said, nothing opens
                self._flasher(f"Nouvelle photo du colis {self.cur} pas validée : « Valider la photo »,"
                              " ou « Retour au scan »", 8.0)
                return self._change()
            if rouvrir and not (self.mode == "ouverte" and self.cur is not None):
                deja = self._photo_vue(row) is not None
                self.mode, self.cur, self.label, self.bascule, self.retour = "ouverte", e1, None, None, False
                self.compte = {"essais": 0, "fait": deja, "ecart": None}
                if self.qr:
                    self.qr["stable"] = None
                self._flasher(f"Commande {e1} (bac {row['e4']}) mise de côté ({row['e10']}) : reprise" if row["e10"]
                              else f"Commande {e1} (bac {row['e4']}) : objet manquant ({row['manquant']}) : reprise"
                              if row["manquant"] and self._photo(e1) is None
                              else f"Commande {e1} (bac {row['e4']}) : photo prise, pas validée", 8.0, info=True)
                ouvert = self._change()
            else:
                if row is None or (row["lot"] != self._lot() and not rouvrir):
                    self._flasher(f"Commande {e1} : pas dans les bacs du jour", 8.0)
                else:
                    etat = (" (déjà emballée)" if row["e7"] else
                            " (ne part pas aujourd'hui)" if row["e10"] and row["e10_jour"] == self._jour() else
                            " (mise de côté)" if row["e10"] else
                            " (photo prise, pas validée)" if rouvrir else "")
                    self._flasher(f"Commande {e1} → bac {row['e4']}{etat}", 8.0, info=True)
                return self._change()
        if self.note_site is not None:       # as scan: Jay's note of the parcel just opened, on the shop's time
            threading.Thread(target=self._verifier_sav, args=(e1,), daemon=True).start()
        return ouvert

    def _a_rouvrir(self, row) -> bool:
        """quel_bac opens this order by its number: not validated, and photographed in today's lot (an
        earlier day's comes in by _reporter) or set aside in the last REPORT_JOURS days."""
        if row["e7"] is not None:
            return False
        if row["e10"]:
            return (row["e10_jour"] or "") >= self._seuil()
        if row["manquant"]:   # waiting for its missing bag, its bin maybe another order's since
            return (row["manquant_jour"] or "") >= self._seuil()
        return row["lot"] == self._lot() and self._photo(row["e1"]) is not None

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

    def _imprimer_au_scan(self, e1: str) -> None:
        """The order's carrier label on its bin's scan, once: the same bin scanned again prints nothing, and
        a label that did not come out is said, with the way to get it: scanning its own open bin changes
        nothing (_autre_bac), so « Réimprimer », or the scan that opens it again later. Success says
        nothing: the label in the packer's hand says it, and a flash could hide the camera's warning.
        ponytail: _imprimes is memory, so a parcel open across a station restart prints a second copy of
        the same label (paper only). A column in poste_commandes if that ever matters."""
        cle = (e1, "transporteur")
        with self.lock:
            if cle in self._imprimes:
                return
            self._imprimes[cle] = EN_ROUTE
        try:
            r = self.au_scan(e1)
        except Exception as e:                          # noqa: BLE001  said on the tablet, the parcel goes on
            r = {"ok": False, "problems": [f"{type(e).__name__}: {e}"]}
        with self.lock:
            if r.get("ok"):
                self._imprimes[cle] = self.now()
                return
            self._imprimes.pop(cle, None)
            if r.get("renvoi") and r.get("pas_faite"):   # Jay has not put its PDF on the renvoi in the CRM yet
                self._flasher(f"{RENVOI_SANS_PDF.format(e1=e1)}, puis touchez « Réimprimer l'étiquette transporteur »", 8.0)
                self._change()
                return
            self._flasher(f"Pas encore d'étiquette transporteur pour la commande {e1} : faites-la depuis"
                          " « Étiquettes du jour », puis touchez « Réimprimer l'étiquette transporteur »"
                          if r.get("pas_faite") else
                          f"{'Renvoi' if r.get('renvoi') else 'Commande'} {e1} : étiquette transporteur non imprimée ("
                          + " ".join(r.get("problems") or ["?"])
                          + ") : touchez « Réimprimer l'étiquette transporteur »", 8.0)
            self._change()

    def _verifier_sav(self, e1: str) -> None:
        """The shop's note of the order just scanned (sav_de says what changed since the export).
        Never raises: a shop that does not answer leaves the parcel as the export made it."""
        try:
            note = self.note_site(e1)
        except Exception:                               # noqa: BLE001
            return
        with self.lock:
            if self._noter_site(e1, note):
                self._change()

    def _noter_site(self, e1: str, note) -> bool:
        """Keeps the shop's note of an order, under the lock; True when it changed. A change of
        Jay's lines landing on the open parcel once it is counted asks for the count again."""
        note = html.unescape(str(note or ""))   # an entity's ";" would cut Jay's line in two
        row = self._row(e1)
        if row is None or row["note_site"] == note:
            return False
        # both readings BEFORE the note is kept (bench-states#0): one that raised after the UPDATE left the
        # note stored, so the next minute saw no change and the bench stayed down. Raising, nothing is kept
        # and the next reading tries again; the other orders' notes are still read
        try:
            avant, apres = _vue(row, row["note_site"])[1], _vue(row, note)[1]
        except Exception:                               # noqa: BLE001
            return False
        with self.conn:
            self.conn.execute("UPDATE poste_commandes SET note_site=? WHERE e1=?", (note, e1))
        if (e1 == self.cur and self.mode in ("ouverte", "vert") and self.compte and self.compte["fait"]
                and row["attendu"] is not None and (apres["lignes"], apres["delta"]) != (avant["lignes"], avant["delta"])):
            self.compte = {"essais": 0, "fait": False, "ecart": None}
            if self.mode == "ouverte":   # validated already (green screen): his band says it, a retake recounts
                self._flasher("Jay a modifié cette commande : recomptez", 8.0)
        return True

    def _liste(self, row) -> tuple[list[dict], dict]:
        """(the open parcel's lines as the tablet shows them, sav_de with the shop's note as last read).
        A line: {nom, var, cadeau, sav, texte, g, cle, i, coche}; `i` = its place in the export's ticks,
        `cle` = its tick in sav_coches ({key: [name, weight, gift]}). The export's lines first (one Jay
        removed: sav "retrait", done, nothing to put in), then the bags he added ("ajout", ticked by
        their id), then a bag of his the packer put in the bin and Jay took back since ("sortir": to
        take out, gone once touched). A parcel reopened in correction: _liste_correction."""
        vue, s = _vue(row, row["note_site"])
        faits = json.loads(row["sav_coches"] or "{}")
        if self.mode == "correction" and row["e1"] == self.cur and row["e7"] is not None:
            return self._liste_correction(row, faits, s), s
        coches, n = json.loads(row["coches"]), len(vue) - len(s["ajouts"])
        titres = _titres(row)   # a box's own label: its bags' heading
        note = _de_la_note(row)   # a bag the export's note added: its sticker on a tap (imprimer_sav)
        out = [{"nom": l[0], "var": l[1], "cadeau": l[2], "sav": l[3], "texte": s["retraits"].get(i),
                "g": button._grams(l[1][:-2]) if i in note else None, "cle": None, "i": i, "titre": i in titres,
                "imprimable": i in note and l[3] != "retrait",
                "coche": l[3] == "retrait" or i in titres or bool(coches[i])} for i, l in enumerate(vue[:n])]
        out += [{"nom": a["nom"], "var": a["var"], "cadeau": a["cadeau"], "sav": "ajout", "texte": a["texte"],
                 "g": a["g"], "cle": a["id"], "i": None, "imprimable": a["g"] is not None,
                 "coche": a["id"] in faits} for a in s["ajouts"]]
        ids = {a["id"] for a in s["ajouts"]}
        out += [{"nom": v[0], "var": v[1], "cadeau": v[2], "sav": "sortir", "texte": None, "g": None,
                 "cle": k, "i": None, "coche": False}
                for k, v in faits.items() if k not in ids and not k.startswith(("c|", "s|"))]
        return out, s

    def _liste_correction(self, row, faits: dict, s: dict) -> list[dict]:
        """A packed parcel reopened: what is in it (read-only), and what Jay changed since its packing,
        the parcel against what it must hold now: a bag off his list is to take out (sav "sortir",
        ticked once out), one on it to put in ("ajout"). The band says it in his words. Packed before
        2026-10-08 (no note kept): as it is."""
        dans = [tuple(l[:3]) for l in _emballe(row) if l[3] != "retrait"]
        voulu = _dans(row, row["note_site"]) if row["note_emballe"] is not None else Counter(dans)
        sortir, mettre, vus = Counter(dans) - voulu, voulu - Counter(dans), Counter()
        textes = {(a["nom"], a["var"], a["cadeau"]): a["texte"] for a in s["ajouts"]}
        out = []
        for t in dans:
            vus[t] += 1
            k = f"s|{button.product_key(t[0])}|{t[1]}|{int(t[2])}|{vus[t]}" if vus[t] <= sortir[t] else None
            out.append({"nom": t[0], "var": t[1], "cadeau": t[2], "sav": "sortir" if k else None, "texte": None,
                        "g": None, "cle": k, "i": None, "coche": (k in faits) if k else True})
        for t, q in mettre.items():
            g = button._grams(t[1][:-2]) if t[1].endswith(" g") else None
            for j in range(q):
                k = f"c|{button.product_key(t[0])}|{t[1]}|{int(t[2])}|{j}"
                out.append({"nom": t[0], "var": t[1], "cadeau": t[2], "sav": "ajout", "texte": textes.get(t),
                            "g": g, "cle": k, "i": None, "imprimable": g is not None, "coche": k in faits})
        return out

    def _tout_coche(self, row) -> bool:
        return all(l["coche"] for l in self._liste(row)[0])

    def _photo_vue(self, row):
        """The parcel's last photo, None when what goes in the parcel changed since it was taken (Jay,
        after it): « Valider » then wants a new one. A photo from before 2026-10-08 has no note: as it was.
        Open in correction, only a photo taken since its validation: the one validated is the one sent back,
        or the one Catherine already checked (bench-states#2: « Valider » sent it back to her as Corrigé)."""
        p = (self._photo_neuve(row) if self.mode == "correction" and row["e1"] == self.cur
             else self._photo(row["e1"]))
        if p is None or p["note"] is None:
            return p
        return p if _dans(row, p["note"]) == _dans(row, row["note_site"]) else None

    def _apres_emballage(self, row) -> list[str]:
        """Jay's lines since this parcel was validated TODAY: the note it was packed with against the
        shop's now. [] when nothing changed, or the shop was never read."""
        if (row["e7"] is None or row["note_emballe"] is None or row["note_site"] is None
                or row["note_emballe"] == row["note_site"] or row["e7"][:10] != self._jour()):
            return []
        return sav_de(row["note_emballe"], row["note_site"], json.loads(row["lignes"]))["lignes"]

    def _jay_emballe(self, row) -> str | None:
        apres = self._apres_emballage(row)
        return "Jay a modifié la commande après l'emballage : " + " ; ".join(apres) if apres else None

    def _attendu(self, row) -> int | None:
        """Bags to count in the bin: the export's, plus what Jay changed after it."""
        if row["attendu"] is None:
            return None
        return row["attendu"] + _vue(row, row["note_site"])[1]["delta"]

    def _autre_bac(self, code: str) -> dict | None:
        """One parcel at a time: with a parcel open, its own bin changes nothing and any
        other bin is refused for 3 s. None when no parcel is open."""
        ouverte = self._ouverte()
        if self.mode == "correction" and code != self.bascule and self._connu(code) and self._reprise(ouverte):
            # a correction photographed again and not validated: said once before another bin opens, the
            # same bin scanned again leaves it as it is (bench-states#8: it left at once, the new photo
            # never sent); the tablet draws no question in correction, so the words say what to do
            self.bascule = code
            self._flasher(f"Nouvelle photo du colis {ouverte['e1']} pas validée : « Valider la photo »,"
                          f" ou scannez encore le bac {code} pour la laisser", 8.0)
            return self._change()
        if self.mode != "ouverte" or ouverte is None:
            return None
        if ouverte["e4"] == code:
            if self.bascule is None and not self.retour:
                return self.etat()
            self.bascule, self.retour = None, False   # his own bin again: he stays, the question goes
            return self._change()
        if self._connu(code):          # a real bin: ask rather than refuse (Saad, 2026-09-26)
            self.bascule = code
        else:
            self._flasher("Terminez le colis en cours")
        return self._change()

    def _fermer(self) -> None:
        self.mode, self.cur, self.label, self.compte, self.bascule = "scan", None, None, None, None
        self.retour = False

    def _photo_neuve(self, row):
        """The parcel's last photo when it is newer than the one validated (or none was), else None."""
        p, v = self._photo(row["e1"]), self._photo_validee(row["e1"])
        return p if p is not None and (v is None or p["id"] > v["id"]) else None

    def _reprise(self, row) -> bool:
        """Validated, photographed again since (a retake on its green screen, a correction) and « Valider »
        would take the new photo: Catherine still has the old one (bench-states#8: left without a word, the
        new photo never reached her). Only while « Valider » would go through, so asking never leaves a
        parcel with no way out (a retake Jay's change made stale leaves as before: his band reopens it)."""
        return (row is not None and row["e7"] is not None and self._photo_neuve(row) is not None
                and self._validable(row))

    def _pas_valide(self, row) -> bool:
        """Photographed and never validated: no journal row, no photo in Drive, never in Catherine's
        queue. 458910 and 458922 were left so by « Passer au bac X ? » › Oui (2026-10-12). A retake not
        validated is asked the same way (_reprise)."""
        if row is None:
            return False
        return self._photo(row["e1"]) is not None if row["e7"] is None else self._reprise(row)

    def _dire_pas_valide(self, row, duree: float = FLASH_S) -> None:
        self._flasher(f"Colis {row['e1']} pas validé : validez-le, ou « Ne part pas aujourd'hui »"
                      if row["e7"] is None else
                      f"Nouvelle photo du colis {row['e1']} pas validée : validez-la, sinon Catherine garde"
                      " la première", duree)

    def _validable(self, row) -> bool:
        """valider() would record the open parcel: every line ticked, counted, a photo still good for
        what goes in, and the label still when one is awaited. valider()'s checks, without its words."""
        photo = self._photo_vue(row)
        return (photo is not None and photo["sans_etiquette"] != 2 and self._tout_coche(row)
                and (self.mode != "ouverte" or self._compte_fait(row)))

    def quitter(self) -> dict:
        """"Retour au scan": the open parcel closes and nothing is recorded. Its ticks and photo
        are in the database, so scanning its bin again picks it up where it was. One photographed
        and not validated is never left that way: the tablet asks first (etat "avertir")."""
        with self.lock:
            row = self._ouverte()
            if self.mode == "ouverte" and self._pas_valide(row):
                self.retour = True
                # the tablet asks; a page loaded before this version only shows this
                self._dire_pas_valide(row)
            elif self.mode == "correction" and not self.retour and self._reprise(row):
                # its new photo not validated: said once, « Retour au scan » again leaves it (bench-states#8)
                self.retour = True
                self._flasher(f"Nouvelle photo du colis {row['e1']} pas validée : « Valider la photo »,"
                              " ou « Retour au scan » encore pour la laisser", 8.0)
            elif self.mode in ("ouverte", "correction"):
                self._fermer()
            return self._change()

    def basculer(self, oui: bool, valider: bool = False) -> dict:
        """The answer to "Passer au bac X ?". Yes: this parcel is left as it is, X opens. No, or
        « Continuer ce colis »: the question goes (the Retour au scan one too), the parcel stays.
        A parcel photographed and not validated is never left as it is (458910, 458922: Catherine
        never got them): `valider` = « Valider puis passer au bac X », the same checks and records
        as « Valider la photo », then X opens; refused, its words are said and the question stays.
        Never validated by itself: that skips the packer's look at the photo and would send parcels
        held back on purpose (458527, a failed carrier label). « Ne part pas aujourd'hui »: ne_part_pas."""
        with self.lock:
            code = self.bascule
            if not (oui and code and self.mode == "ouverte"):
                self.bascule, self.retour = None, False
                return self._change()
            row, fait = self._ouverte(), None
            if self._pas_valide(row):
                if not valider:   # « Oui » from a page loaded before this version: said, never a silent drop
                    self.bascule = None
                    self._dire_pas_valide(row, 8.0)
                    return self._change()
                self.valider()
                if self._pas_valide(self._row(row["e1"])):   # refused (a retake already has its e7)
                    return self._change()
                fait = row
            self._fermer()
            if fait is not None:   # no green screen on the way: its sack is said on X's screen
                self._flasher(f"Colis {fait['e1']} validé : déposez-le dans le sac {fait['e2']}", 8.0, info=True)
        return self.scan(code, interne=True)   # outside the lock: scan takes it, and may print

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
        Yesterday's orders carry yesterday's day and drop out by themselves, but for the work an earlier
        day left unfinished (_reporter)."""
        return datetime.fromtimestamp(self.now()).toordinal()

    def _seuil(self) -> str:
        """"YYYY-MM-DD" of the oldest day whose unfinished work still counts (REPORT_JOURS)."""
        return datetime.fromordinal(self._lot() - REPORT_JOURS).strftime("%Y-%m-%d")

    def _reporter(self) -> None:
        """The day turn (13 Oct: 458910 and 458922, photographed on the 12th and never validated, were in no
        list and opened by nothing). Brings into today's lot what an earlier day of the last REPORT_JOURS
        left unfinished, so every list of the day has it until it is done: a parcel photographed and not
        validated (oubliés, pas validés, its number opens it), one validated and not answered by Catherine
        (her queue, « À garder »: also one validated after midnight), one she sent back and nobody
        corrected (the red band), one set aside today (the 18h recap), one waiting for a missing bag (« Manquant »:
        its bin or its number opens it, 2026-10-27). Under the lock, at every reading of
        the day's lists; a look only, unless the day or the data changed. Nothing is validated, answered
        or set aside here: the bench never decides that for the packer. Not an order set aside on an
        earlier day (it stays aside: its number reopens it, quel_bac) nor one never photographed.
        Lot 0 (its paste left the day, _remplacer) only for a parcel validated and not answered: one set
        aside yesterday, reopened by its number and validated, would else ship unchecked and unheld."""
        lot = self._lot()
        if self._reporte == (lot, self.conn.total_changes):
            return
        seuil = self._seuil()
        # +lot: nearly every row of the history is an earlier lot, and walking ix_poste_commandes_lot for all of
        # them was slower than the plain scan (2.9 against 1.8 ms at 9 000 orders, review 2026-11-03)
        ou = ("+lot < ? AND ("
              "(lot > 0 AND e7 IS NULL AND e10 IS NULL AND e1 IN"
              " (SELECT e1 FROM poste_photos WHERE de IS NULL AND prise >= ?))"
              " OR (lot > 0 AND e7 IS NULL AND e10_jour = ?)"
              " OR (e7 IS NOT NULL AND e8 IS NULL AND file_t >= ?)"
              " OR (lot > 0 AND e8 = ? AND e8_a >= ?)"
              " OR (lot > 0 AND e7 IS NULL AND e10 IS NULL AND manquant_jour >= ?))")
        args = (lot, seuil, self._jour(), seuil, ERREUR, seuil, seuil)
        if self.conn.execute(f"SELECT 1 FROM poste_commandes WHERE {ou} LIMIT 1", args).fetchone() is not None:
            try:
                with self.conn:
                    self.conn.execute(f"UPDATE poste_commandes SET lot=? WHERE {ou}", (lot, *args))
            except sqlite3.OperationalError as e:
                # another writer held the database past its wait (db.connect): etat() and controle_etat() are
                # GETs, a 500 there freezes both screens. Skipped this time, _reporte left as it was, so the
                # next call (a push, a look) carries the work over. A log it cannot write loses the line only
                with contextlib.suppress(Exception):
                    print(f"[cbdoo] report du jour remis au prochain appel : base occupée ({e})", flush=True)
                return
        self._reporte = (lot, self.conn.total_changes)

    def _connu(self, code: str) -> bool:
        """A bin of the day's orders. Not one only a parcel packed on an earlier day knows (yesterday's
        waiting for Catherine, _reporter, or yesterday's paste read again this morning): its bin was freed
        at the packing, and it may be a new paste's not read yet, so the scan reads the sheet."""
        self._reporter()   # the scan's first look: an earlier day's parcel in this bin is today's
        jour = self._jour()
        return self.conn.execute(
            "SELECT 1 FROM poste_commandes WHERE e4=? AND lot=?"
            " AND (e7 IS NULL OR substr(e7, 1, 10)=? OR substr(file_t, 1, 10)=?)",
            (code, self._lot(), jour, jour)).fetchone() is not None

    def compter(self, n: int) -> dict:
        """"Nombre de produit ?" (Lukas, 2026-09-24), asked LAST (Saad, 2026-09-26): once every
        line is ticked, the packer counts the bags in the bin, a box being one and a gift one.
        Wrong: recount. Wrong twice: the photo is allowed anyway with the gap in red, since a
        bag is then really missing or extra and Catherine sees it on the photo."""
        with self.lock:
            row = self._ouverte()
            if (row is None or self.mode != "ouverte" or self._compte_fait(row)
                    or not self._tout_coche(row)):
                return self.etat()
            self.compte["essais"] += 1
            if n == self._attendu(row):
                self.compte["fait"] = True
            elif self.compte["essais"] >= 2:
                self.compte.update(fait=True, ecart={"compte": n, "attendu": self._attendu(row)})
            else:
                # ponytail: a photo taken during the count (pedale) is only said stale here, never refused;
                # Catherine checks it against the list. Refuse it if wrong bins start reaching her
                self._flasher(f"{n} ne correspond pas : recomptez les produits du bac"
                              + (", puis reprenez la photo (pédale)" if self._photo_vue(row) is not None else ""))
            return self._change()

    def recompter(self) -> dict:
        """A touch on the red « Compté 9, attendu 4 » (Lukas, 2026-10-13): the count asked again, two tries
        again. Only before the photo, as the red band itself: after it, the photo shows what is in."""
        with self.lock:
            row = self._ouverte()
            if (row is None or self.mode != "ouverte" or not self.compte or not self.compte.get("ecart")
                    or self._photo_vue(row) is not None):
                return self.etat()
            self.compte = {"essais": 0, "fait": False, "ecart": None}
            return self._change()

    def _compte_fait(self, row) -> bool:
        # an order read before this version has no count: it goes straight to the list
        return row["attendu"] is None or not self.compte or self.compte["fait"]

    def coche(self, i: int) -> dict:
        """Line i of the list the tablet shows (etat, _liste): the export's lines, then Jay's."""
        with self.lock:
            row = self._ouverte()
            if row is None or self.mode not in ("ouverte", "correction"):
                return self.etat()
            liste = self._liste(row)[0]
            if not 0 <= i < len(liste):
                raise StationError(f"Ligne {i} inconnue")
            l = liste[i]
            # in correction the list is read-only, as in the mockup, but for what Jay changed after the
            # packing; a line he removed has nothing to tick
            if l["cle"] is None and (l["sav"] == "retrait" or l.get("titre") or self.mode == "correction"):
                return self.etat()
            # every write commits or rolls back on its own (2026-10-07): a write that failed left the
            # connection inside its transaction, and every later one failed until a restart
            with self.conn:
                if l["cle"] is None:
                    coches = json.loads(row["coches"])
                    coches[l["i"]] = not coches[l["i"]]          # a second touch unticks
                    self.conn.execute("UPDATE poste_commandes SET coches=? WHERE e1=?",
                                      (json.dumps(coches), row["e1"]))
                else:   # his line, ticked by its key (a bag of his taken out of the bin leaves the list)
                    faits = json.loads(row["sav_coches"] or "{}")
                    if faits.pop(l["cle"], None) is None:
                        faits[l["cle"]] = [l["nom"], l["var"], l["cadeau"]]
                    self.conn.execute("UPDATE poste_commandes SET sav_coches=? WHERE e1=?",
                                      (json.dumps(faits, ensure_ascii=False), row["e1"]))
            return self._change()

    def imprimer_sav(self, i: int, imprimer: Callable[[str, str, str, str], dict], pour: str | None = None) -> dict:
        """« Imprimer l'étiquette » on line i, a bag Jay added after the export, or one the export's note
        added (_de_la_note, Lukas 2026-10-20): one doypack sticker
        through « Imprimer une étiquette produit »'s own code, imprimer(name, grams, bin, order)
        (api._imprimer_unique). Outside the lock: the product base is a Google read. Never by itself. A
        second tap prints nothing while the first is on its way, however long Google takes, nor within
        IMPRIME_S of it coming out (the tablet gives up waiting at 30 s: two stickers, 2026-10-08; with two
        slow Sheets requests the first came out after a 60 s guard counted from the tap, network#3); a
        failed print can be tried again. `pour`: the parcel on the tablet's screen (_plus_ouvert)."""
        with self.lock:
            refus = self._plus_ouvert(pour)
            if refus is not None:
                return refus
            row = self._ouverte()
            if row is None or self.mode not in ("ouverte", "correction"):
                return self.etat()
            liste = self._liste(row)[0]
            if not 0 <= i < len(liste) or not (liste[i]["sav"] == "ajout" or liste[i].get("imprimable")):
                raise StationError(f"Ligne {i} : pas un sachet de la note")
            a, e1 = liste[i], row["e1"]
            # a note's bag says NT, a gift CADEAU: « CADEAU NT B12 » (zpl._champ, Lukas 2026-10-20)
            e4 = row["e4"] + ".nt" + (button.GIFT if a["cadeau"] else "")
            if a["g"] is None:
                self._flasher(f"« {a['nom']} » sans grammage : pas d'étiquette, à faire à la main", 8.0)
                return self._change()
            cle = (e1, a["cle"] or f"n|{a['i']}")   # an export line the note added has no tick key
            t = self._imprimes.get(cle, float("-inf"))
            if t == EN_ROUTE:
                self._flasher("Étiquette encore en route : attendez qu'elle sorte de l'imprimante", 8.0)
                return self._change()
            if self.now() - t < IMPRIME_S:
                self._flasher("Étiquette déjà envoyée : regardez l'imprimante avant de réimprimer", 8.0)
                return self._change()
            self._imprimes[cle] = EN_ROUTE
        try:
            r = imprimer(a["nom"], f"{a['g']:g}", e4, e1)
        except Exception as e:                          # noqa: BLE001  said on the tablet, never a 500
            r = {"ok": False, "problems": [f"{type(e).__name__}: {e}"]}
        with self.lock:
            if r.get("ok"):
                self._imprimes[cle] = self.now()        # the minute counts from the sticker out, not the tap
                self._flasher(f"Étiquette imprimée : {a['nom']} {a['var']}", 8.0, info=True)
                return self._change()
            self._imprimes.pop(cle, None)
            if r.get("inconnu"):
                self._flasher(f"« {a['nom']} » n'est pas dans la base produit : pas d'étiquette, à faire à la main", 8.0)
            else:
                self._flasher("Étiquette non imprimée : " + " ".join(r.get("problems") or ["?"]), 8.0)
            return self._change()

    def reimprimer_transporteur(self, imprimer: Callable[[str], dict], pour: str | None = None) -> dict:
        """« Réimprimer l'étiquette transporteur » on the tablet (Lukas, 2026-10-14: "when there is a problem,
        so we can print it from tablette"): the open parcel's carrier label, ALREADY MADE, out again on the
        EXPÉDITION printer. imprimer(order) is « Étiquettes du jour »'s own reprint (api._reimprimer_transporteur),
        never a booking: {"pas_faite": True} = none made yet, said, and made there. Outside the lock: the shop
        and the sheet take seconds. `pour`: the parcel on the tablet's screen (_plus_ouvert). As imprimer_sav
        (two stickers, 2026-10-08): a second tap, from any screen, prints nothing while the first is on its
        way, however long the shop takes (the tablet gives up at 60 s), nor within IMPRIME_S of it coming
        out (review 2026-10-14); a failed one can be tried again at once."""
        with self.lock:
            refus = self._plus_ouvert(pour)
            if refus is not None:
                return refus
            row = self._ouverte()
            if row is None or self.mode not in ("ouverte", "correction"):
                return self.etat()
            e1 = row["e1"]
            cle = (e1, "transporteur")   # never a line's key: those have a "|" (imprimer_sav)
            t = self._imprimes.get(cle, float("-inf"))
            if t == EN_ROUTE:
                self._flasher("Étiquette transporteur encore en route : attendez qu'elle sorte de l'imprimante", 8.0)
                return self._change()
            if self.now() - t < IMPRIME_S:
                self._flasher("Étiquette transporteur déjà envoyée : regardez l'imprimante avant de réimprimer", 8.0)
                return self._change()
            self._imprimes[cle] = EN_ROUTE
        try:
            r = imprimer(e1)
        except Exception as e:                          # noqa: BLE001  said on the tablet, never a 500
            r = {"ok": False, "problems": [f"{type(e).__name__}: {e}"]}
        with self.lock:
            if r.get("ok"):
                self._imprimes[cle] = self.now()        # the minute counts from the label out, not the tap
                self._flasher(f"Étiquette transporteur de la commande {e1} réimprimée", 8.0, info=True)
                return self._change()
            self._imprimes.pop(cle, None)
            if t != float("-inf"):                      # one came out before: the next scan must not print it again
                self._imprimes[cle] = t
            if r.get("pas_faite"):
                self._flasher(RENVOI_SANS_PDF.format(e1=e1) if r.get("renvoi") else
                              f"Pas encore d'étiquette transporteur pour la commande {e1} : faites-la depuis"
                              " « Étiquettes du jour »", 8.0)
            else:
                self._flasher("Étiquette transporteur non réimprimée : " + " ".join(r.get("problems") or ["?"]), 8.0)
            return self._change()

    def camera(self, b: dict) -> dict | None:
        """camera_lire, then the tablet's « La caméra lit… » (Lukas, 2026-11-13: the packer must see it is
        scanning before the first bag reads): each frame is noted, and said when the codes in view change,
        when frames start, and every LECTURE_S while they come (the tablet hides it after that without one)."""
        with self.lock:   # noted first, so the state camera_lire answers with already says it
            # the morning check's QR step (guard 7, only with matin_qr on): any code read in a frame passes it
            if (self.matin is not None and self.matin["etapes"]["qr"] is False
                    and (b.get("commandes") or b.get("etrangers"))):
                self._matin_t1 = self._matin_t1 or self.now()
                self.matin["etapes"]["qr"] = True
                self._matin_voir()
                self._change()
            row = self._ouverte()
            if row is None or self.mode != "ouverte" or not self.camera_on():
                self.lecture = None
                return self.camera_lire(b)
            n, t, avant = sum(len(c["codes"]) for c in b["commandes"].values()), self.now(), self.lecture
            dire = (avant is None or avant["e1"] != row["e1"].upper() or avant["n"] != n
                    or t - avant["pousse"] >= LECTURE_S)
            self.lecture = {"e1": row["e1"].upper(), "t": t, "n": n, "pousse": t if dire else avant["pousse"]}
            r = self.camera_lire(b)
            if r is None and dire:   # pushed only: what camera_lire returns stays "something about the bags changed"
                self._change()
            return r

    def camera_lire(self, b: dict) -> dict | None:
        """What the laptop camera read on the bench (qrcam.bilan of one frame). Each bag seen ticks the
        line of its product and weight, so what stays unticked on the tablet is what is missing, and a
        bag of this order that matches no line is said. Bags add up over the frames, so one the packer
        covers later still counts. A line with no weight (a grinder) has no QR: ticked by hand, and the
        count stays for the hand too. Every line ticked, every bag of the labels seen and nothing wrong
        seen for CAMERA_STABLE_S (a last bag may still be coming): the count is done, the packer goes
        straight to the photo. Anything wrong (a bag of another
        order, a product with no line left, one sticker twice) leaves that count to the packer. Returns
        the state only when something changed: the laptop sends several frames a second and the tablet
        must not flicker. An order Jay changed after the export is never closed this way: his bags carry
        no QR of the order. With camera_demande on (Lukas, 2026-11-13) the camera ticks nothing and closes
        nothing: the packer ticks every line by hand on the same screen of crosses, each line the camera
        saw marked beside its box (etat's camera "lignes"), and all it finds wrong is still said."""
        if not self.camera_on():
            return None
        with self.lock:
            row = self._ouverte()
            if row is None or self.mode != "ouverte":
                return None
            e1 = row["e1"].upper()
            en_attente = self.qr is not None and self.qr["e1"] == e1 and self.qr["stable"] is not None
            if self._tout_coche(row) and not en_attente:
                return None
            if self.qr is None or self.qr["e1"] != e1:
                # vus: {bag: its product}; faux: bags that keep the count for the hand; ecart: the total said;
                # stable: since when everything is seen and right; a_cocher: bags seen, their line not ticked yet
                self.qr = {"e1": e1, "vus": {}, "autres": set(), "faux": set(), "total": None, "ecart": None,
                           "stable": None, "a_cocher": set()}
            q = self.qr
            mesure = lambda: (len(q["vus"]), len(q["autres"]), len(q["faux"]))  # noqa: E731
            avant = mesure()
            for autre in sorted(set(b["commandes"]) - {e1} - q["autres"]):
                q["autres"].add(autre)
                self._flasher(f"Sachet de la commande {autre} : il n'est pas de ce colis !")
            n, mien, neufs = sum(1 for c in self._codes_camera(row) if c), b["commandes"].get(e1), {}
            if mien and mien["n"] != n:           # said once; those bags stay unread, a stray old sticker costs nothing
                if q["ecart"] != mien["n"]:
                    q["ecart"] = mien["n"]
                    self._flasher(f"Les étiquettes disent {mien['n']} sachets, la commande en a {n} :"
                                  " vérifiez à la main")
                    return self._change()
            elif mien:
                neufs = {k: c for k, c in mien["codes"].items() if k not in q["vus"]}
                q["vus"].update(neufs)
                q["a_cocher"] |= set(neufs)
                q["total"] = mien["n"]
                for k in mien["doublons"]:
                    if k not in q["faux"]:
                        q["faux"].add(k)
                        self._flasher(f"Sachet {k}/{mien['n']} vu deux fois : une étiquette en double ?"
                                      " Vérifiez à la main")
            if self.camera_demande():
                # Lukas, 2026-11-13: the packer ticks every line himself, the camera marks what it saw ("lignes" in
                # etat) and still says a bag with no open line left in this order, once, as _cocher_vus does
                if neufs:
                    retraits = self._liste(row)[1]["retraits"]
                    lignes = Counter(c for i, c in enumerate(self._codes_camera(row)) if c and i not in retraits)
                    vus = Counter(c for k, c in q["vus"].items() if k not in neufs)
                    for k, c in sorted(neufs.items()):
                        vus[c] += 1
                        if vus[c] > lignes[c]:
                            q["faux"].add(k)
                            self._flasher(f"Sachet {k}/{q['total']} : ce produit n'est pas (ou plus) dans cette"
                                          " commande, vérifiez à la main")
                change = mesure() != avant or q["stable"] is not None   # switched on in the last seconds: the hand counts
                q["stable"] = None
                return self._change() if change else None
            change = mesure() != avant
            if q["a_cocher"]:
                self._cocher_vus(row, q)
                change = True
            if not change and q["stable"] is None:
                return None
            if not self._camera_pret(q):
                change = change or q["stable"] is not None
                q["stable"] = None
            elif q["stable"] is None:
                q["stable"], change = self.now(), True
            elif self.now() - q["stable"] >= CAMERA_STABLE_S:
                self.compte.update(fait=True, ecart=None)
                q["stable"], change = None, True
            return self._change() if change else None

    def _codes_camera(self, row) -> list:
        """Each line's QR product; None for a box's own label and for a line that carries no QR."""
        titres = _titres(row)
        return [None if i in titres else _code_ligne(l) for i, l in enumerate(json.loads(row["lignes"]))]

    @staticmethod
    def _tous_vus(q: dict) -> bool:
        return bool(q["total"]) and set(q["vus"]) >= set(range(1, q["total"] + 1))

    def _cocher_vus(self, row, q: dict) -> None:
        """The bags seen and not yet applied tick the line of their product."""
        neufs = {k: q["vus"][k] for k in q["a_cocher"]}
        coches, retraits = json.loads(row["coches"]), self._liste(row)[1]["retraits"]
        ouvertes = [None if i in retraits else c for i, c in enumerate(self._codes_camera(row))]   # Jay took those out
        lignes, faits = Counter(c for c in ouvertes if c), Counter(c for c, x in zip(ouvertes, coches) if c and x)
        vus = Counter(c for k, c in q["vus"].items() if k not in neufs)
        for k, c in sorted(neufs.items()):
            vus[c] += 1
            if vus[c] > lignes[c]:
                q["faux"].add(k)
                self._flasher(f"Sachet {k}/{q['total']} : ce produit n'est pas (ou plus) dans cette commande,"
                              " vérifiez à la main")
            elif faits[c] < vus[c]:       # a line ticked by hand already stands for its bag
                coches[next(i for i, a in enumerate(ouvertes) if a == c and not coches[i])] = True
                faits[c] += 1
        with self.conn:
            self.conn.execute("UPDATE poste_commandes SET coches=? WHERE e1=?", (json.dumps(coches), row["e1"]))
        q["a_cocher"] = set()

    def _camera_pret(self, q: dict) -> bool:
        """Every bag seen, every line ticked, nothing wrong: the count needs no hand."""
        row = self._ouverte()
        titres, (liste, s) = _titres(row), self._liste(row)
        sans_qr = any(c is None and i not in titres for i, c in enumerate(self._codes_camera(row)))
        return (self.compte is not None and not self.compte["fait"] and not sans_qr and not q["autres"]
                and not q["faux"] and q["ecart"] is None and self._tous_vus(q)
                and all(l["coche"] for l in liste) and not s["lignes"] and not any(l["sav"] for l in liste))

    def _lignes_camera(self, row, retraits: dict) -> list[int]:
        """The lines the camera saw (Lukas, 2026-11-13: « 📷 vu » beside the box): each bag seen stands for one
        open line of its product, in list order; a box's label and a line Jay removed are none."""
        vus, out = Counter(self.qr["vus"].values()), []
        for i, c in enumerate(self._codes_camera(row)):
            if c and i not in retraits and vus[c]:
                vus[c] -= 1
                out.append(i)
        return out

    def pedale(self, jpeg: bytes, apercu: bytes | None = None, etiquette: bytes | None = None,
               etiquette_apercu: bytes | None = None, etiquette_manque: bool | str = False,
               suite_etiquette: bool = False) -> dict:
        """`apercu` is the laptop's light copy (~300 KB) of the same still, for the screens.
        `etiquette` is the second camera's still of the shipping label, taken by the same press
        (2026-10-04), kept beside the parcel photo for Catherine. A bad label still never costs
        the parcel photo: it is said, and the pedal can be pressed again.
        Taken during « Nombre de produit ? » too (Lukas, 2026-10-27: "the worker do not have to wait the
        picture"): the tablet shows it once the count is done, « Valider » still waits for the count."""
        with self.lock:
            self.pedale_t = self.now()   # the status bar's « Pédale » (guard 3), whatever the press gives
            row = self._ouverte()
            if row is None or self.mode not in ("ouverte", "vert", "correction"):
                return self.etat()
            # the photo first if he likes (Saad, 2026-11-17: "he takes the picture first, no need to check the boxes
            # first"): « Valider » still wants every line ticked and the count. A correction keeps the order: its new
            # photo is the proof Jay's bag went in
            if self.mode == "correction" and not self._tout_coche(row):
                self._flasher("Validez les produits de la commande d'abord !")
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
                # the note it is taken under: Jay changing the order after it wants another (_photo_vue)
                cur = self.conn.execute("INSERT INTO poste_photos (e1, fichier, prise, note) VALUES (?, ?, ?, ?)",
                                        (row["e1"], fichier, self._heure(), _note(row)))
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
        if raison == "reglage":   # no label camera chosen on the laptop: pressing again changes nothing (T57)
            self.conn.execute("UPDATE poste_photos SET sans_etiquette=3 WHERE id=?", (photo_id,))
            self._flasher("Pas de photo de l'étiquette : caméra de l'étiquette pas choisie (ou la même que celle du colis). "
                          "Sur le portable, « Vérifier les appareils » : choisissez la 2e caméra, puis rouvrez "
                          "« Poste d'expédition »", 10.0)
            return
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
            self.pedale_t = self.now()
            row = self._ouverte()
            if row is None or self.mode not in ("ouverte", "vert", "correction"):
                return self.etat()
            photo = self._photo_vue(row)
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
            photo = self._photo_vue(row) if row is not None else None
            if row is None or self.mode not in ("ouverte", "correction") or not self._tout_coche(row):
                return self.etat()
            if photo is None:   # none, one taken before Jay changed what goes in (the tablet hides it), or
                p = self._photo(row["e1"])   # in correction none taken since its validation
                if p is None:
                    return self.etat()
                jay = p["note"] is not None and _dans(row, p["note"]) != _dans(row, row["note_site"])
                self._flasher("Comptez les produits du bac d'abord !" if self.mode == "ouverte" and not
                              self._compte_fait(row) else "Reprenez la photo : Jay a modifié la commande" if jay
                              else "Correction : prenez une nouvelle photo (pédale), puis validez")
                return self._change()
            if photo["sans_etiquette"] == 2:   # Catherine gets both photos, or a label camera said broken
                self._flasher("Appuyez encore sur la pédale : il manque la photo de l'étiquette")
                return self._change()
            if self.mode == "ouverte" and not self._compte_fait(row):   # Jay changed it after the photo
                self._flasher("Comptez les produits du bac d'abord !")
                return self._change()
            correction = self.mode == "correction"
            # "Corrigé" and the front of Catherine's queue only for a parcel she sent back; a
            # packer's own retake just goes back into her queue with its new photo. Sent back is sent
            # back whatever the screen: retaken from its green screen after her « Erreur », or retaken
            # again once Corrigé and not answered yet, it stays Corrigé with her note (bench-states#7)
            renvoye = 1 if row["corrige"] or row["e8"] == ERREUR else 0
            # the note it is packed with: a later one of Jay's is a band (_apres_emballage); the ticks of
            # a correction's changes are done with, the parcel now holds them (_liste_correction)
            faits = {k: v for k, v in json.loads(row["sav_coches"] or "{}").items() if not k.startswith(("c|", "s|"))}
            # packed before 2026-10-08: its correction changed nothing of Jay's, it still holds the export's
            note = None if correction and row["note_emballe"] is None else _note(row)
            with self.conn:
                self.conn.execute("UPDATE poste_photos SET validee = (id = ?) WHERE e1=?",
                                  (photo["id"], row["e1"]))
                self.conn.execute(
                    # bande_cachee: a parcel validated again and sent back with the same words is on the list again;
                    # equipe: Catherine checks the new photo; manquant: the missing bag is in
                    "UPDATE poste_commandes SET e7 = COALESCE(e7, ?), e8 = NULL, e8_a = NULL, bande_cachee = NULL, equipe = NULL,"
                    " manquant = NULL, manquant_jour = NULL, file_t = ?, prio = ?, corrige = ?, note_emballe = ?,"
                    " sav_coches = ? WHERE e1=?",
                    (self._heure(), self._heure(), renvoye, renvoye, note,
                     json.dumps(faits, ensure_ascii=False) if faits else None, row["e1"]))
            self._journal(self._row(row["e1"]), EXPEDIE, photo["fichier"])
            self.bascule, self.retour = None, False   # « Valider » from the Retour au scan question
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
            # « Produit manquant » names the bags not ticked (Michal, 2026-10-26: it "doesn't say which product")
            manque = _manquants(self._liste(row)[0]) if raison == RAISONS[0] else []
            texte = f"{raison} : {', '.join(manque)}" if manque else raison
            with self.conn:
                self.conn.execute("UPDATE poste_commandes SET e10=?, e10_jour=? WHERE e1=?",
                                  (texte, self._jour(), row["e1"]))
            if raison == A_LA_MAIN:     # sent by hand: the journal says so, with its photo if one was taken
                photo = self._photo(row["e1"])
                self._journal(row, A_LA_MAIN, photo["fichier"] if photo else None)
            else:
                self._journal(row, NEPART, raison=texte)
            # chosen on « Passer au bac X ? » for a parcel photographed and not validated: X opens next
            code = self.bascule
            self.mode, self.cur, self.bascule, self.retour = "scan", None, None, False
            if code is None:
                return self._change()
        return self.scan(code, interne=True)   # outside the lock, as basculer

    def manquant(self) -> dict:
        """« Manquant », top right of the order (Michal, 2026-10-26), after « <produit> manquant ? » › Oui: the
        packer ticked every bag he has, so the missing ones are the lines not ticked. Not « Ne part pas »: the
        order stays in its bin and in the day's count, its ticks kept; the bench goes back to the scan. Its bin
        scanned later in the day opens it where it was (_par_bac): the missing bag ticked, counted, photographed
        and validated as ever. The day's list says « Objet manquant : <produit> » meanwhile (pas_valides)."""
        with self.lock:
            row = self._ouverte()
            if row is None or self.mode != "ouverte" or row["e7"]:
                return self.etat()
            manque = _manquants(self._liste(row)[0])
            if not manque:
                self._flasher("Tout est coché : rien ne manque")
                return self._change()
            with self.conn:
                self.conn.execute("UPDATE poste_commandes SET manquant=?, manquant_jour=? WHERE e1=?",
                                  (", ".join(manque), self._jour(), row["e1"]))
            self._fermer()
            self._flasher(f"Commande {row['e1']} : {', '.join(manque)} manquant, la commande reste dans le bac {row['e4']}",
                          8.0, info=True)
            return self._change()

    def parti_a_la_main(self, e1: str) -> dict:
        """« Parti à la main » straight from the « Pas validés » list (Saad, 2026-10-13: the reason inside
        « Ne part pas aujourd'hui » was not found). The same record as that reason: the journal says sent by
        hand with its photo, the parcel leaves the list. Only a parcel that list shows; the one open on the
        bench goes through its own screen."""
        with self.lock:
            if e1 not in {o["e1"] for o in self._oublies()}:
                self._flasher(f"Commande {e1} : plus dans les pas validés")
                return self._change()
            row = self._row(e1)
            with self.conn:
                self.conn.execute("UPDATE poste_commandes SET e10=?, e10_jour=? WHERE e1=?",
                                  (A_LA_MAIN, self._jour(), e1))
            photo = self._photo(e1)
            self._journal(row, A_LA_MAIN, photo["fichier"] if photo else None)
            self._flasher(f"Commande {e1} : notée partie à la main", info=True)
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
                self.retour = False
            for (f,) in self.conn.execute("SELECT fichier FROM poste_photos WHERE e1=?", (e1,)).fetchall():
                for nom in (f, _apercu(f), _carte(f)):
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
        self._reporter()
        f = self._file()
        return f[0] if f else None

    def _ctrl_suivant(self, row) -> None:
        """The checklist starts again whenever the parcel at the head changes, or its validated photo does:
        validated again while it waits for her (a retake, a correction of Jay's change), her answers so far
        were about a photo she no longer sees, and her OK landed on one she never checked (bench-states#3)."""
        e1 = row["e1"] if row is not None else None
        p = self._photo_validee(e1) if e1 is not None else None
        photo = p["id"] if p is not None else None
        if (self.ctrl["e1"], self.ctrl["photo"]) != (e1, photo):
            self.ctrl = {"e1": e1, "photo": photo, "etape": 0, "erreur": False, "sel": [], "note": ""}

    def controle_etat(self) -> dict:
        with self.lock:
            self._reporter()   # her queue keeps yesterday's parcels she has not answered
            file = self._file()
            row = file[0] if file else None
            self._ctrl_suivant(row)
            colis = None
            if row is not None:
                photo = self._photo_validee(row["e1"])
                lignes, etapes = _controle(row), _etapes(row)
                # back after her « Erreur »: her note and the products she picked are shown again, so she
                # checks what was corrected (Catherine, 2026-10-12: she re-ticked everything blind)
                if row["corrige"]:
                    pris = set(json.loads(row["e9_sel"] or "[]"))
                    for st in etapes[3:]:
                        if _nom_ligne(lignes[st["i"][0]]) in pris:
                            st.update(n="vous l'aviez signalé", signale=True)
                colis = {"e1": row["e1"], "e2": row["e2"], "e4": row["e4"], "corrige": bool(row["corrige"]),
                         "e9": (row["e9"] or "") if row["corrige"] else "",
                         **self._photos(photo),   # light copies; the originals for her zoom
                         # as packed, Jay's changes in (sav "ajout"); her picks index into this list
                         "lignes": [{"nom": n, "var": v, "cadeau": g, "sav": k} for n, v, g, k in lignes],
                         # Jay's lines after the export, as packed: a bag he removed is off her list,
                         # this says why (the tablet's band, same words)
                         "sav": _vue_emballe(row)[1]["lignes"],
                         "etapes": etapes}
            erreurs = [{"e1": r["e1"], "e2": r["e2"], "e4": r["e4"], "e9": r["e9"], "corrige": bool(r["corrige"])}
                       for r in self.conn.execute(
                           "SELECT * FROM poste_commandes WHERE lot=? AND e8='Erreur' ORDER BY e8_a",
                           (self._lot(),))]
            # equipe: the team's OK, not hers (regler, controler_jour): her page says so
            faits = [{"h": r["e8_a"], "e1": r["e1"], "e2": r["e2"], "e4": r["e4"], "r": r["e8"],
                      "note": (r["e9"] or "") if r["e8"] == ERREUR else "", "equipe": r["equipe"]}
                     for r in self.conn.execute(
                         "SELECT * FROM poste_commandes WHERE lot=? AND e8 IS NOT NULL"
                         " ORDER BY e8_a DESC", (self._lot(),))]
            # the next parcel's photo, loaded by her page before she gets there
            nxt = self._photos(self._photo_validee(file[1]["e1"])) if len(file) > 1 else {}
            return {"attente": len(file), "colis": colis, "suivante": nxt.get("photo"),
                    "suivante_etiquette": nxt.get("photo_etiquette"), "etape": self.ctrl["etape"],
                    "erreur": self.ctrl["erreur"], "sel": list(self.ctrl["sel"]),
                    "note": self.ctrl["note"], "en_erreur": erreurs, "journal": faits,
                    "fin_journee": self._fin_du_jour()}

    def controle_vu(self) -> None:
        """Her page asked for its state (GET /controle/etat): the bench says when it stops asking."""
        with self.lock:
            self._vue = self.now()

    def _veille(self) -> dict | None:
        """Catherine's page silent VEILLE_S or more while parcels wait for her (9 Oct: her link was
        down all morning and nobody knew). "depuis" in minutes, None = not once since the station
        started; None when all is well."""
        attente = len(self._file())
        depuis = self._demarre if self._vue is None else self._vue
        if not attente or self.now() - depuis < VEILLE_S:
            return None
        return {"depuis": None if self._vue is None else int((self.now() - self._vue) // 60),
                "attente": attente}

    # -- « Fin de journée » (Michal, 2026-10-12): the team says the last parcel is packed -------

    def fin_journee(self, forcer: bool = False) -> dict:
        """Catherine's page then says no more parcels are coming today. Orders of the day not
        validated yet, sent back by her and not corrected, or packed then changed by Jay (the
        tablet's icon list) are named first and closing waits for « Oui » (forcer). Nothing is
        validated or set aside here: the bench never decides that for the packer."""
        with self.lock:
            self._reporter()
            lot, jour = self._lot(), self._jour()
            restes = [{"e1": r["e1"], "e4": r["e4"]} for r in self.conn.execute(
                "SELECT e1, e4, e10, e10_jour FROM poste_commandes WHERE lot=? AND e7 IS NULL ORDER BY e4",
                (lot,)) if not (r["e10"] and r["e10_jour"] == jour)]
            corriger = [{"e1": r["e1"], "e4": r["e4"]} for r in self.conn.execute(
                "SELECT e1, e4 FROM poste_commandes WHERE lot=? AND e8=? ORDER BY e4", (lot, ERREUR))]
            # the same parcels as Jay's bands in etat()
            jay = [{"e1": r["e1"], "e4": r["e4"]} for r in self.conn.execute(
                "SELECT * FROM poste_commandes WHERE lot=? AND e7 IS NOT NULL AND note_emballe IS NOT NULL"
                " AND note_site IS NOT NULL AND note_site != note_emballe AND (e8 IS NULL OR e8 != ?)"
                " ORDER BY e4", (lot, ERREUR)) if self._apres_emballage(r)]
            if (restes or corriger or jay) and not forcer:
                return {**self.etat(), "fin_refus": {"restes": restes, "corriger": corriger, "jay": jay}}
            commandes = [r["e1"] for r in self.conn.execute("SELECT e1 FROM poste_commandes WHERE lot=?", (lot,))]
            with self.conn:
                self.conn.execute("INSERT OR REPLACE INTO poste_jour (jour, fin, commandes) VALUES (?, ?, ?)",
                                  (jour, self._heure(), json.dumps(commandes)))
            if self.mode == "vert":
                self._fermer()        # the last green screen goes: the day is over
            return self._change()

    def rouvrir_journee(self) -> dict:
        """« Rouvrir la journée »: a tap too early, or a parcel after all."""
        with self.lock:
            with self.conn:
                self.conn.execute("DELETE FROM poste_jour WHERE jour=?", (self._jour(),))
            return self._change()

    def _fin_du_jour(self) -> str | None:
        """"HH:MM" when the team closed today, None while the day is open. A parcel validated after
        the close (a late one, a correction) or an order the close did not know (a late export)
        reopens it by itself; tomorrow has no row, so it starts open."""
        r = self.conn.execute("SELECT fin, commandes FROM poste_jour WHERE jour=?", (self._jour(),)).fetchone()
        if r is None:
            return None
        lot = self._lot()
        if self.conn.execute("SELECT 1 FROM poste_commandes WHERE lot=? AND file_t > ?",
                             (lot, r["fin"])).fetchone() is not None:
            return None
        connues = set(json.loads(r["commandes"]))
        if any(e1 not in connues for (e1,) in self.conn.execute(
                "SELECT e1 FROM poste_commandes WHERE lot=?", (lot,))):
            return None
        return r["fin"][11:16]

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
            # stopped on a product: one bag of it is pre-picked, as in the mockup
            self.ctrl["sel"] = etapes[i]["i"][:1] if ouvrir and 3 <= i < len(etapes) else []
            return self._change_ctrl()

    def ctrl_choisir(self, i: int) -> dict:
        with self.lock:
            row = self._tete()
            self._ctrl_suivant(row)
            if row is None or not self.ctrl["erreur"]:
                return self.controle_etat()
            if not 0 <= i < len(_controle(row)):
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
            # the lines she picked, by name, shown again when the corrected parcel comes back (Catherine, 2026-10-12)
            sel = (json.dumps(_choisis(_controle(row), self.ctrl["sel"]), ensure_ascii=False)
                   if verdict == ERREUR else None)
            # an OK keeps the last error note: the 18h recap lists the parcels corrected today
            with self.conn:
                self.conn.execute(
                    "UPDATE poste_commandes SET e8=?, e9=COALESCE(?, e9), e9_sel=COALESCE(?, e9_sel), e8_a=?,"
                    " corrige=? WHERE e1=?",
                    (verdict, note, sel, self._heure(), 0, row["e1"]))
            self._journal(self._row(row["e1"]), EXPEDIE, self._nom_photo(row["e1"]))
            self.ctrl = dict(CTRL_VIDE)
            return self._change_ctrl()

    def corriger(self, e1: str) -> dict:
        """The packer touches the red band, Catherine's or Jay's after the packing. The parcel
        reopens for a new photo only: its bin was freed when it was validated, so the bags are
        wherever he put them; a bag Jay added since is ticked there."""
        with self.lock:
            if self.mode in ("ouverte", "correction"):
                self._flasher("Terminez le colis en cours")
                return self._change()
            row = self._row(e1)
            if row is None or not self._reglable(row):
                return self.etat()
            self.mode, self.cur, self.label, self.bascule, self.retour = "correction", e1, None, None, False
            # nothing counted nor read here: never the gap of the parcel validated before it, nor the
            # camera's bags of its own packing (review 2026-10-08)
            self.compte, self.qr = {"essais": 0, "fait": True, "ecart": None}, None
            return self._change()

    def _bandes(self) -> list[tuple]:
        """[(row, band)]: the ⚠ list, hidden ones included. What Catherine sent back, waiting for the packer
        to touch one; the bin first, the team works by bin (Lukas, 2026-10-05: "which bin, which order, what
        problem"). One band per order: Jay's lines since the packing join hers (two whole bands pushed
        « Valider la photo » off the screen, 2026-10-08)."""
        out = [(r, {"e1": r["e1"], "e4": r["e4"], "client": r["client"] or "",
                    "e9": " ; ".join(filter(None, (r["e9"], self._jay_emballe(r)))) or r["e9"]})
               for r in self.conn.execute("SELECT * FROM poste_commandes WHERE lot=? AND e8=? ORDER BY e8_a",
                                          (self._lot(), ERREUR))]
        # a parcel packed today that Jay changed since (2026-10-08): touched, it reopens in correction
        for r in self.conn.execute(
                "SELECT * FROM poste_commandes WHERE lot=? AND e7 IS NOT NULL AND note_emballe IS NOT NULL"
                " AND note_site IS NOT NULL AND note_site != note_emballe AND (e8 IS NULL OR e8 != ?)"
                " ORDER BY e7", (self._lot(), ERREUR)):
            lignes = self._apres_emballage(r)
            if lignes:
                out.append((r, {"e1": r["e1"], "e4": r["e4"], "client": r["client"] or "", "sav": lignes,
                                # bin and order are on the line already (Lukas, 2026-10-08)
                                "e9": "Jay a modifié la commande après l'emballage : " + " ; ".join(lignes)}))
        return out

    @staticmethod
    def _cas_ouvert(row) -> bool:
        """Catherine sent it back, or it came back corrected and she has not checked it again."""
        return row["e8"] == ERREUR or (row["e7"] is not None and row["e8"] is None and bool(row["corrige"]))

    def _reglable(self, row) -> bool:
        """A case « Cas réglé » closes: hers (_cas_ouvert), or Jay's change after its packing."""
        return self._cas_ouvert(row) or bool(self._apres_emballage(row))

    def regler(self) -> dict:
        """« Cas réglé » on a parcel opened from its error (Michal, 2026-10-26: "tap an error to open its order,
        and close it from there; closing it once should remove it everywhere"), after « Confirmez-vous que ce cas
        a été réglé ? » › Oui. Her « Erreur » becomes OK, the team's (equipe), and Jay's change after the packing
        counts as packed: off the ⚠ list, « À garder » and her errors, in the sack's « contrôlés ». No new photo:
        the team settled it by hand (one taken in this correction is validated, never dropped: refused). A
        corrected parcel waiting for her second look closes the same way; one she never sent back stays hers.
        A new problem (her next « Erreur », Jay's next change) is a new case."""
        with self.lock:
            row = self._ouverte()
            if row is None or self.mode != "correction" or not self._reglable(row):
                return self.etat()
            if self._photo_neuve(row) is not None:
                self._flasher("Nouvelle photo prise : « Valider la photo »")
                return self._change()
            # the correction's own ticks are done with, as valider: Jay's next bag starts unticked (review 2026-10-27)
            faits = {k: v for k, v in json.loads(row["sav_coches"] or "{}").items() if not k.startswith(("c|", "s|"))}
            with self.conn:
                self.conn.execute("UPDATE poste_commandes SET note_emballe = COALESCE(note_site, note_emballe), sav_coches=?"
                                  " WHERE e1=?", (json.dumps(faits, ensure_ascii=False) if faits else None, row["e1"]))
                if self._cas_ouvert(row):   # her « OK » would have said the same: corrige 0, her note kept for the recap
                    self.conn.execute("UPDATE poste_commandes SET e8=?, e8_a=?, equipe=?, prio=0, corrige=0 WHERE e1=?",
                                      (OK, self._heure(), REGLE, row["e1"]))
            self._journal(self._row(row["e1"]), EXPEDIE, self._nom_photo(row["e1"]))
            self._fermer()
            self._flasher(f"Commande {row['e1']} : cas réglé", info=True)
            return self._change()

    def controler_jour(self, jour: str, e1s: list[str]) -> dict:
        """« Marquer contrôlés » in « À garder » (Michal, 2026-10-26: Catherine was sick, Saturday's parcels were
        still listed on Monday), after « Oui »: the parcels the question named (`e1s`), packed that day and never
        answered by her, become OK, the team's (equipe), off her queue and « À garder ». One validated since the
        question was drawn is not in `e1s`: nobody looked at it. Her errors and the corrections waiting for her
        second look stay: each is closed from its order (regler)."""
        with self.lock:
            self._reporter()
            nommes = set(e1s)
            rows = [r for r in self.conn.execute(
                "SELECT * FROM poste_commandes WHERE lot=? AND e7 IS NOT NULL AND e8 IS NULL AND corrige=0"
                " AND substr(e7, 1, 10)=?", (self._lot(), jour)) if r["e1"] in nommes]
            with self.conn:
                for r in rows:
                    self.conn.execute("UPDATE poste_commandes SET e8=?, e8_a=?, equipe=?, prio=0 WHERE e1=?",
                                      (OK, self._heure(), MARQUE, r["e1"]))
            for r in rows:
                self._journal(self._row(r["e1"]), EXPEDIE, self._nom_photo(r["e1"]))
            quand = "d'aujourd'hui" if jour == self._jour() else f"du {jour[8:10]}/{jour[5:7]}"
            self._flasher(f"{len(rows)} colis {quand} marqués contrôlés", info=True)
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
        """The screens' links for one press: parcel and label, light copy and original, and the card's small
        copy (the bench's card drew the 2560 px light copy in a ~530 px box, 2026-11-03)."""
        etq = self._etiquette_de(photo)
        return {"photo": self._url(photo),
                "photo_hd": f"/photos/{photo['fichier']}" if photo else None,
                "photo_carte": f"/photos/{_carte(photo['fichier'])}" if photo else None,
                "photo_etiquette": self._url(etq),
                "photo_etiquette_hd": f"/photos/{etq['fichier']}" if etq else None,
                "photo_etiquette_carte": f"/photos/{_carte(etq['fichier'])}" if etq else None,
                "etiquette_manque": bool(photo is not None and etq is None and photo["sans_etiquette"] in (1, 3)),
                "etiquette_attendue": bool(photo is not None and etq is None and photo["sans_etiquette"] == 2),
                "etiquette_reglage": bool(photo is not None and etq is None and photo["sans_etiquette"] == 3)}

    def _nom_photo(self, e1: str) -> str | None:
        p = self._photo_validee(e1)
        return p["fichier"] if p else None

    def _change_ctrl(self) -> dict:
        """Her own screen gets the answer it just asked for; the push is for the tablet,
        whose red bands change the moment she sends an error."""
        self._vue = self.now()   # her red panel open, her page stops asking: her clicks say she is there
        with self.lock:
            self._publier(self.etat())
        return self.controle_etat()

    # -- the devices: guards against the team's own slips (Saad, 2026-11-16) ----------------------

    def test(self, ouvert: bool, encore: Callable[[], bool] = lambda: False) -> dict:
        """« Vérifier les appareils » opened (its first socket in) or closed (its last one out, api._test_moins).
        Both bench screens pause on test_ouvert, and the bench window reloads when it goes back to None, which
        picks up the cameras chosen meanwhile (guard 1). Said once each way; how long it stayed open answers
        « l'appli a planté » the morning it was left open under the bench. `encore`: a test page is back, asked
        again under the lock, so a page reloading as the grace timer fires keeps the pause (review M4)."""
        with self.lock:
            if ouvert and self.test_ouvert is None:
                self.test_ouvert, self._test_t0 = self._hm(), self.now()
                self.noter("« Vérifier les appareils » ouvert sur le portable : poste d'expédition en pause")
            elif not ouvert and self.test_ouvert is not None and not encore():
                self.noter(f"« Vérifier les appareils » fermé après {_duree(self.now() - self._test_t0)} :"
                           " le poste reprend les appareils")
                self.test_ouvert = self._test_t0 = None
            return self._change()

    def appui(self) -> None:
        """A press of the pedal reached the station (api._appui_pedale, the F13 hot key): the status bar's
        « Pédale » says when. Pushed only when its minute changes (_publier drops an equal state)."""
        with self.lock:
            self.pedale_t = self.now()
            self._change()

    def signaler(self, cams: dict) -> None:
        """The bench window's cameras (guard 5): {"cam1": {etat, texte, nom[, rebranchee]}, "cam2": ...} on every
        change and every 30 s. Kept for the status bar (_cam). A camera going down (with the window's reason) and
        back (with how long it was down) is one journal line each: the spell starts at the first "bloquee" and
        ends at "ok", or at "aucune" for the label camera (« Continuer sans... », said as the window words it);
        an "inconnue" in between ends nothing. "rebranchee": the window adopted the same camera on another USB
        port, journaled as it wrote it. The morning check's label-camera step follows "aucune"."""
        with self.lock:
            t, change = self.now(), False
            for k, r in cams.items():
                if k not in CAMERAS or not r:
                    continue
                avant = self.cams.get(k)
                depuis = avant["depuis"] if avant else None
                if r["etat"] == "bloquee" and depuis is None:
                    depuis = t
                    self.noter(f"{CAMERAS[k]} bloquée : {r.get('texte') or '?'}")
                elif r["etat"] in ("ok", "aucune") and depuis is not None:
                    self.noter(f"{CAMERAS[k]} revenue après {_duree(t - depuis)}" if r["etat"] == "ok"
                               else f"{CAMERAS[k]} : {r.get('texte') or 'aucune'}")
                    depuis = None
                if r.get("rebranchee"):
                    self.noter(str(r["rebranchee"])[:300])
                change = change or (avant is None or t - avant["t"] >= CAM_SILENCE_S
                                    or (avant["etat"], avant["texte"]) != (r["etat"], r.get("texte", "")))
                self.cams[k] = {"etat": r["etat"], "texte": r.get("texte", ""), "nom": r.get("nom", ""),
                                "t": t, "depuis": depuis}
            if self.matin is not None and cams.get("cam2"):
                e = self.matin["etapes"]
                if cams["cam2"]["etat"] == "aucune" and e["cam2"] is False:
                    e["cam2"], change = None, True
                elif cams["cam2"]["etat"] != "aucune" and e["cam2"] is None:
                    e["cam2"], change = False, True
                self._matin_voir()
            if change:
                self._change()

    def _cam(self, k: str, modifie: dict) -> dict:
        r = self.cams.get(k)
        if r is None or self.now() - r["t"] >= CAM_SILENCE_S:
            return {"etat": "inconnue", "modifie": self._quand(modifie.get(k)),
                    "texte": "pas de nouvelles de la fenêtre du poste" if r else "pas encore signalée par la fenêtre du poste"}
        return {"etat": r["etat"], "texte": r["texte"], "modifie": self._quand(modifie.get(k))}

    def _appareils(self) -> dict:
        """The status bar of every bench screen (guard 3): is the bench window open, how the scanner is read,
        each camera as the window last said, the two switches the team asks about, the last pedal press. Each
        "modifie" is when the team last changed it on « Vérifier les appareils »: "14:32" today, "15/11" before."""
        o = self.options()
        m = o.get("modifie") if isinstance(o.get("modifie"), dict) else {}
        port = douchette.port_lu
        vu = self.pedale_t is not None and datetime.fromtimestamp(self.pedale_t).strftime("%Y-%m-%d") == self._jour()
        return {"fenetre": bool(self.fenetre()),
                "douchette": {"etat": "ok", "texte": port} if port else {"etat": "clavier", "texte": "mode clavier"},
                "cam1": self._cam("cam1", m), "cam2": self._cam("cam2", m),
                "qr": {"on": o.get("camera_qr") is True, "modifie": self._quand(m.get("camera_qr"))},
                "au_scan": {"on": o.get("au_scan") is True, "modifie": self._quand(m.get("au_scan"))},
                "pedale": {"vu": self._hm(self.pedale_t) if vu else None}}

    def _quand(self, s) -> str | None:
        """"2026-11-16 14:32" (poste_options.json's "modifie") as the status bar says it."""
        if not isinstance(s, str) or len(s) < 16:
            return None
        return s[11:16] if s[:10] == self._jour() else f"{s[8:10]}/{s[5:7]}"

    def _matin_voir(self) -> None:
        """Under the lock, from etat() and each step: the morning check (guard 7), made on the day's first look
        when wanted. Its QR step follows matin_qr until it has passed (None = not asked); the label camera's
        follows the bench window's report (signaler). Every step passed: one journal line, and it is gone."""
        jour = self._jour()
        if self._matin_jour != jour:
            self._matin_jour, self.matin, self._matin_t1 = jour, None, None
            # not again the day it ended (a restart, review S1)
            if self.matin_voulu() and self.options().get("matin_fait") != jour:
                if self.mode == "vert":
                    # yesterday's green screen left on overnight (« Fin de journée » never tapped): closed, or the
                    # check would stay hidden behind it and pop up mid-morning at the first « Retour au scan »,
                    # taking the next bin's scan (review S2)
                    self._fermer()
                cam2 = self.cams.get("cam2")
                self.matin = {"jour": jour, "debut": self._hm(), "t0": self.now(),
                              "etapes": {"scan": None, "pedale": False, "cam1": False,
                                         "cam2": None if cam2 and cam2["etat"] == "aucune" else False, "qr": None}}
        if self.matin is None:
            return
        e = self.matin["etapes"]
        if e["qr"] is not True:
            e["qr"] = False if self.options().get("matin_qr") is True else None
        if e["scan"] is None or any(e[k] is False for k in ("pedale", "cam1", "cam2", "qr")):
            return
        fait = ["douchette " + ("mode clavier" if e["scan"] == "clavier" else e["scan"]), "pédale", "caméra colis"]
        fait += ["caméra étiquette"] * (e["cam2"] is True) + ["lecture QR"] * (e["qr"] is True)
        # timed from its first step, not from the overnight look that made it
        self.noter(f"contrôle du matin OK en {round(self.now() - (self._matin_t1 or self.matin['t0']))} s"
                   f" ({', '.join(fait)})")
        self._matin_fin()

    def _matin_fin(self) -> None:
        """Done or skipped: gone for today, and the day kept by the station so a restart does not bring it back.
        A day that cannot be kept only means the check is asked again after a restart: never a reason to fail."""
        jour, self.matin = self.matin["jour"], None
        with contextlib.suppress(Exception):
            self.matin_fini(jour)

    def matin_etape(self, cle: str, ok: bool, texte: str = "") -> dict:
        """A step the bench window checked itself (POST /poste/matin/etape): the pedal reached it, a frame of
        camera 1 (then 2) is a real image. A failed one stays to do, its reason flashed on both screens."""
        with self.lock:
            self._matin_voir()
            # no label camera, no step: a late "cam2" from the window never makes one nobody can tick (review M1)
            if (self.matin is not None and cle in ("pedale", "cam1", "cam2")
                    and not (cle == "cam2" and self.matin["etapes"]["cam2"] is None)):
                self._matin_t1 = self._matin_t1 or self.now()
                e = self.matin["etapes"]
                e[cle] = bool(ok) or e[cle] is True
                if not ok:
                    self._flasher(texte or f"Contrôle du matin : {CAMERAS.get(cle, 'pédale')} pas bonne", 8.0)
                self._matin_voir()
            return self._change()

    def matin_passer(self) -> dict:
        """« Passer », confirmed (shown 30 s after the check first showed): gone for today, what was missing
        journaled, so a skipped check is never mistaken for a passed one."""
        with self.lock:
            self._matin_voir()
            if self.matin is not None:
                e = self.matin["etapes"]
                manque = (["douchette"] * (e["scan"] is None) + ["pédale"] * (not e["pedale"])
                          + ["caméra colis"] * (not e["cam1"]) + ["caméra étiquette"] * (e["cam2"] is False)
                          + ["lecture QR"] * (e["qr"] is False))
                self.noter("contrôle du matin passé (« Passer »), manquait : " + (", ".join(manque) or "rien"))
                self._matin_fin()
            return self._change()

    def _ecran(self) -> str:
        """What the screens draw, as etat's "mode": "scan" also when the open parcel is gone."""
        return self.mode if self._ouverte() is not None else "scan"

    # -- what both screens draw -------------------------------------------------------

    def etat(self) -> dict:
        with self.lock:
            self._reporter()   # every push and every look of the tablet: the day turn is seen at once
            self._matin_voir()
            row = self._ouverte()
            commande = None
            if row is not None:
                # none when Jay changed what goes in since it was taken: the tablet asks for another
                photo = self._photo_vue(row)
                liste, s = self._liste(row)
                # in correction, Jay's lines since the packing: with Catherine's note when she sent it back
                jay = self._jay_emballe(row) if self.mode == "correction" else None
                # in correction with no new photo yet (its packed bin scanned again, Catherine's red band): the
                # photos validated last, to LOOK at only (Lukas, 2026-10-14: a packed parcel's photos looked up
                # on the tablet by its bin). Never the parcel's photo: « Valider » still wants a new one and
                # Catherine's OK stays (bench-states#2); a new photo takes their place
                v = self._photo_validee(row["e1"]) if self.mode == "correction" and photo is None else None
                h = (row["file_t"] or row["e7"]) if v is not None else None   # file_t: its last validation
                envoyees = ({**self._photos(v),
                             "quand": ("" if h[:10] == self._jour() else f"le {h[8:10]}/{h[5:7]} ") + f"à {h[11:16]}"}
                            if h else None)
                commande = {
                    "e1": row["e1"], "e2": row["e2"], "e4": row["e4"],
                    # the export's lines (one Jay removed: sav "retrait", ticked, nothing to put in), then
                    # the bags he added after it (sav "ajout", to tick; imprimable: a sticker can print),
                    # then one of his to take out ("sortir"); in correction see _liste_correction
                    "lignes": [{"nom": l["nom"], "var": l["var"], "cadeau": l["cadeau"], "sav": l["sav"],
                                "texte": l["texte"], "imprimable": bool(l.get("imprimable")),
                                "titre": bool(l.get("titre"))}
                               for l in liste],
                    "coches": [l["coche"] for l in liste],
                    **self._photos(photo),   # parcel and label: light copies, originals for the zoom
                    # the validated ones in correction, display only, with when: {photo..., quand: "à 11:35"}
                    "envoyees": envoyees,
                    # « Réimprimer l'étiquette transporteur » offered (reimprimer_transporteur)
                    # a renvoi's label is Jay's PDF from the CRM, the shop's plugin or not (api._etiquette_renvoi)
                    "transporteur_actif": self.transporteur_actif or est_renvoi(row["e1"]),
                    # the order's note (Saad, 2026-10-04), the shop's once read: Jay's comment after the
                    # CRM's dash shows there
                    "note": ((row["note_site"] if row["note_site"] is not None else row["note_export"])
                             or "").strip() or None,
                    "termine": row["e7"] is not None,
                    "correction": self.mode == "correction",
                    # « Cas réglé » offered: opened from Catherine's error or Jay's change after the packing (regler)
                    # not once a new photo is taken: « Valider la photo » then (regler refuses)
                    "reglable": self.mode == "correction" and self._reglable(row) and self._photo_neuve(row) is None,
                    # what « Manquant » would say is missing: the bags not ticked (manquant)
                    "manquants": _manquants(liste) if self.mode == "ouverte" and row["e7"] is None else [],
                    "e9": (" ; ".join(filter(None, (row["e9"] if row["e8"] == ERREUR or not jay else None, jay)))
                           or None) if self.mode == "correction" else None,
                    "etiquette": self.label,
                    # what Jay changed after the export: the band's lines, and the count follows
                    "sav": {"lignes": s["lignes"], "delta": s["delta"]} if s["lignes"] else None,
                    # None: no shop on this bench; False: its note not read yet
                    "sav_lu": (None if self.note_site is None and self.notes_site is None
                               else row["note_site"] is not None),
                    # a correction reopens a parcel already counted: no question then
                    "camera_on": self.camera_on(),
                    # attente: every bag seen, the last seconds before the count closes: frames still wanted
                    "camera": ({"vus": sorted(self.qr["vus"]), "n": self.qr["total"],
                                # never for long: the tablet hides the keypad meanwhile, and a camera unplugged or
                                # switched off during the wait must not leave the packer with no way to count
                                "attente": (self.qr["stable"] is not None and self.camera_on()
                                            and self.now() - self.qr["stable"] < CAMERA_STABLE_S + 5),
                                # the lines it saw, « 📷 vu » on the tablet, whichever way its third switch is
                                "lignes": self._lignes_camera(row, s["retraits"])}
                               if self.qr and self.qr["e1"] == row["e1"].upper() and self.qr["vus"]
                               else None),
                    # « La caméra lit… »: frames came in the last LECTURE_S + 1 s, lines left to tick. "tour" changes
                    # every LECTURE_S, so the push that says it again is not dropped as unchanged (_publier)
                    "lecture": ({"n": self.lecture["n"], "tour": int(self.lecture["pousse"] // LECTURE_S)}
                                if self.lecture and self.lecture["e1"] == row["e1"].upper() and self.mode == "ouverte"
                                and self.now() - self.lecture["t"] < LECTURE_S + 1 and not self._tout_coche(row)
                                else None),
                    "compte": {"fait": self.mode != "ouverte" or self._compte_fait(row),
                               "ecart": (self.compte or {}).get("ecart")},
                }
            reste = self.flash[1] - self.now() if self.flash else 0
            # one the team took off the list (« Enlever ») stays off while its text is the same
            bandes = [b for r, b in self._bandes() if r["bande_cachee"] is None or r["bande_cachee"] != (b["e9"] or "")]
            garder = self._a_garder()
            # the open parcel photographed and not validated, about to be left (another bin scanned, or
            # « Retour au scan »): three choices instead of « Oui » (2026-10-12). vers = the bin scanned,
            # None for Retour au scan; valider = « Valider » would go through, else it is not offered
            avertir = None
            if (row is not None and self.mode == "ouverte" and (self.bascule or self.retour)
                    and self._pas_valide(row)):
                avertir = {"vers": self.bascule, "valider": self._validable(row)}
            return {"mode": self.mode if row is not None else "scan",
                    "bandes": bandes,
                    "flash": {"texte": self.flash[0], "ms": int(reste * 1000), "info": self.flash[2]} if reste > 0 else None,
                    "commande": commande, "compteur": self._compteur(garder), "garder": garder,
                    "bascule": self.bascule if self.mode == "ouverte" and row is not None else None,
                    "avertir": avertir, "oublies": self._oublies(),
                    "chargement": dict(self.chargement),
                    "journal": self.journal.statut() if self.journal else None,
                    "fin_journee": self._fin_du_jour(), "catherine": self._veille(), "lien": self.lien,
                    # the guards (2026-11-16): the status bar, the pause for « Vérifier les appareils », the
                    # morning check (a copy: the push is serialised later, on the sockets' own loops)
                    "appareils": self._appareils(), "test_ouvert": self.test_ouvert,
                    "matin": {**self.matin, "etapes": dict(self.matin["etapes"])} if self.matin else None}

    def _oublies(self) -> list[dict]:
        """Parcels photographed and never validated, oldest photo first: the team sees them before the day
        ends (the 98 / 101 of 2026-10-12 named no order). Those of today's lot, an earlier day's included
        (_reporter: 458910 and 458922 are still here on the 13th, "prise" then says the day too), and any
        photographed today whatever its lot. Not those set aside today, nor the parcel open on the bench
        (it is on screen). "bac_pris": a later paste gave its bin to another order, whose bags that scan opens
        (_par_bac): the page then says to type the order number, never « Scannez le bac » (T25)."""
        jour = self._jour()

        def pris(r) -> bool:
            autre = self._par_bac(r["e4"])
            return autre is not None and autre["e1"] != r["e1"]

        return [{"e1": r["e1"], "e4": r["e4"], "e2": r["e2"], "client": r["client"] or "",
                 "prise": r["prise"][11:16] if r["prise"][:10] == jour
                 else f"{r['prise'][8:10]}/{r['prise'][5:7]} {r['prise'][11:16]}",
                 "bac_pris": pris(r)}
                for r in self.conn.execute(
                    "SELECT c.e1, c.e4, c.e2, c.client, MIN(p.prise) AS prise FROM poste_commandes c"
                    " JOIN poste_photos p ON p.e1 = c.e1 AND p.de IS NULL"
                    " WHERE c.e7 IS NULL AND (c.lot = ? OR substr(p.prise, 1, 10) = ?)"
                    " AND (c.e10 IS NULL OR c.e10_jour IS NOT ?)"
                    " GROUP BY c.e1 ORDER BY prise, c.e1", (self._lot(), jour, jour))
                if not (r["e1"] == self.cur and self.mode == "ouverte")]

    def _compteur(self, garder: list[dict] | None = None) -> dict:
        """Packed against the day's orders, per sack. « controle »: packed and not held (_a_garder), that is
        checked OK by Catherine with nothing since: « Colissimo 19/19 » could hold parcels she had not seen
        yet or had sent back (KX4, 2026-10-12). Packed minus checked is what « À garder » lists for that
        sack, so the sack is ready when both numbers agree. The day: only today's work (_du_jour), an earlier
        day's parcel still held is on « À garder », never in the count. A sack: also an earlier day's parcel
        cleared today, it goes in that sack (_au_sac)."""
        tenus = {c["e1"] for s in (self._a_garder() if garder is None else garder) for c in s["colis"]}
        par = {t: {"fait": 0, "total": 0, "controle": 0} for t in TRANSPORTEURS}
        fait = total = controle = 0
        jour = self._jour()
        for r in self.conn.execute("SELECT e1, e2, e7, e8, e8_a, e10, e10_jour, file_t FROM poste_commandes"
                                   " WHERE lot=?", (self._lot(),)):
            if r["e10"] and r["e10_jour"] == jour and not r["e7"]:
                continue               # leaves today's count, as the mockup does
            if not _au_sac(r, jour):
                continue
            done = r["e7"] is not None
            ok = done and r["e1"] not in tenus
            t = par.setdefault(r["e2"], {"fait": 0, "total": 0, "controle": 0})
            t["total"] += 1
            t["fait"] += done
            t["controle"] += ok
            if not _du_jour(r, jour):
                continue               # in today's sack, not today's work
            total += 1
            fait += done
            controle += ok
        return {"fait": fait, "total": total, "controle": controle, "transporteurs": par}

    def _a_garder(self) -> list[dict]:
        """« À garder » (KX4, 2026-10-12: 458757 left in the Colissimo sack before Catherine's verdict):
        the parcels packed today that stay out of the carrier's sack at pickup, by sack (_par_sac). The
        red bands' two sources (what Catherine sent back, what Jay changed after the packing), what she
        has not answered yet, and a parcel whose carrier is unknown (« ? », no sack to put it in). Each
        says why: {e1, e4, e2, client, raisons}."""
        jour, colis = self._jour(), []
        # packed or packed again TODAY: yesterday's paste read this morning puts yesterday's shipped
        # parcels in today's lot too (relire_notes), and they are long gone. Not one Catherine has not
        # answered or sent back, whatever its day: it was held then, it stays held (_reporter brings
        # yesterday's into today's lot)
        for r in self.conn.execute(
                "SELECT * FROM poste_commandes WHERE lot=? AND e7 IS NOT NULL"
                " AND (substr(e7, 1, 10)=? OR substr(file_t, 1, 10)=? OR e8 IS NULL OR e8=?)",
                (self._lot(), jour, jour, ERREUR)):
            raisons = (["Erreur de Catherine : " + (r["e9"] or "(pas de note)")] if r["e8"] == ERREUR
                       else ["corrigé, pas encore recontrôlé par Catherine"] if self._cas_ouvert(r)
                       else ["pas encore contrôlé par Catherine"] if r["e8"] is None else [])
            jay = self._jay_emballe(r)
            if jay:
                raisons.append(jay)
            if r["e2"] not in TRANSPORTEURS:
                raisons.append("transporteur inconnu" + (f" ({r['e2']})" if r["e2"] != "?" else ""))
            if raisons:
                # jour + attente: « Marquer contrôlés » per packing day (controler_jour); corriger: a touch opens
                # the order, « Cas réglé » closes it there (Michal, 2026-10-26)
                colis.append({"e1": r["e1"], "e4": r["e4"], "e2": r["e2"], "client": r["client"] or "",
                              "raisons": raisons, "jour": r["e7"][:10], "attente": r["e8"] is None and not r["corrige"],
                              "corriger": self._cas_ouvert(r) or jay is not None})   # _reglable, Jay's read once
        return _par_sac(colis)

    def pas_valides(self) -> dict:
        """The day's orders never validated on the bench (e7 NULL), by sack, each with its bin and how far
        it got: the counter's gap by name (Michal, 2026-10-08: "the list of orders that were not counted",
        82 / 94). Exactly its total minus its done: an order set aside today is out of both. Wider than
        today's photos: an order never scanned is here too. An earlier day's parcel photographed and not
        validated is in today's lot (_reporter), its photo's day said."""
        with self.lock:
            self._reporter()
            colis, jour = [], self._jour()
            for r in self.conn.execute("SELECT * FROM poste_commandes WHERE lot=? AND e7 IS NULL", (self._lot(),)):
                if r["e10"] and r["e10_jour"] == jour:
                    continue
                # the bags to put in, as the tablet lists them: never a box's heading nor a bag Jay removed
                liste = [l for l in self._liste(r)[0] if not l.get("titre") and l["sav"] not in ("retrait", "sortir")]
                n, manque = sum(l["coche"] for l in liste), _manquants(liste)
                photo = self._photo(r["e1"])
                # « Commencé : 2 / 2 coché(s) » was not clear, nor « pas commencé » for an order waiting for
                # a bag (Michal, 2026-10-26): what is missing, or how far the ticks got
                etape = ("ouvert sur le poste" if r["e1"] == self.cur
                         else "photo prise, pas validée" if photo is not None and photo["prise"][:10] == jour
                         else f"photo prise le {photo['prise'][8:10]}/{photo['prise'][5:7]}, pas validée"
                         if photo is not None
                         else "Objet manquant : " + ", ".join(manque) if r["manquant"] and manque
                         else "tous les produits cochés, pas de photo" if n and n == len(liste)
                         else f"{n} produit(s) coché(s) sur {len(liste)}, pas de photo" if n
                         else "pas commencé")
                colis.append({"e1": r["e1"], "e4": r["e4"], "e2": r["e2"], "client": r["client"] or "",
                              "etape": etape})
            return {"total": len(colis), "transporteurs": _par_sac(colis)}

    def rapport(self, transporteur: str) -> list[dict]:
        """A sack's orders, the ones its footer box counts (_compteur), by bin, each with where it is (Michal,
        2026-10-26: "Chronopost 46, 45 sent"). A parcel packed on an earlier day and still held is no longer
        in the box (2026-11-09), so not here either; one cleared or packed again today is (_au_sac), with its
        first day said.
        api.poste_rapport adds each order's export of the day."""
        with self.lock:
            self._reporter()
            tenus = {c["e1"]: c["raisons"] for s in self._a_garder() for c in s["colis"]}
            jour, out = self._jour(), []
            for r in self.conn.execute("SELECT * FROM poste_commandes WHERE lot=? AND e2=?", (self._lot(), transporteur)):
                if (r["e10"] and r["e10_jour"] == jour and not r["e7"]) or not _au_sac(r, jour):
                    continue               # out of the box's count too
                emballe = r["e7"] is not None
                quand = "" if not emballe or r["e7"][:10] == jour else f" le {r['e7'][8:10]}/{r['e7'][5:7]}"
                # what is still not ticked, as pas_valides: the stored text is stale once a bag is ticked
                manque = _manquants(self._liste(r)[0]) if r["manquant"] and not emballe else []
                etat = ("pas emballé" + (", objet manquant : " + ", ".join(manque) if manque else "") if not emballe
                        else f"emballé{quand}, à garder : " + " ; ".join(tenus[r["e1"]]) if r["e1"] in tenus
                        else f"emballé{quand}, contrôlé" + (f" ({r['equipe']})" if r["equipe"] else ""))
                out.append({"e1": r["e1"], "e4": r["e4"], "client": r["client"] or "", "etat": etat,
                            "emballe": emballe, "controle": emballe and r["e1"] not in tenus})
            return sorted(out, key=lambda c: _cle_bac(c["e4"]))

    # -- plumbing ---------------------------------------------------------------------

    def _change(self) -> dict:
        # computed and sent in one go (review 2026-11-03): the 30 s reading's state, computed before a tick and sent
        # after it, left both screens on the old ticks, and _publier then skipped every push of the right one
        with self.lock:
            etat = self.etat()
            self._publier(etat)
        return etat

    def _publier(self, etat: dict) -> None:
        """A push equal to the last one sent is not sent (2026-11-03: 21 pushes a parcel, 11 that changed
        anything; each cost both screens a parse and Catherine's page a fetch). The flash by its end, never
        its countdown; the reading's minute and count are on no screen, its error is. Sent under the lock, in the
        order the states were made: publish only hands the state to each socket's loop (api._fanout), it never waits."""
        f = etat.get("flash")
        with self.lock:
            cle = json.dumps({**etat, "flash": f and [f["texte"], f["info"], self.flash and self.flash[1]],
                              "chargement": (etat.get("chargement") or {}).get("erreur")},
                             sort_keys=True, ensure_ascii=False, default=str)
            if cle == self._dernier_push:
                return
            self._dernier_push = cle
            self.publish(etat)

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

    def _emballee_avant(self, code: str):
        """A parcel packed on an earlier day that the newest reading lists again in this bin: it keeps its
        day (charger, verdict #23), so the bin's scan only says so, never reopens it for a retake."""
        return self.conn.execute(
            "SELECT * FROM poste_commandes WHERE e4=? AND lot<? AND e7 IS NOT NULL"
            " AND lu=(SELECT MAX(lu) FROM poste_commandes WHERE e4=?) ORDER BY e7 DESC LIMIT 1",
            (code, self._lot(), code)).fetchone()

    def _fini_par_bac(self, code: str):
        """The parcel packed last today from this bin, for a retake of its photo."""
        return self.conn.execute(
            "SELECT * FROM poste_commandes WHERE e4=? AND lot=? AND e7 IS NOT NULL"
            " ORDER BY e7 DESC LIMIT 1", (code, self._lot())).fetchone()

    def _par_bac(self, code: str):
        """The unfinished order a bin scan opens. The bags in the bin first: an order not photographed nor
        set aside today, the oldest one if several (a bin freed this morning and given to a new order this
        afternoon opens the new one, the morning's being finished). Then a parcel photographed and not
        validated: a later paste in its bin, or yesterday's in a bin of this morning's paste, never blocks
        the new order (458901 / 458950); it opens by its number (quel_bac) and stays on the « pas validés »
        list. Last, one set aside today: scanning its bin again takes it back (« Ne part pas aujourd'hui »
        tapped, then the missing bag found), unless a later paste took the bin (a newer reading lists another
        order in it): that bin's scan is the new order's, or its retake once packed; it opens by its number."""
        jour, lot = self._jour(), self._lot()
        dernier = self.conn.execute("SELECT MAX(lu) FROM poste_commandes WHERE e4=? AND lot=?", (code, lot)).fetchone()[0]
        rows = [r for r in self.conn.execute(
                    "SELECT * FROM poste_commandes WHERE e4=? AND lot=? AND e7 IS NULL ORDER BY rowid", (code, lot))
                if not (r["e10"] and r["e10_jour"] == jour and r["lu"] is not None and r["lu"] < dernier)]
        # « Manquant » of an older reading after the new order a later paste put in its bin: it opens by number
        rang = lambda r: (bool(r["e10"] and r["e10_jour"] == jour), self._photo(r["e1"]) is not None,   # noqa: E731
                          bool(r["manquant"]) and r["lu"] is not None and r["lu"] < dernier)
        return min(rows, key=rang, default=None)

    def _journal(self, row, statut: str, photo: str | None = None, raison: str = "") -> None:
        if self.journal is None:
            return
        n = self.conn.execute("SELECT COUNT(*) FROM poste_photos WHERE e1=? AND de IS NULL",
                              (row["e1"],)).fetchone()[0]
        # the label still of the same press as the parcel photo sent (second camera, 2026-10-05)
        p = self.conn.execute("SELECT * FROM poste_photos WHERE e1=? AND fichier=?",
                              (row["e1"], photo)).fetchone() if photo else None
        etq = self._etiquette_de(p)
        # a shipped parcel is dated by its packing (e7, the first validation), not by this send: Catherine's
        # check of Saturday's parcels on Monday re-dated their rows and refiled their photos under Monday
        # (2026-10-26, Michal). Its photos stay in the packing day's folder, its row in that day's count.
        quand = datetime.fromtimestamp(self.now())
        if statut == EXPEDIE and row["e7"]:
            try:
                quand = datetime.strptime(row["e7"], "%Y-%m-%d %H:%M:%S")
            except ValueError:   # an older database's e7 in another shape: today, as before
                pass
        self.journal.noter(ligne_journal(row, statut, quand, n, photo, raison,
                                         etq["fichier"] if etq else None,
                                         bool(p is not None and etq is None and p["sans_etiquette"] in (1, 3)),
                                         lignes=_emballe(row)))   # Jay's changes in, as Catherine sees them

    def _jour(self) -> str:
        return datetime.fromtimestamp(self.now()).strftime("%Y-%m-%d")

    def _heure(self) -> str:
        return datetime.fromtimestamp(self.now()).strftime("%Y-%m-%d %H:%M:%S")

    def _hm(self, t: float | None = None) -> str:
        return datetime.fromtimestamp(self.now() if t is None else t).strftime("%H:%M")
