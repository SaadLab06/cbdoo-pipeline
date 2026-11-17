"""Renvois (Lukas through Karol, 2026-11-10): a parcel sent again that Jay records in the CRM SAV. It
is no WooCommerce order, so the sheet never sees it; Bordeaux prepared it from a separate file and
printed its carrier label from a Signal conversation. Here it becomes a parcel like the others: at
« Préparer les étiquettes » the station reads the CRM's untreated renvois, gives each the bin after
the export's last one, makes its bag stickers from the product base, and the bench lists it.

Off until config.json has "renvois_depuis" (a date: nothing sent before it is ever taken) beside
crm_url and crm_cle. Never a stop for the day's labels: a CRM that does not answer is said, and the
renvois come with the next « Préparer ».

The printed planning lists them with their click's orders (au_planning, 2026-11-12).
The carrier label (Lukas, 2026-11-17): Jay puts its PDF on the renvoi in the CRM, and the bin scan
prints it on the bench's EXPÉDITION Zebra like an order's (etiquette, api._etiquette_renvoi).
"""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

from .zpl import RENVOI as SUFFIXE   # "A01.rv": the sticker prints « A01R », every lookup still reads A01

# two letters, so never a bin's code, and short: "CRV1437X10X12K7Q" is the 16 characters a bag's QR
# holds at its size (zpl.QR_MAX); "RENVOI1437-…" made every renvoi sticker a denser code
PREFIXE = "RV"
# how far back an untreated renvoi is still taken: Jay ticks « traité » by hand, so an old line he
# never ticked must not come back for ever
FENETRE_JOURS = 14


def est_renvoi(e1) -> bool:
    return bool(re.fullmatch(rf"{PREFIXE}\d+", str(e1 or "")))


def numero(crm_id) -> str:
    """The parcel's name on the stickers, the bench and the journals: RV + the CRM's own number of
    the line (« Renvoi n° 1437 » there). Not the day's rank (RENVOI1, RENVOI2): the same name every
    day would be yesterday's parcel to the bench, the memo and the photos. No hyphen: it breaks the
    bag QR (qrcam.CODE)."""
    return f"{PREFIXE}{int(crm_id)}"


def url_renvois(crm_url: str) -> str:
    """The CRM's reading route, beside the one the exports are posted to (…/api/expedition/exports)."""
    return crm_url.rstrip("/").rsplit("/", 1)[0] + "/renvois"


def lire(crm_url: str, cle: str, depuis: str, aujourd_hui: date, timeout: float = 10.0) -> list[dict]:
    """The CRM's untreated renvois dated from `depuis` (never more than FENETRE_JOURS back) to today.
    Raises on anything but a clean answer: the caller says it and goes on without them."""
    debut = max(depuis, (aujourd_hui - timedelta(days=FENETRE_JOURS)).isoformat())
    q = urllib.parse.urlencode({"depuis": debut, "jusqua": aujourd_hui.isoformat()})
    req = urllib.request.Request(f"{url_renvois(crm_url)}?{q}", headers={"x-crm-secret": cle})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        rep = json.loads(r.read() or b"{}")
    if not isinstance(rep, dict) or rep.get("ok") is not True or not isinstance(rep.get("renvois"), list):
        raise RuntimeError("réponse du CRM illisible")
    return rep["renvois"]


def etiquette(crm_url: str, cle: str, e1: str, timeout: float = 15.0) -> bytes | None:
    """The carrier label's PDF Jay put on renvoi `e1` (RV1437) in the CRM, None while he has not. Read
    at the bin scan, not at « Préparer »: Jay often makes it after the click. Raises on anything else (the
    CRM down, a refused key, an answer that is no PDF): the caller says it and prints nothing. Only the
    CRM's own 404 ({"absente": true}) is "not there yet": Traefik answers 404 too while the CRM restarts."""
    url = f"{url_renvois(crm_url)}/{int(str(e1)[len(PREFIXE):])}/etiquette"
    req = urllib.request.Request(url, headers={"x-crm-secret": cle})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            pdf = r.read()
    except urllib.error.HTTPError as e:
        try:
            absente = e.code == 404 and json.loads(e.read() or b"{}").get("absente") is True
        except (ValueError, AttributeError, OSError):
            absente = False
        if absente:
            return None
        raise RuntimeError(f"CRM : HTTP {e.code}") from e
    if pdf[:5] != b"%PDF-":
        raise RuntimeError("le CRM n'a pas rendu un PDF")
    return pdf


