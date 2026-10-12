"""The bench keeps the note it first saw for each order (feedback 9-12 Oct, bug 2, plan item 6).

458679 (A13) was read on 9 Oct with the station's 08:16 paste, Jay's « Ajouter 4 g WHITE WIDOW V3 ;
ajouter 2 g QUEEN CALI HAZE ; retirer 4 g AMNESIA HAZE » on it. On 10 Oct a paste made by hand (bench
reading 37377) gave 44 orders their bins and no export row: the bench wrote "" over its note, carrier
« ? » and no name (software/History/cbdoo.db), and rebuilt its list without Jay's bags. The labels
were printed once, from the first note: a later paste never changes what is in the bin, Jay's later
changes come from the shop (note_site) and sav_de.
"""

import json
from datetime import datetime

from cbdoo import db
from cbdoo.poste import Poste, button, commandes_de_la_feuille

T = button.TABS
NOTE_458679 = ("Ajouter 4 g WHITE WIDOW V3 ; ajouter 2 g QUEEN CALI HAZE ; retirer 4 g AMNESIA HAZE "
               "\u2014 remplacement de cadeau + geste co.")


class Clock:
    def __init__(self, quand):
        self.t = quand.timestamp()

    def __call__(self):
        return self.t


class Feuille:
    """The sheet as the Sheets API answers it: tab -> rows."""

    def __init__(self, tabs):
        self.tabs = tabs
        self.titles = list(tabs)

    def get(self, tab, cells):
        return self.tabs.get(tab, [])

    def get_many(self, ranges):
        return [self.get(t, c) for t, c in ranges]


def _export(*commandes):
    """The paste tab: (order, note, name) rows, each with its gift line, as the 08:05 export had them."""
    head = button.pad(["Order Number", "Order Status", "Order Date", "Customer Note"], button.EXPORT_WIDTH)
    head[7], head[8], head[24] = "First Name (Shipping)", "Last Name (Shipping)", "Shipping Method Title"
    head[button.ITEM], head[button.QTY] = "Item Name", "Quantity (- Refund)"
    rows = [head]
    for e1, note, nom in commandes:
        r = button.pad([e1, "processing", "", note], button.EXPORT_WIDTH)
        r[7], r[8], r[24] = nom, "", "GLS Domicile"
        r[button.ITEM], r[button.QTY] = "&#x1f381; - AMNESIA HAZE - 4 grammes", "1"
        rows.append(r)
    return rows


def _feuille_9_oct():
    """The real A13 of 9 Oct 08:16 (historique/2026-10-09 0816 EXPORT ETIQUETTE.xlsx): the report's three
    rows, the sheet's two echo rows of Jay's lines (KDO tab, printed AMNESIA HAZE), the product base."""
    return Feuille({
        T["paste"]: _export(("458679", NOTE_458679, "Client A13")),
        T["first_bin"]: [], T["active_bins"]: [], T["boxes"]: [],
        T["report"]: [["Emplacement"], ["", "", "sum"],
                      ["A13", "BLUE SHERBET - 10 grammes", "1", "4390", "Fleur", "1", "CBD", "BLUE SHERBET", "10"],
                      ["A13🎁", "AMNESIA HAZE - 4 grammes", "1", "4392", "Fleur", "2", "CBD", "AMNESIA HAZE", "4"],
                      ["A13", "LIFTER USA - 10 grammes", "1", "4475", "Fleur", "2", "CBD hydro", "LIFTER USA", "10"]],
        T["kdo"]: [["A13", "QUEEN CALI HAZE - 2 grammes", "1", "4392", "Fleur", "1", "CBD", "AMNESIA HAZE", "2"],
                   ["A13", "WHITE WIDOW V3 - 4 grammes", "1", "4392", "Fleur", "1", "CBD", "AMNESIA HAZE", "4"]],
        T["order_bins"]: [["458679", "A13"]],
        button.PRODUCT_DB_TAB: [["4399", "1", "Fleur", "CBD", "WHITE WIDOW V3", ""],
                                ["4388", "1", "Fleur", "CBD hydro", "QUEEN CALI HAZE", ""]],
    })


JAY = [("QUEEN CALI HAZE", "2 g"), ("WHITE WIDOW V3", "4 g"), ("BLUE SHERBET", "10 g"), ("LIFTER USA", "10 g")]


def test_458679_keeps_its_note_and_jays_bags_after_the_10_oct_hand_paste(tmp_path):
    feuille = _feuille_9_oct()
    clock = Clock(datetime(2026, 10, 9, 8, 17))
    shop = {"458679": NOTE_458679}
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", source=lambda: commandes_de_la_feuille(feuille),
              now=clock, notes_site=lambda e1s: {e: shop[e] for e in e1s if e in shop})
    p.charger()
    p.relire_notes()
    e = p.scan("A13")["commande"]
    # the station's paste: Jay's two bags, the gift he took back gone, nothing after the export
    assert [(l["nom"], l["var"]) for l in e["lignes"]] == JAY and e["sav"] is None
    p.coche(0)
    p.quitter()
    avant = dict(p._row("458679"))

    # Sat 10 Oct, reading 37377: the bins are there, the paste has another order's rows and none of A13's
    clock.t = datetime(2026, 10, 10, 10, 0).timestamp()
    feuille.tabs[T["paste"]] = _export(("458990", "", "Autre client"))
    (c,) = commandes_de_la_feuille(feuille)
    assert c["e1"] == "458679" and c["note"] is None                  # no row: no note known, not an empty one
    assert ["AMNESIA HAZE", "4 g", True] in c["lignes"]               # the reading's own list: the gift is back
    p.charger()
    apres = dict(p._row("458679"))
    assert apres["note_export"] == NOTE_458679                        # was "" on the laptop
    assert (apres["lignes"], apres["coches"], apres["attendu"]) == (avant["lignes"], avant["coches"], avant["attendu"])
    assert (apres["e2"], apres["client"]) == ("GLS", "Client A13")    # was « ? » and no name
    assert apres["lu"] > avant["lu"] and apres["lot"] == datetime(2026, 10, 10).toordinal()
    assert p.relire_notes() == 0                                      # the shop says what it said
    e = p.scan("A13")["commande"]
    assert [(l["nom"], l["var"]) for l in e["lignes"]] == JAY and e["sav"] is None
    assert e["coches"] == [True, False, False, False]                 # the packer's tick stayed


