"""Rebuild the analysis from the supplied ZIP or an extracted dataset directory."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import tempfile
import zipfile

import duckdb
import numpy as np
import pandas as pd
from scipy import stats
import experiment_detail
import reference_comparison

ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = [
    "Delivered orders after cleaning (all 16 weeks)",
    "Net GMV by city since launch, ranked",
    "Night share since launch",
    "AOV, night and day since launch",
    "On-time percentage, night and day since launch",
    "Contribution margin per order, night and day since launch",
    "City with lowest night contribution margin per order",
    "Night repeat rate since launch",
    "Refund rate, night and day since launch",
    "Duplicate order rows removed",
    "Raw rows stamped in UTC",
    "Night orders per assigned user and lift",
]
QUERY_NAMES = [
    "q01_delivered_orders", "q02_net_gmv_by_city", "q03_night_share",
    "q04_aov", "q05_ontime", "q06_contribution_margin",
    "q07_worst_city_night_margin", "q08_night_repeat_rate",
    "q09_refund_rate", "q10_duplicates_removed", "q11_utc_rows",
    "q12_night_orders_per_user",
]


def format_answer(number: int, frame: pd.DataFrame) -> str:
    def fmt(value):
        if isinstance(value, (float, np.floating)):
            return f"{value:,.4f}" if number == 12 else f"{value:,.2f}"
        if isinstance(value, (int, np.integer)):
            return f"{value:,}"
        return str(value)

    fields = {
        1: ["delivered_orders_after_cleaning"],
        2: ["rank_by_net_gmv", "city", "net_gmv"],
        3: ["night_share_pct", "night_orders", "total_orders_since_launch"],
        4: ["band", "aov_gmv"], 5: ["band", "on_time_pct"],
        6: ["band", "contribution_margin_per_order"],
        7: ["city", "contribution_margin_per_night_order"],
        8: ["night_repeat_rate_pct", "customers_with_night_order"],
        9: ["band", "refund_rate_pct"], 10: ["duplicate_rows_removed"],
        11: ["utc_rows"],
        12: ["experiment_group", "assigned_users", "night_orders",
             "night_orders_per_user", "lift_pct"],
    }
    cols = fields[number]
    return " | ".join(", ".join(f"{key}={fmt(row[key])}" for key in cols)
                      for _, row in frame.iterrows())


def experiment(con: duckdb.DuckDBPyConnection, out: Path) -> None:
    """User-level ITT; ratio metrics use user-cluster bootstrap resampling."""
    users = con.execute("""
        SELECT e.customer_id, e.experiment_group, c.city,
               count(o.order_id) FILTER (WHERE o.since_launch AND o.is_night) n,
               coalesce(sum(o.gmv) FILTER (WHERE o.since_launch AND o.is_night), 0) gmv,
               coalesce(sum(o.net_revenue_before_costs - o.rider_cost_per_order
                            - o.packaging_cost)
                        FILTER (WHERE o.since_launch AND o.is_night), 0) variable_cm,
               count(o.order_id) FILTER (WHERE NOT o.since_launch) pre_orders
        FROM experiment e LEFT JOIN customers c USING (customer_id)
        LEFT JOIN orders_costed o USING (customer_id)
        GROUP BY 1, 2, 3 ORDER BY e.customer_id
    """).df()
    if users.customer_id.duplicated().any():
        raise ValueError("Experiment or customer dimension has duplicate user IDs")
    free = users[users.experiment_group == "free_delivery"]
    control = users[users.experiment_group == "control"]
    if free.empty or control.empty:
        raise ValueError("Both experiment arms are required")
    rng = np.random.default_rng(42)

    def metrics(a):
        n, g, cm = a[:, 0], a[:, 1], a[:, 2]
        active = np.mean(n > 0)
        return np.array([n.mean(), active, n.mean() / active if active else np.nan,
                         g.sum() / n.sum() if n.sum() else np.nan, cm.mean()])

    a = free[["n", "gmv", "variable_cm"]].to_numpy(dtype=float)
    b = control[["n", "gmv", "variable_cm"]].to_numpy(dtype=float)
    draws = np.empty((2000, 5))
    lifts = np.empty(len(draws))
    for i in range(len(draws)):
        am = metrics(a[rng.integers(len(a), size=len(a))])
        bm = metrics(b[rng.integers(len(b), size=len(b))])
        draws[i] = am - bm
        lifts[i] = am[0] / bm[0] - 1 if bm[0] else np.nan
    ma, mb = metrics(a), metrics(b)
    # Two-sided user-level Welch tests for ITT order count, conversion and CM.
    def ratio_pvalue(n1, d1, n0, d0):
        # Delta-method user-level influence values for a ratio of means.
        r1, r0 = n1.sum() / d1.sum(), n0.sum() / d0.sum()
        i1 = (n1 - r1 * d1) / d1.mean()
        i0 = (n0 - r0 * d0) / d0.mean()
        se = np.sqrt(i1.var(ddof=1) / len(i1) + i0.var(ddof=1) / len(i0))
        return 2 * stats.norm.sf(abs(r1 - r0) / se) if se else np.nan

    p = [
        stats.ttest_ind(a[:, 0], b[:, 0], equal_var=False).pvalue,
        stats.ttest_ind(a[:, 0] > 0, b[:, 0] > 0, equal_var=False).pvalue,
        ratio_pvalue(a[:, 0], a[:, 0] > 0, b[:, 0], b[:, 0] > 0),
        ratio_pvalue(a[:, 1], a[:, 0], b[:, 1], b[:, 0]),
        stats.ttest_ind(a[:, 2], b[:, 2], equal_var=False).pvalue,
    ]
    # Conditional frequency and AOV are descriptive post-treatment ratios.
    result = pd.DataFrame({
        "metric": ["night_orders_per_assigned_user", "night_conversion",
                   "orders_per_night_active_user", "night_aov",
                   "night_variable_cm_per_assigned_user"],
        "free_delivery": ma, "control": mb, "difference": ma - mb,
        "ci95_low": np.nanquantile(draws, .025, axis=0),
        "ci95_high": np.nanquantile(draws, .975, axis=0), "p_value": p,
    })
    result.to_csv(out / "experiment_metrics.csv", index=False)
    pd.DataFrame([{"lift_pct": 100 * (ma[0] / mb[0] - 1),
                   "ci95_low_pct": 100 * np.nanquantile(lifts, .025),
                   "ci95_high_pct": 100 * np.nanquantile(lifts, .975)}
                 ]).to_csv(out / "experiment_lift.csv", index=False)
    sizes = users.experiment_group.value_counts()
    srm = stats.chisquare(sizes.values, np.repeat(len(users) / 2, 2))
    city = pd.crosstab(users.experiment_group, users.city)
    city_test = stats.chi2_contingency(city)
    pre = stats.ttest_ind(free.pre_orders, control.pre_orders, equal_var=False)
    pd.DataFrame([
        ["assignment_count_50_50", srm.statistic, srm.pvalue],
        ["city_balance", city_test.statistic, city_test.pvalue],
        ["prelaunch_orders_per_user", pre.statistic, pre.pvalue],
    ], columns=["check", "statistic", "p_value"]).to_csv(out / "randomisation_checks.csv", index=False)
    con.execute("""
        SELECT o.week_no, e.experiment_group, count(*) FILTER (WHERE o.is_night) night_orders,
               (SELECT count(*) FROM experiment x
                WHERE x.experiment_group = e.experiment_group) assigned_users
        FROM orders_delivered o JOIN experiment e USING (customer_id)
        WHERE o.since_launch GROUP BY 1, 2 ORDER BY 1, 2
    """).df().assign(
        night_orders_per_user=lambda x: x.night_orders / x.assigned_users
    ).to_csv(out / "experiment_weekly.csv", index=False)
    # Compare each user's linear weekly trend across arms. This retains
    # within-user dependence across weeks, including users with no orders.
    weekly = con.execute("""
        SELECT o.customer_id, o.week_no, count(*) n
        FROM orders_delivered o WHERE o.since_launch AND o.is_night
        GROUP BY 1, 2
    """).df().pivot(index="customer_id", columns="week_no", values="n")
    weekly = weekly.reindex(index=users.customer_id, columns=range(9, 17)).fillna(0)
    t = np.arange(8) - 3.5
    slopes = weekly.to_numpy() @ t / (t @ t)
    sf = slopes[users.experiment_group.to_numpy() == "free_delivery"]
    sc = slopes[users.experiment_group.to_numpy() == "control"]
    test = stats.ttest_ind(sf, sc, equal_var=False)
    diff = sf.mean() - sc.mean()
    se = np.sqrt(sf.var(ddof=1) / len(sf) + sc.var(ddof=1) / len(sc))
    pd.DataFrame([{"free_slope": sf.mean(), "control_slope": sc.mean(),
                   "difference_per_week": diff, "ci95_low": diff - 1.96 * se,
                   "ci95_high": diff + 1.96 * se, "p_value": test.pvalue}]
                 ).to_csv(out / "experiment_trend.csv", index=False)


def run(raw: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    previous = Path.cwd()
    con = duckdb.connect()
    try:
        os.chdir(raw)
        for name in ["00_cleaning.sql", "04_costs_storenights.sql"]:
            con.execute((ROOT / "sql" / name).read_text(encoding="utf-8")).fetchall()
        rows = []
        results = []
        for number, (question, name) in enumerate(zip(QUESTIONS, QUERY_NAMES), 1):
            query = (ROOT / "sql" / (name + ".sql")).read_text(encoding="utf-8")
            result = con.execute(query).df()
            results.append(result)
            rows.append({"#": number, "Question": question,
                         "Answer": format_answer(number, result),
                         "Query file": "sql/" + name + ".sql", "SQL": query})
        answers = pd.DataFrame(rows)
        answers.to_csv(out / "answer_table.csv", index=False)
        answers.to_excel(out / "zippto_answers_and_cleaning.xlsx", index=False)
        adjusted = con.execute((ROOT / "sql/refund_adjusted_economics.sql"
                                ).read_text(encoding="utf-8")).df()
        adjusted.to_csv(out / "refund_adjusted_economics.csv", index=False)
        reference_comparison.compare(results, adjusted, out)
        # Preserve the format consumed by the existing dashboard.
        for table, filename in [("orders_costed", "orders_clean_delivered.parquet"),
                                ("refunds", "refunds.csv")]:
            dest = str((out / filename).resolve()).replace("'", "''")
            fmt = "PARQUET" if filename.endswith("parquet") else "CSV, HEADER"
            con.execute(f"COPY {table} TO '{dest}' (FORMAT {fmt})").fetchall()
        for filename in ["customers.csv", "stores.csv", "experiment_assignment.csv",
                         "cost_sheet.json", "cost_rider_by_hour.csv"]:
            source, dest = raw / filename, out / filename
            if source.resolve() != dest.resolve():
                dest.write_bytes(source.read_bytes())
        checks = con.execute("""
            SELECT 'raw_rows' issue, count(*) affected FROM raw_orders
            UNION ALL SELECT 'utc_rows', count(*) FROM raw_orders WHERE ends_with(created_at, 'Z')
            UNION ALL SELECT 'duplicate_rows_removed',
                (SELECT count(*) FROM raw_orders) - (SELECT count(*) FROM orders_dedup)
            UNION ALL SELECT 'test_orders_removed', count(*) FROM orders_dedup WHERE is_test
            UNION ALL SELECT 'refund_rows', count(*) FROM refunds
            UNION ALL SELECT 'cancelled_orders', count(*) FROM orders_dedup
                WHERE status = 'CANCELLED' AND NOT is_test
            UNION ALL SELECT 'delivered_orders', count(*) FROM orders_delivered
            UNION ALL SELECT 'unmapped_city_rows', count(*) FROM stg_orders WHERE city_std IS NULL
            UNION ALL SELECT 'unlinked_refunds', count(*) FROM refunds r
                LEFT JOIN orders_delivered o ON r.orig_order_id = o.order_id
                WHERE o.order_id IS NULL
            UNION ALL SELECT 'store_nights', count(*) FROM store_night_costs
            UNION ALL SELECT 'zero_order_store_nights', count(*) FROM store_night_costs s
                LEFT JOIN night_orders_since_launch o
                ON s.store_id = o.store_id AND s.order_date = o.order_date
                WHERE o.order_id IS NULL
        """).df()
        checks.to_csv(out / "quality_checks.csv", index=False)
        counts = checks.set_index("issue").affected
        assert counts.raw_rows == (counts.duplicate_rows_removed + counts.test_orders_removed
                                   + counts.refund_rows + counts.cancelled_orders
                                   + counts.delivered_orders), "Cleaning funnel does not reconcile"
        assert counts.unmapped_city_rows == counts.unlinked_refunds == 0
        con.execute("""
            SELECT city_raw, city_std, count(*) raw_rows FROM stg_orders
            GROUP BY 1, 2 ORDER BY 2, 1
        """).df().to_csv(out / "city_mapping.csv", index=False)
        variants = con.execute("SELECT count(DISTINCT city_raw) FROM stg_orders").fetchone()[0]
        cities = con.execute("SELECT count(DISTINCT city_std) FROM stg_orders").fetchone()[0]
        changed_cities = con.execute(
            "SELECT count(*) FROM stg_orders WHERE city_raw IS DISTINCT FROM city_std"
        ).fetchone()[0]
        log = [
            ["Raw order rows", counts.raw_rows, "Input", "All rows in orders.csv"],
            ["UTC timestamps", counts.utc_rows, "Convert UTC to IST",
             "Trailing Z denotes UTC; native timestamps are treated as IST"],
            ["Duplicate rows", counts.duplicate_rows_removed, "Keep one per order_id",
             "Prefer app when an order is logged by both systems"],
            ["City spelling rows", changed_cities, "Map to canonical city",
             f"{variants} raw spellings mapped to {cities} cities; see city_mapping.csv"],
            ["Test orders", counts.test_orders_removed, "Exclude", "After deduplication"],
            ["Refund rows", counts.refund_rows, "Split and link",
             "Negative amounts attributed to original order city, date and band"],
            ["Cancelled orders", counts.cancelled_orders, "Exclude", "Delivered orders only"],
            ["Delivered orders", counts.delivered_orders, "Analysis base",
             "Raw minus duplicates, tests, refunds and cancellations"],
            ["Unmapped city rows", counts.unmapped_city_rows, "Validate", "Expected zero"],
            ["Unlinked refunds", counts.unlinked_refunds, "Validate", "Expected zero"],
            ["Store nights", counts.store_nights, "Include fixed cost",
             f"{counts.zero_order_store_nights} store-nights had no orders"],
        ]
        pd.DataFrame(log, columns=["Check / issue", "Count", "Action", "Notes"]
                     ).to_csv(out / "cleaning_log.csv", index=False)
        con.execute("""
            SELECT CASE WHEN o.is_night THEN 'Night'
                        WHEN o.order_hour < 6 OR o.order_hour >= 22 THEN 'Shoulder'
                        ELSE 'Day' END band, o.city_std city, o.order_hour,
                   count(*) orders, sum(o.gmv) gmv,
                   sum(o.net_revenue_before_costs) net_revenue,
                   sum(o.rider_cost_per_order) rider_cost,
                   sum(o.packaging_cost) packaging_cost,
                   sum(CASE WHEN o.is_night THEN coalesce(a.store_cost_per_night_order, 0)
                            ELSE 0 END) allocated_store_cost,
                   avg(o.net_revenue_before_costs - o.rider_cost_per_order
                       - o.packaging_cost - CASE WHEN o.is_night
                         THEN coalesce(a.store_cost_per_night_order, 0) ELSE 0 END) margin_per_order
            FROM orders_costed o LEFT JOIN city_night_alloc a ON a.city = o.city_std
            WHERE o.since_launch GROUP BY 1, 2, 3 ORDER BY 2, 3
        """).df().to_csv(out / "hour_city_economics.csv", index=False)
        experiment(con, out)
        experiment_detail.run(con, out)
    finally:
        con.close()
        os.chdir(previous)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True, help="Dataset ZIP or extracted directory")
    parser.add_argument("--output", type=Path, default=ROOT / "data")
    args = parser.parse_args()
    dataset, output = args.dataset.resolve(), args.output.resolve()
    if dataset.is_file():
        with tempfile.TemporaryDirectory() as tmp:
            with zipfile.ZipFile(dataset) as archive:
                # Only extract the expected flat dataset files.
                for name in ["orders.csv", "customers.csv", "stores.csv", "riders.csv",
                             "experiment_assignment.csv", "cost_sheet.json", "cost_rider_by_hour.csv"]:
                    (Path(tmp) / name).write_bytes(archive.read(name))
            run(Path(tmp), output)
    else:
        run(dataset, output)