def preparer(button, renvois: list[dict], deja, active: list[str], dernier: str, premier: str, produits) -> dict:
    """What a click adds for these renvois: {"labels": sticker rows as the sheet's, "bins": {name:
    bin}, "fiches": the bench's parcels, "dits": what the page says}.

    `deja`: the names already prepared (the memo). `dernier`: the last bin the export took; each
    renvoi gets the next active one (from `premier` on when the export took none), and one that
    finds no bin left waits for the next « Préparer ».
    `produits()`: the product base, called once and only if a renvoi has structured lines. A product
    the base does not know gets no sticker and is said, as for Jay's notes (button.apply_sav); the
    bench lists it all the same. A renvoi typed as free text has no lines: one line of that text,
    nothing counted, stickers by hand."""
    labels, bins, fiches, dits = [], {}, [], []
    libre = (active.index(dernier) + 1 if dernier in active
             else active.index(premier) if premier in active else len(active))
    base = None
    for rv in renvois:
        try:
            e1 = numero(rv["id"])
        except (KeyError, TypeError, ValueError):
            continue
        if e1 in deja or e1 in bins:
            continue
        client = str(rv.get("client") or "").strip()
        qui = f"Renvoi {e1}" + (f" ({client})" if client else "")
        if libre >= len(active):
            dits.append(f"{qui} : plus de bac actif libre après {dernier or 'le dernier bac'}, "
                        "il sera préparé au prochain export.")
            continue
        bac, libre = active[libre], libre + 1
        bins[e1] = bac
        # read again at the bin scan (etiquette): Jay may still put it there after this click
        transport = ("Étiquette transporteur : dans le CRM, elle sort au scan du bac." if rv.get("etiquette") is True
                     else "Étiquette transporteur : pas encore dans le CRM (Jay la dépose sur le renvoi), "
                          "elle sortira au scan du bac.")
        lignes, faites = [], 0
        brutes = rv.get("lignes") if isinstance(rv.get("lignes"), list) else []
        for l in brutes:
            nom = str(l.get("variete") or "").strip() if isinstance(l, dict) else ""
            g, n = (l.get("grammage"), l.get("quantite", 1)) if isinstance(l, dict) else (None, None)
            # `type is int`: True is an int to isinstance, and would print « 1 gramme »
            if not nom or type(g) is not int or type(n) is not int or g <= 0 or not 0 < n <= 99:
                dits.append(f"{qui}, bac {bac} : une ligne du CRM est illisible, vérifiez ce renvoi dans le CRM.")
                continue
            if base is None:
                try:
                    base = (produits(), "")
                except button.LabelError as err:
                    base = ({}, str(err))
            db, illisible = base
            p = db.get(button.same_product(nom, {k: r[4] for k, r in db.items()}))
            if p is None:
                dits.append(f"{qui}, bac {bac} : « {n} × {g} g {nom} », "
                            + (f"la base produit est illisible ({illisible})" if illisible
                               else "produit absent de la base produit")
                            + " : pas d'étiquette, à faire à la main.")
            else:
                batch, vt, t1, t2, nom, _ = p
                # « A01R » on the bag (Lukas through Michal, 2026-11-17): a renvoi's sticker is told apart
                labels.append([bac + SUFFIXE, f"{nom} - {g} gramme{'s' if g > 1 else ''}", str(n), batch, t1, vt,
                               t2, nom, str(g), ""])
                faites += n
            lignes += [(g, [nom, f"{g} g", False])] * n
        if lignes:
            # smallest bag first, as the bench lists every bin (poste.commandes_de_la_feuille)
            fiche_lignes, attendu = [l for _, l in sorted(lignes, key=lambda x: x[0])], len(lignes)
            dits.append(f"{qui} : bac {bac}, {faites} étiquette{'s' if faites > 1 else ''}. {transport}")
        else:
            # typed as text (an order the CRM does not know), or not one line readable: never an empty
            # parcel the packer could validate with a count of 0
            texte = " ".join(str(rv.get("produits") or "").split()) or "(produits non renseignés dans le CRM)"
            dits.append(f"{qui}, bac {bac} : produits saisis en texte dans le CRM (« {texte[:120]} ») : "
                        f"pas d'étiquettes, à préparer à la main. {transport}")
            fiche_lignes, attendu = [[texte, "", False]], None
        fiches.append({"e1": e1, "e2": str(rv.get("transporteur") or ""), "e4": bac,
                       "lignes": fiche_lignes, "titres": [], "attendu": attendu, "note": "",
                       "client": client})
    return {"labels": labels, "bins": bins, "fiches": fiches, "dits": dits}


