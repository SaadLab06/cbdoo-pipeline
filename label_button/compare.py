"""The team's EXPORT ÉTIQUETTE next to the button's, label by label.

    python label_button\\compare.py TEAM.xlsx [BUTTON.xlsx]

BUTTON defaults to the newest EXPORT ETIQUETTE file under label_button/out. Used on Lukas's
file (2026-09-15), then every day of the trial week (PLAN.md phase 6). Exit code 0 only when
both files hold the same labels in the same order.
"""
import argparse
import sys
from collections import Counter
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from button import GIFT, HERE, cell_text, norm

LIMIT = 40  # lines per kind of difference; a wrong layout would otherwise print every label


def read_table(path: Path):
    """(tab, header, rows) from the first tab with an "Emplacement" cell in its first 10 rows.
    No such tab: the first tab, header None, columns compared by position."""
    wb = load_workbook(path, read_only=True, data_only=True)
    tables = []
    for ws in wb.worksheets:
        rows = [[" ".join(cell_text(v).split()) for v in r] for r in ws.iter_rows(values_only=True)]
        tables.append((ws.title, [r for r in rows if any(r)]))
    wb.close()
    for tab, rows in tables:
        at = next((i for i, r in enumerate(rows[:10]) if "EMPLACEMENT" in map(norm, r)), None)
        if at is not None:
            return tab, rows[at], rows[at + 1:]
    return tables[0][0], None, tables[0][1]


def column_map(team_header, button_header) -> dict:
    """team column -> button column. Same name first, the k-th "Catégorie de produit" to the
    k-th; then the same position when that button column is still free."""
    free = {}
    for i, h in enumerate(button_header):
        free.setdefault(norm(h), []).append(i)
    cols = {j: free[norm(h)].pop(0) for j, h in enumerate(team_header) if free.get(norm(h))}
    for j in range(min(len(team_header), len(button_header))):
        if j not in cols and j not in cols.values():
            cols[j] = j
    return dict(sorted(cols.items()))  # the team file's column order, for printing rows


def _left(rows, extra: Counter) -> list:
    """The rows of `rows` counted in `extra`, in file order."""
    extra, kept = Counter(extra), []
    for r in rows:
        if extra[r] > 0:
            extra[r] -= 1
            kept.append(r)
    return kept


def _span(bins) -> str:
    return f"{bins[0]} to {bins[-1]}" if bins else "none"


def compare(team, button):
    """(report lines, same). `team` and `button` come from read_table."""
    (t_tab, t_head, t_rows), (b_tab, b_head, b_rows) = team, button
    out = [f"Team:   tab « {t_tab} », {len(t_rows)} labels",
           f"Button: tab « {b_tab} », {len(b_rows)} labels", ""]
    if t_head is None:
        out.append("No « Emplacement » header in the team file: columns compared by position.")
        t_head = [""] * max(map(len, t_rows), default=0)
    cols = column_map(t_head, b_head)
    tj, bi = list(cols), list(cols.values())
    T = [tuple(r[j] if j < len(r) else "" for j in tj) for r in t_rows]
    B = [tuple(r[i] if i < len(r) else "" for i in bi) for r in b_rows]
    name = [b_head[i] for i in bi]

    out.append("Columns (team -> button, longest team text):")
    for j, h in enumerate(t_head):
        longest = max((len(r[j]) for r in t_rows if j < len(r)), default=0)
        target = b_head[cols[j]] if j in cols else "(not compared)"
        out.append(f"  {get_column_letter(j + 1)} {h or '?'} -> {target} ({longest})")
    unused = [h for i, h in enumerate(b_head) if i not in bi]
    if unused:
        out.append(f"  button columns not in the team file: {', '.join(unused)}")

    k_bin = bi.index(0) if 0 in bi else None
    k_prod = next((bi.index(i) for i in (1, 7) if i in bi), None)
    if k_bin is not None:
        def bins(rows):
            return sorted({r[k_bin].replace(GIFT, "").split(".")[0] for r in rows if r[k_bin]})
        tb, bb = bins(T), bins(B)
        out += ["", f"Bins: team {len(tb)} ({_span(tb)}), button {len(bb)} ({_span(bb)})"]
        if tb != bb:
            out.append(f"  only team: {', '.join(sorted(set(tb) - set(bb))) or '-'}; "
                       f"only button: {', '.join(sorted(set(bb) - set(tb))) or '-'}")
            out.append("  Other bins = other orders or another first bin: rerun the button on "
                       "the same export before reading the differences below.")

    if T == B:
        return out + ["", "Same labels, same order."], True
    t_left, b_left = _left(T, Counter(T) - Counter(B)), _left(B, Counter(B) - Counter(T))
    if not t_left and not b_left:
        i = next(i for i, (a, b) in enumerate(zip(T, B)) if a != b)
        return out + ["", f"Same labels, different order. First at label {i + 1}:",
                      f"  team:   {' | '.join(T[i])}", f"  button: {' | '.join(B[i])}"], False

    changed = []
    if k_bin is not None or k_prod is not None:
        def key(r):
            return tuple(norm(r[k]) for k in (k_bin, k_prod) if k is not None)
        for t in list(t_left):
            b = next((b for b in b_left if key(b) == key(t)), None)
            if b is not None:
                t_left.remove(t)
                b_left.remove(b)
                changed.append((t, b))
    out += ["", f"Differences: {len(changed)} changed, {len(t_left)} only in team, "
                f"{len(b_left)} only in button"]
    for t, b in changed[:LIMIT]:
        label = " ".join(t[k] for k in (k_bin, k_prod) if k is not None)
        fields = "; ".join(f'{name[k]} button "{b[k]}" team "{t[k]}"'
                           for k in range(len(t)) if t[k] != b[k])
        out.append(f"  {label}: {fields}")
    for tag, rows in (("only team:  ", t_left), ("only button:", b_left)):
        out += [f"  {tag} {' | '.join(r)}" for r in rows[:LIMIT]]
    if max(len(changed), len(t_left), len(b_left)) > LIMIT:
        out.append(f"  (lists cut at {LIMIT})")
    return out, False


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):  # 🎁 in a Windows console
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="EXPORT ÉTIQUETTE de l'équipe vs celui du bouton.")
    ap.add_argument("team", type=Path)
    ap.add_argument("button", type=Path, nargs="?")
    args = ap.parse_args(argv)
    button = args.button or max((HERE / "out").rglob("EXPORT ETIQUETTE*.xlsx"),
                                key=lambda p: p.stat().st_mtime)
    print(f"Team file:   {args.team}\nButton file: {button}\n")
    lines, same = compare(read_table(args.team), read_table(button))
    print("\n".join(lines))
    return 0 if same else 1


if __name__ == "__main__":
    raise SystemExit(main())
