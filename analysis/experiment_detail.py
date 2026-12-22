"""Additional experiment outcomes, with refund-adjusted contribution."""
import numpy as np
import pandas as pd
from scipy import stats


def run(con, out):
    users = con.execute("""
        WITH ref AS (
          SELECT orig_order_id, sum(refunded_gmv) refund
          FROM refunds GROUP BY 1
        ), economics AS (
          SELECT o.customer_id, o.since_launch, o.is_night, o.gmv,
                 o.net_revenue_before_costs
                   + c.gross_margin_on_goods * coalesce(r.refund, 0)
                   - o.rider_cost_per_order - o.packaging_cost
                   - CASE WHEN o.since_launch AND o.is_night
                          THEN coalesce(a.store_cost_per_night_order, 0)
                          ELSE 0 END AS cm
          FROM orders_costed o LEFT JOIN ref r ON r.orig_order_id = o.order_id
          LEFT JOIN city_night_alloc a ON a.city = o.city_std
          CROSS JOIN cost_config c
        )
        SELECT e.customer_id, e.experiment_group,
               count(o.customer_id) FILTER (WHERE o.since_launch) AS n_all,
               count(o.customer_id) FILTER (WHERE o.since_launch AND o.is_night) AS n_night,
               coalesce(sum(o.gmv) FILTER (WHERE o.since_launch), 0) AS g_all,
               coalesce(sum(o.gmv) FILTER (WHERE o.since_launch AND o.is_night), 0) AS g_night,
               coalesce(sum(o.cm) FILTER (WHERE o.since_launch), 0) AS cm_all,
               coalesce(sum(o.cm) FILTER (WHERE o.since_launch AND o.is_night), 0) AS cm_night,
               count(o.customer_id) FILTER (WHERE NOT o.since_launch) AS pre_n,
               coalesce(sum(o.gmv) FILTER (WHERE NOT o.since_launch), 0) AS pre_g
        FROM experiment e LEFT JOIN economics o USING (customer_id)
        GROUP BY 1, 2 ORDER BY 1
    """).df()
    if users.customer_id.duplicated().any():
        raise ValueError("Duplicate assigned users")
    cols = ["n_all", "n_night", "g_all", "g_night", "cm_all", "cm_night", "pre_n", "pre_g"]
    a = users.loc[users.experiment_group == "free_delivery", cols].to_numpy(dtype=float)
    b = users.loc[users.experiment_group == "control", cols].to_numpy(dtype=float)

    def outcomes(x):
        n, night, g, gn, cm, cmn, pn, pg = x.T
        return np.array([
            n.mean(), (n > 0).mean(), g.sum() / n.sum(), cm.sum() / n.sum(),
            cm.mean(), cmn.sum() / night.sum(), cmn.mean(),
            pn.mean(), pg.mean(),
        ])

    rng = np.random.default_rng(42)
    draws = np.empty((2500, 9))
    for i in range(len(draws)):
        draws[i] = outcomes(a[rng.integers(len(a), size=len(a))]) - outcomes(
            b[rng.integers(len(b), size=len(b))])
    ma, mb = outcomes(a), outcomes(b)
    def influence(x):
        n, night, g, gn, cm, cmn, pn, pg = x.T
        one = np.ones(len(x))
        numerator = np.column_stack([n, n > 0, g, cm, cm, cmn, cmn, pn, pg])
        denominator = np.column_stack([one, one, n, n, one, night, one, one, one])
        ratios = numerator.sum(axis=0) / denominator.sum(axis=0)
        return (numerator - denominator * ratios) / denominator.mean(axis=0)

    ia, ib = influence(a), influence(b)
    va, vb = ia.var(axis=0, ddof=1) / len(a), ib.var(axis=0, ddof=1) / len(b)
    se = np.sqrt(va + vb)
    df = (va + vb) ** 2 / (va ** 2 / (len(a) - 1) + vb ** 2 / (len(b) - 1))
    p = 2 * stats.t.sf(np.abs(ma - mb) / se, df)
    names = ["all_orders_per_user", "all_order_conversion", "all_order_aov",
             "all_cm_per_order", "all_cm_per_user", "night_cm_per_order",
             "night_cm_per_user", "prelaunch_orders_per_user", "prelaunch_gmv_per_user"]
    pd.DataFrame({"metric": names, "free_delivery": ma, "control": mb,
                  "difference": ma - mb, "ci95_low": np.quantile(draws, .025, axis=0),
                  "ci95_high": np.quantile(draws, .975, axis=0), "p_value": p}
                 ).to_csv(out / "experiment_refund_adjusted.csv", index=False)