# -- what the bench reads: the last « Préparer »'s renvois, in a file beside the memo, with the sheet
# orders they were prepared with. The bench reads the sheet and this file every 30 s.

def _occupe(faire):
    """faire(), tried again for half a second while Windows says the file is in use: the bench reads
    it while a click replaces it (as button._occupe_reessaye for the memo)."""
    for essai in range(10):
        try:
            return faire()
        except PermissionError:
            if essai == 9:
                raise
            time.sleep(0.05)


def noter(path: Path, tour: str, commandes, fiches: list[dict]) -> None:
    """`commandes`: the sheet's orders of the same click, which say whose paste these renvois belong to."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"id": tour, "commandes": sorted(commandes), "renvois": fiches},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    _occupe(lambda: tmp.replace(path))


def effacer(path: Path) -> None:
    try:
        _occupe(lambda: path.unlink(missing_ok=True))
    except OSError:
        pass


def du_poste(path: Path, dans_la_feuille=None) -> list[dict]:
    """The file's renvois; [] when there is none or it cannot be read (the bench keeps the parcels it
    has). `dans_la_feuille`: the orders the sheet lists now. When not one of the click's own orders
    is among them, the sheet has moved on to another paste (a hand paste, a version B day, the
    feature switched off): its renvois are no longer listed either, as its orders are not. Listed for
    ever, an unpacked renvoi came back into every day's lot and could keep a later order's bin."""
    try:
        d = json.loads(_occupe(lambda: path.read_text(encoding="utf-8")))
        fiches, commandes = d.get("renvois", []), set(d.get("commandes", []))
    except (OSError, ValueError, AttributeError, TypeError):
        return []
    if dans_la_feuille is not None and commandes and not commandes & set(dans_la_feuille):
        return []
    return [f for f in fiches if isinstance(f, dict) and est_renvoi(f.get("e1")) and f.get("e4")]


# -- the printed planning (Karol, 2026-11-12: "comme une commande normale"): the pickers work from the
# paper, one page per poste, and the sheet's planning never lists a renvoi (it is no sheet row).

def au_planning(postes: dict, fiches: list[dict], largeur: int, transporteur=lambda t: t) -> dict:
    """`postes` (button.picking_list: {poste letter: rows}) with the renvois `fiches` (du_poste) added,
    each as an order's rows: carrier, name on its first row, quantity, bin, name, product, weight; the
    other cells empty. One row per product and weight, its bags counted, as the sheet does. After its
    poste's orders: a renvoi's bin follows the export's last. A renvoi typed as text is one row of that
    text. A new dict; `postes` and its rows are left as they are."""
    out = {p: list(lignes) for p, lignes in postes.items()}
    for f in fiches:
        if not isinstance(f, dict):
            continue
        e1, bac = str(f.get("e1") or ""), str(f.get("e4") or "").strip()
        if not est_renvoi(e1) or not bac:
            continue
        sacs: dict[tuple[str, str], int] = {}   # (product, weight) in the bench's order, its bags counted
        for l in f.get("lignes") or []:
            if isinstance(l, (list, tuple)) and l and str(l[0]).strip():
                cle = (str(l[0]).strip(), str(l[1]).strip() if len(l) > 1 else "")
                sacs[cle] = sacs.get(cle, 0) + 1
        rangees = out.setdefault(bac[0].upper(), [])
        for i, ((nom, poids), n) in enumerate(sacs.items()):
            g = re.fullmatch(r"(\d+) g", poids)   # the bench's "10 g" as the sheet writes it: "10 grammes"
            poids = f"{g.group(1)} gramme{'s' if int(g.group(1)) > 1 else ''}" if g else poids
            r = [transporteur(str(f.get("e2") or "")), "" if i else e1, "", str(n), bac, e1, nom, poids]
            rangees.append(r + [""] * (largeur - len(r)))
    return dict(sorted(out.items()))
