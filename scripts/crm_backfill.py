"""One-off: the label exports already in journal.csv, sent to the CRM's export route (2026-10-20).

The station sends every new export itself (software/cbdoo/api.py _crm_noter). This sends the ones made
before that Setup, read from a copy of the bench's Desktop\\Étiquettes du jour\\journal.csv. Same ids as
the station uses (the click time), so running it twice, or after the station already sent one, changes
nothing on the CRM side.

    python scripts/crm_backfill.py journal.csv                     # dry run: what would be sent
    python scripts/crm_backfill.py journal.csv --url https://.../api/expedition/exports --cle <secret>

An export = the lines of one click whose result starts with « fichier écrit » (a blocked or « à compléter »
click printed nothing). An « annulée : préparation de HH:MM » line cancels the latest earlier export of the
same file prepared at HH:MM, as the station's « Annuler » does.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "software"))
from cbdoo.journal import Refuse, poster_crm  # noqa: E402

QUAND = re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d(:\d\d)?")
ANNULEE = re.compile(r"annulée : préparation de (\d\d:\d\d)")


def _iso(quand: str) -> str:
    """journal.csv's times are the bench's, in France: read as Paris time whatever PC runs this (summer +02,
    winter +01). astimezone() on a PC in Algeria put every summer export an hour off."""
    from zoneinfo import ZoneInfo
    fmt = "%Y-%m-%d %H:%M:%S" if quand.count(":") == 2 else "%Y-%m-%d %H:%M"
    return datetime.strptime(quand, fmt).replace(tzinfo=ZoneInfo("Europe/Paris")).isoformat(timespec="seconds")


def lire(chemin: Path) -> list[dict]:
    """The messages, in journal order: exports, then each cancel after its export."""
    exports: dict[tuple[str, str], dict] = {}
    messages: list[dict] = []
    with chemin.open(encoding="utf-8-sig", errors="replace", newline="") as f:
        for r in csv.reader(f, delimiter=";"):
            if len(r) < 7 or not QUAND.fullmatch(r[0].strip()):
                continue   # the header, or a line Excel reformatted
            quand, fichier, commande, bac, site, resultat = (r[0].strip(), r[1].strip(), r[2].strip(),
                                                            r[3].strip(), r[5].strip(), r[6].strip())
            annulee = ANNULEE.match(resultat)
            if annulee:
                vise = next((e for e in reversed(messages) if e["type"] == "export" and e["fichier"] == fichier
                             and e["id"][11:16] == annulee.group(1)), None)
                if vise is not None:
                    messages.append({"id": vise["id"], "type": "annulation", "quand": _iso(quand)})
                continue
            # « fichier écrit », an order the sheet gave no bin (« préparée à la main »), or labels written
            # but not noted (« Étiquettes écrites dans »): the station sends those three too
            if not commande or not (resultat.startswith("fichier écrit") or "préparée à la main" in resultat
                                    or "Étiquettes écrites dans" in resultat):
                continue
            e = exports.get((quand, fichier))   # two files in one minute: old lines are to the minute only
            if e is None:
                e = exports[(quand, fichier)] = {"id": quand, "type": "export", "quand": _iso(quand), "fichier": fichier,
                                      "verification_site": site, "commandes": []}
                messages.append(e)
            e["commandes"].append({"commande": commande, "bac": bac or None})
    return messages


def main() -> int:
    a = argparse.ArgumentParser()
    a.add_argument("journal", type=Path)
    a.add_argument("--url", default="")
    a.add_argument("--cle", default="")
    args = a.parse_args()
    messages = lire(args.journal)
    n = sum(m["type"] == "export" for m in messages)
    print(f"{n} exports, {len(messages) - n} annulations, "
          f"{sum(len(m.get('commandes', [])) for m in messages)} lignes de commande")
    if not args.url:
        for m in messages:
            print(m["type"], m["id"], len(m.get("commandes", [])))
        return 0
    envoyer = poster_crm(args.url, args.cle)
    for m in messages:   # in order and stopping at the first failure: a cancel never arrives before its export
        try:
            envoyer(m)
        except Refuse as e:
            print(f"refusé {m['type']} {m['id']} : {e}")
        except Exception as e:  # noqa: BLE001
            print(f"ARRÊT à {m['type']} {m['id']} : {type(e).__name__}: {e} (relancer : rien ne sera doublé)")
            return 1
    print("envoyé")
    return 0


def _demo() -> None:
    """python scripts/crm_backfill.py --demo: a cancelled export and an order with no bin."""
    import tempfile
    lignes = ["date;export;commande;bac;étiquettes;site;résultat",
              "2026-09-30 10:55;a.xlsx;458001;A11;2;OK;fichier écrit",
              "2026-10-19 08:16:02;b.xlsx;458100;A15;1;OK;fichier écrit | SAV : tout vérifié",
              "2026-10-19 08:16:02;b.xlsx;458101;;;OK;pas de bac dans la feuille : préparée à la main",
              "2026-10-19 08:17:40;b.xlsx;;;;;annulée : préparation de 08:16 (2 commandes, bacs A15 à A15)",
              "2026-10-19 08:18:00;b.xlsx;458100;;;OK;à compléter : x",
              "2026-10-19 08:19:00;b.xlsx;458100;A11;1;OK;fichier écrit"]
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "journal.csv"
        p.write_text("\n".join(lignes) + "\n", encoding="utf-8-sig")
        m = lire(p)
    assert [(x["type"], x["id"]) for x in m] == [("export", "2026-09-30 10:55"), ("export", "2026-10-19 08:16:02"),
                                                ("annulation", "2026-10-19 08:16:02"), ("export", "2026-10-19 08:19:00")]
    assert m[1]["commandes"] == [{"commande": "458100", "bac": "A15"}, {"commande": "458101", "bac": None}]
    print("demo ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--demo"]:
        _demo()
    else:
        sys.exit(main())