def _poste(tmp_path, commandes, shop):
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", source=lambda: commandes,
              now=Clock(datetime(2026, 10, 12, 9, 0)), notes_site=lambda e1s: {e: shop[e] for e in e1s if e in shop})
    p.charger()
    p.relire_notes()
    return p


def _commande(note, lignes, nom="Marie Curie"):
    return {"e1": "458779", "e2": "Chronopost", "e4": "A06", "attendu": len(lignes), "note": note, "client": nom,
            "lignes": [[n, v, False] for n, v in lignes]}


def test_an_older_or_empty_note_pasted_by_hand_never_replaces_it_and_jays_later_lines_still_show(tmp_path):
    note = "Ajouter 2 g GREEN BOMB."
    avec = [("GREEN BOMB", "2 g"), ("ZUSHI", "4 g")]                    # as the station printed it
    commandes = [_commande(note, avec)]
    shop = {"458779": note}
    p = _poste(tmp_path, commandes, shop)
    p.scan("A06")
    p.coche(1)
    p.quitter()
    for vieille in ("", "Merci de bien emballer"):                   # an export from before Jay's line
        commandes[:] = [_commande(vieille, [("ZUSHI", "4 g")], nom="")]
        p.charger()
        row = p._row("458779")
        assert row["note_export"] == note and row["client"] == "Marie Curie"
        e = p.scan("A06")["commande"]
        assert [(l["nom"], l["var"]) for l in e["lignes"]] == avec and e["coches"] == [False, True]
        assert e["sav"] is None
        p.quitter()
    # Jay writes once more after the export: the band and the bag, through the shop's note (sav_de)
    shop["458779"] = note + "\nAjouter 1 g GORILLA GLUE."
    assert p.relire_notes() == 1
    e = p.scan("A06")["commande"]
    assert e["sav"] == {"lignes": ["Ajouter 1 g GORILLA GLUE"], "delta": 1}
    assert [(l["nom"], l["sav"]) for l in e["lignes"]] == [("GREEN BOMB", None), ("ZUSHI", None),
                                                            ("GORILLA GLUE", "ajout")]


def test_a_paste_carrying_jays_live_note_replaces_it(tmp_path):
    """A hand paste read first, then the station's « Préparer »: it pastes the shop's live note and prints
    from it, so that note and its lines are the parcel's. Read before the bench had the shop's note, the
    station's paste is kept out once and taken at the next reading."""
    commandes = [_commande("", [("ZUSHI", "4 g")])]                   # the team's paste, before Jay's line
    shop = {"458779": ""}
    p = _poste(tmp_path, commandes, shop)
    live = "Ajouter 2 g GREEN BOMB."
    shop["458779"] = live
    imprime = [("GREEN BOMB", "2 g"), ("ZUSHI", "4 g")]
    commandes[:] = [_commande(live, imprime)]                        # the station's paste, read at once
    p.charger()
    assert p._row("458779")["note_export"] == ""                      # the bench has not read the shop yet
    assert p.relire_notes() == 1
    assert p.scan("A06")["commande"]["sav"] == {"lignes": ["Ajouter 2 g GREEN BOMB"], "delta": 1}
    p.quitter()
    p.charger()                                                       # 30 s later: Jay's note, the station's lines
    row = p._row("458779")
    assert row["note_export"] == live
    e = p.scan("A06")["commande"]
    assert [(l["nom"], l["var"]) for l in e["lignes"]] == imprime and e["sav"] is None


def test_an_order_first_read_without_its_row_takes_the_first_real_note(tmp_path):
    """No row, no note known (NULL): the first paste that has the order's row gives it. The open parcel
    keeps its lines, and so the note they were built from, until it is left."""
    commandes = [_commande(None, [("ZUSHI", "4 g")], nom="")]
    p = _poste(tmp_path, commandes, {})
    assert p._row("458779")["note_export"] is None
    p.scan("A06")
    note = "Ajouter 2 g GREEN BOMB."
    commandes[:] = [_commande(note, [("GREEN BOMB", "2 g"), ("ZUSHI", "4 g")])]
    p.charger()
    row = p._row("458779")
    assert row["note_export"] is None and len(json.loads(row["lignes"])) == 1
    p.quitter()
    p.charger()
    row = p._row("458779")
    assert row["note_export"] == note and row["client"] == "Marie Curie"
    assert [(l["nom"], l["var"]) for l in p.scan("A06")["commande"]["lignes"]] == [("GREEN BOMB", "2 g"),
                                                                                    ("ZUSHI", "4 g")]
