"""Check the generated analysis artifacts with the standard library test runner."""
import unittest
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


class OutputTests(unittest.TestCase):
    def test_cleaning_funnel(self):
        counts = pd.read_csv(DATA / "quality_checks.csv").set_index("issue").affected
        self.assertEqual(counts.raw_rows, sum(counts[k] for k in [
            "duplicate_rows_removed", "test_orders_removed", "refund_rows",
            "cancelled_orders", "delivered_orders"]))
        self.assertEqual(counts.unmapped_city_rows, 0)
        self.assertEqual(counts.unlinked_refunds, 0)

    def test_answers_and_queries(self):
        answers = pd.read_csv(DATA / "answer_table.csv")
        self.assertEqual(answers["#"].tolist(), list(range(1, 13)))
        for path in answers["Query file"]:
            self.assertTrue((ROOT / path).is_file(), path)
        self.assertTrue(answers.Answer.notna().all())

    def test_order_grain_and_costs(self):
        with duckdb.connect() as con:
            path = (DATA / "orders_clean_delivered.parquet").as_posix()
            n, distinct_n, cost_n, weeks = con.execute(f"""
                SELECT count(*), count(DISTINCT order_id),
                       count(rider_cost_per_order), count(DISTINCT week_no)
                FROM read_parquet('{path}')
            """).fetchone()
        self.assertEqual(n, distinct_n)
        self.assertEqual(n, cost_n)
        self.assertEqual(weeks, 16)

    def test_experiment_intervals(self):
        metrics = pd.read_csv(DATA / "experiment_metrics.csv")
        self.assertTrue((metrics.ci95_low <= metrics.difference).all())
        self.assertTrue((metrics.difference <= metrics.ci95_high).all())
        lift = pd.read_csv(DATA / "experiment_lift.csv").iloc[0]
        self.assertLess(lift.ci95_low_pct, lift.lift_pct)
        self.assertLess(lift.lift_pct, lift.ci95_high_pct)

    def test_reference_comparison(self):
        comparison = pd.read_csv(DATA / "attachment_comparison.csv").set_index("metric")
        self.assertTrue(comparison.loc["Q1 delivered orders", "matches"])
        self.assertTrue(comparison.loc["Q11 UTC rows", "matches"])
        self.assertFalse(comparison.loc["Q3 total orders", "matches"])
        adjusted = pd.read_csv(DATA / "refund_adjusted_economics.csv")
        self.assertEqual(len(adjusted[adjusted.city.isna()]), 2)


if __name__ == "__main__":
    unittest.main()
