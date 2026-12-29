import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from analyze import analyze
from report import build


class AnalysisTests(unittest.TestCase):
    def test_inventory(self):
        inv = analyze()["inventory"]
        self.assertEqual(sum(r["records"] for r in inv.values()), 22243)
        self.assertEqual(sum(r["unique_ids"] for r in inv.values()), 21912)
        top = analyze()["concentration"]["10"]["Merchandise"]
        self.assertEqual(top["identified_listings"], 4128)
        self.assertAlmostEqual(top["share"], 1827/4128)

    def test_partial_tie_at_cutoff(self):
        from analyze import concentration
        data = [dict(sample="A", listings=7, sellers=2), dict(sample="A", listings=3, sellers=4)]
        ranks = concentration(data, [1, 3, 10])
        self.assertEqual(ranks["3"]["A"]["top_listings"], 17)
        self.assertEqual(ranks["10"]["A"]["share"], 1)
        with self.assertRaises(ValueError):
            concentration(data, [0])

    def test_pooled_predictions(self):
        result = analyze()
        self.assertEqual(result["historical_and_sample"]["no_matching_terms"], 1121)
        for key, metrics in result["validation"].items():
            self.assertEqual(sum(c["predicted"] for c in metrics["classes"].values()), 273)
        self.assertAlmostEqual(result["validation"]["Character TF-IDF"]["macro_f1"], 0.963177, places=5)

    def test_report_contains_results_and_controls(self):
        with tempfile.TemporaryDirectory() as dest:
            build(Path(dest))
            html = (Path(dest) / "index.html").read_text(encoding="utf-8")
            self.assertNotIn("@@", html)
            self.assertIn("choose('", html)
            self.assertNotIn('<script src=', html)
            data = json.loads(html.split("const d=", 1)[1].split(";\n", 1)[0])
            self.assertEqual(data.keys(), analyze().keys())
            ET.parse(Path(dest) / "summary.svg")
