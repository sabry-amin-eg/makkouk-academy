"""Inventory accounting audit for the synthetic MAKKOUK Industrial V2 dataset."""
import csv
from pathlib import Path
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[1]/"03_Practice_Data"/"INDUSTRIAL_V2"
def load(name):
    with (ROOT/name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))
def audit():
    products=load("products_100.csv")
    movements=load("inventory_movements_500.csv")
    balances={row["sku"]:int(row["opening_qty"]) for row in products}
    assert len(balances)==100, "Duplicate SKU detected"
    for row in movements:
        assert row["sku"] in balances, "Movement unknown SKU"
        assert row["movement_type"] in ("IN", "OUT")
        qty=int(row["qty"])
        assert qty>0
        balances[row["sku"]]+=qty*(1 if row["movement_type"]=="IN" else -1)
    print("Total closing inventory units:",sum(balances.values()))
    print("SKUs below zero (simulation flags):",sum(v<0 for v in balances.values()))
    return balances
if __name__=="__main__": audit()
