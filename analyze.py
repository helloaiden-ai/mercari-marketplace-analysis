"""Recompute the marketplace KPIs and pooled out-of-fold metrics offline."""
import csv
import json
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parent


def read(name):
    with (ROOT / "data" / (name + ".csv")).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def concentration(rows, cutoffs):
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE seller_frequency (
        sample TEXT, listings INTEGER CHECK(listings > 0),
        sellers INTEGER CHECK(sellers > 0), PRIMARY KEY(sample, listings))""")
    db.executemany("INSERT INTO seller_frequency VALUES (?, ?, ?)",
                   [(r["sample"], int(r["listings"]), int(r["sellers"])) for r in rows])
    sql = (ROOT / "concentration.sql").read_text(encoding="utf-8")
    result = {}
    for k in cutoffs:
        if k <= 0:
            raise ValueError("A rank cutoff must be positive")
        result[str(k)] = {row["sample"]: dict(row) for row in db.execute(sql, {"k": k})}
    db.close()
    return result


def score(rows, labels):
    total = sum(int(r["n"]) for r in rows)
    per_class = {}
    for label in labels:
        actual = sum(int(r["n"]) for r in rows if r["actual"] == label)
        predicted = sum(int(r["n"]) for r in rows if r["predicted"] == label)
        correct = sum(int(r["n"]) for r in rows if r["actual"] == r["predicted"] == label)
        if not actual:
            raise ValueError(f"No support for {label}")
        per_class[label] = dict(support=actual, correct=correct, predicted=predicted,
                                f1=2 * correct / (actual + predicted))
    if sum(c["support"] for c in per_class.values()) != total:
        raise ValueError("Unexpected class")
    return dict(n=total, accuracy=sum(c["correct"] for c in per_class.values()) / total,
                macro_f1=sum(c["f1"] for c in per_class.values()) / len(labels),
                classes=per_class)


def analyze():
    ranks = concentration(read("seller_frequency"), [1, 5, 10, 20, 50])
    inventory = {}
    for row in read("inventory"):
        sample = row.pop("sample")
        info = {key: int(count) for key, count in row.items()}
        if info["active"] + info["sold"] + info["in_progress"] != info["unique_ids"]:
            raise ValueError("Status counts do not reconcile")
        if info["active"] - info["unidentified_active"] != ranks["10"][sample]["identified_listings"]:
            raise ValueError("Unidentified sellers must be excluded from rank shares")
        info["price_jpy"] = {r["quantile"]: float(r["jpy"]) for r in read("asking_price")
                             if r["sample"] == sample}
        inventory[sample] = info
    audit = json.loads((ROOT / "data/audit.json").read_text(encoding="utf-8"))
    rows = read("validation")
    models = {}
    for name in sorted({r["model"] for r in rows}):
        selected = [r for r in rows if r["model"] == name]
        stats = score(selected, audit["classes"])
        if stats["n"] != audit["evaluated"] or len({r["fold"] for r in selected}) != 5:
            raise ValueError("Incomplete cross-validation table")
        models[name] = stats
    return dict(inventory=inventory, concentration=ranks, historical_and_sample=audit,
                validation=models)


if __name__ == "__main__":
    print(json.dumps(analyze(), indent=2))
