# Who supplies Mercari Japan's active listings?

**The ten largest identifiable sellers accounted for 44.3% of active offers in a character merchandise search and 5.1% in a puzzle category sample.** This makes seller concentration worth tracking alongside listing volume. A large catalogue can depend on only a few accounts.

[Executed notebook](analysis.ipynb) · [Analysis code](analyze.py) · [Offline report](docs/index.html)

![Seller concentration by search sample](docs/summary.svg)

## From search results to inventory

I collected two snapshots from Mercari Japan in July 2025 using a paginated Python workflow. The merchandise search used a character name with the game title *Love and Deepspace*. The puzzle search used a category filter. They used different sorting rules, so a sampled difference cannot establish a marketplace-wide category effect.

| Measure | Character merchandise | Puzzles |
|---|---:|---:|
| Retrieved records | 10,459 | 11,784 |
| Unique listing IDs | 10,141 | 11,771 |
| Active after deduplication | 4,454 | 9,956 |
| Active with unknown seller | 326 | 210 |
| Identifiable sellers | 730 | 6,669 |
| Top ten share of identifiable active offers | 1,827 / 4,128 | 494 / 9,746 |
| Median active asking price | ¥1,599 | ¥2,200 |
| Middle 50% of active asking prices | ¥999–2,777 | ¥1,280–3,900 |

The two samples contain **21,912 unique listing IDs across 22,243 records**. A listing may represent a bundle. Prices describe offers, and a sold status does not establish a sale date or a sell-through rate.

**Why exclude seller ID zero?** In merchandise, treating 326 unidentified active offers as one account would make that placeholder the largest seller. I kept these offers in inventory and pricing statistics and excluded them from seller rankings. The [SQLite query](concentration.sql) ranks seller groups from a frequency table, including ties that cross the requested cutoff. Its results can be reproduced without releasing account identifiers.

## When a classifier should abstain

The historical word-based model assigned labels to 4,184 of 9,185 unlabelled records at a 0.60 score threshold. That measures **45.6% coverage**. Among the assigned titles, 1,121 had no terms in the training vocabulary. All 1,121 received the postcard label. A confidence threshold alone failed to catch those cases.

I compared a training-fold majority rule with two random forests using word tokens or character sequences of length 2–4. The comparison covers the six labels with at least 15 examples, 273 of the 303 manually labelled rows. Normalisation and punctuation removal for grouping produced 201 title groups. Five-fold grouped cross-validation kept each group on one side of the split and fitted the vocabulary inside each training fold.

| Method | Macro F1 | Accuracy |
|---|---:|---:|
| Majority baseline | 0.101 | 43.2% |
| Word TF-IDF | 0.867 | 86.1% |
| Character TF-IDF | **0.963** | **96.3%** |

These scores pool out-of-fold predictions on a small, selected six-class sample. They do not measure performance on rare labels, new sellers, or all unlabelled listings. The new comparison assigns a class to every test row. Its task differs from the original thresholded run.

**Next test.** Route empty vectors and unfamiliar products to review. Draw a fresh random sample across sellers, include rare classes and measure accuracy at several coverage levels before automating labels.

## What the public files contain

- [Inventory](data/inventory.csv), [price quartiles](data/asking_price.csv) and [seller frequencies](data/seller_frequency.csv) support the marketplace analysis. Each frequency row counts sellers with a given number of active listings.
- [Historical counts](data/audit.json) and [fold-level confusion counts](data/validation.csv) support the classifier audit. The original classification workbook lacks listing IDs. The classification analysis is separate from the inventory counts.
- [Preparation code](prepare.py) reads private Excel exports. Listing titles, seller IDs, network requests and browser credentials are excluded. The code retains the original input field names for compatibility.

## Reproduce the public analysis

Use Python 3.11 or later from the repository root. The [notebook](analysis.ipynb) includes saved outputs. The interactive report runs offline. Download the repository and open [docs/index.html](docs/index.html) in a browser to use its controls.

```bash
python -m pip install -r requirements.txt
python analyze.py
python report.py
python -m unittest discover -s tests -v
```

### Optional private rebuild

With the original exports, install the training dependencies and supply the two inventory snapshots followed by the historical predictions. Each input path is a positional argument. The example uses local aliases.

```bash
python -m pip install -r requirements-private.txt
python prepare.py private/merchandise.xlsx private/puzzles.xlsx private/predictions.xlsx --out private/rebuilt
```

Compare the rebuilt aggregates to the checked-in tables before replacing any results. The historical random forest was unseeded. The audit reads its saved output and the new validation uses a fixed seed.
