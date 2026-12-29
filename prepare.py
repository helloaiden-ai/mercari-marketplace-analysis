"""Build public frequency tables and evaluate title classifiers from private exports."""
from argparse import ArgumentParser
from pathlib import Path
import json
import re
import unicodedata

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import GroupKFold

ROOT = Path(__file__).resolve().parent
LABELS = {"明信片": "Postcard", "徽章": "Badge", "杯垫": "Coaster", "色紙": "Art board",
          "ホルダー": "Holder", "10cm毛绒玩偶": "10 cm plush"}
STATUS = {"ITEM_STATUS_ON_SALE": "Active", "ITEM_STATUS_TRADING": "In progress",
          "ITEM_STATUS_SOLD_OUT": "Sold"}


def summarize(frames):
    rows, hist, prices = [], [], []
    seen = set()
    for sample, frame in frames.items():
        subset = frame[["ID", "卖家ID", "当前状态", "价格"]].copy()
        subset.columns = ["listing", "seller", "status", "price"]
        subset["price"] = pd.to_numeric(subset["price"], errors="raise")
        unique = subset.drop_duplicates()
        if (unique.listing.duplicated().any() or unique.listing.eq("").any()
                or seen.intersection(unique.listing)):
            raise ValueError("Check missing, conflicting or cross-sample listing IDs")
        if not unique.status.isin(STATUS).all() or not unique.price.gt(0).all():
            raise ValueError("Unexpected status or asking price")
        seen.update(unique.listing)
        active = unique.loc[unique.status.eq("ITEM_STATUS_ON_SALE")]
        known = active.loc[~active.seller.isin(["", "0"])]
        counts = {name: int(unique.status.eq(key).sum()) for key, name in STATUS.items()}
        rows.append([sample, len(frame), len(unique), counts["Active"], counts["In progress"],
                     counts["Sold"], len(active) - len(known)])
        frequency = known.groupby("seller").size().value_counts().sort_index()
        hist.extend([sample, n, k] for n, k in frequency.items())
        for cutoff in [0.25, 0.5, 0.75]:
            prices.append([sample, cutoff, active.price.quantile(cutoff)])
    return {
        "inventory": pd.DataFrame(rows, columns=["sample", "records", "unique_ids", "active",
                                                 "in_progress", "sold", "unidentified_active"]),
        "seller_frequency": pd.DataFrame(hist, columns=["sample", "listings", "sellers"]),
        "asking_price": pd.DataFrame(prices, columns=["sample", "quantile", "jpy"])
    }


def normalize(title):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", title).casefold()).strip()


def evaluate(frame):
    manual = frame.loc[frame["手动类型"].ne("")].copy()
    new = frame.loc[frame["手动类型"].eq("")]
    assigned = new[~new["预测类型"].isin(["", "未确定"])]
    # Reconstruct the historical word vocabulary, before the new normalization.
    def terms(title):
        return set(re.findall(r"(?u)\b\w\w+\b", title.lower()))
    vocab = set().union(*manual["描述"].map(terms))
    if len(vocab) > 1000:
        raise ValueError("Recreate the original feature cap before auditing.")
    empty = assigned[assigned["描述"].map(lambda text: vocab.isdisjoint(terms(text)))]
    audit = dict(labelled=len(manual), unlabelled=len(new), assigned=len(assigned),
                 no_matching_terms=len(empty), postcards=int(empty["预测类型"].eq("明信片").sum()))

    # Small classes do not support separate estimates. This is a closed-set experiment.
    manual["label"] = manual["手动类型"].str.strip().map(LABELS)
    usable = manual.dropna(subset=["label"])
    x = usable["描述"].map(normalize).to_numpy()
    y = usable.label.to_numpy()
    groups = np.array([re.sub(r"\W+", "", title) for title in x])
    names = list(LABELS.values())
    results = []
    for fold, (train, test) in enumerate(GroupKFold(n_splits=5).split(x, y, groups), 1):
        if set(groups[train]).intersection(groups[test]):
            raise ValueError("Repeated normalized title crossed a validation fold")
        majority = pd.Series(y[train]).mode().iloc[0]
        for kind in ["Majority", "Word TF-IDF", "Character TF-IDF"]:
            if kind == "Majority":
                predicted = np.repeat(majority, len(test))
            else:
                vectorizer = (TfidfVectorizer(max_features=1000) if kind == "Word TF-IDF"
                              else TfidfVectorizer(analyzer="char", ngram_range=(2, 4)))
                model = RandomForestClassifier(n_estimators=150, random_state=42, n_jobs=2)
                model.fit(vectorizer.fit_transform(x[train]), y[train])
                predicted = model.predict(vectorizer.transform(x[test]))
            for actual in names:
                for guess in names:
                    count = int(((y[test] == actual) & (predicted == guess)).sum())
                    if count:
                        results.append([kind, fold, actual, guess, count])
    audit.update(evaluated=len(y), groups=len(set(groups)), classes=names)
    return audit, pd.DataFrame(results, columns=["model", "fold", "actual", "predicted", "n"])


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    for name in ["merchandise", "puzzles", "predictions"]:
        cli.add_argument(name, type=Path)
    cli.add_argument("--out", type=Path, default=ROOT / "data")
    args = cli.parse_args()
    def read(path):
        return pd.read_excel(path, dtype=str, keep_default_na=False)
    tables = summarize({"Merchandise": read(args.merchandise), "Puzzles": read(args.puzzles)})
    audit, tables["validation"] = evaluate(read(args.predictions))
    args.out.mkdir(exist_ok=True, parents=True)
    for name, table in tables.items():
        table.to_csv(args.out / f"{name}.csv", index=False, lineterminator="\n")
    (args.out / "audit.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    print(audit)
