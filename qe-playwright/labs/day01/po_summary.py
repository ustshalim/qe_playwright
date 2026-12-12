"""Day 1 lab: summarise purchase orders.  Run:  python labs/day01/po_summary.py"""
import csv
from pathlib import Path


def summarise(rows):
    """Return {"count": number of orders, "open_qty": total quantity of Open orders,
    "closed": list of PO numbers with status Closed}."""
    # TODO: write this function (see Day 1, Concept 1, Unguided practice)
    open_qty = sum(r["qty"] for r in rows if r["status"] == "Open")
    closed = [r["po"] for r in rows if r["status"] == "Closed"]
    return {"count": len(rows), "open_qty": open_qty, "closed": closed}
    raise NotImplementedError


def load_rows(path):
    with open(path, encoding="utf-8") as f:
        return [dict(r, qty=int(r["qty"])) for r in csv.DictReader(f)]


if __name__ == "__main__":
    rows = load_rows(Path(__file__).resolve().parents[2] / "data" / "purchase_orders.csv")
    print(summarise(rows))
