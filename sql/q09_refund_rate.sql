-- Q9: Refund rate (refunded GMV as % of GMV) for night and day since launch.
-- Refund amounts are attributed to the band of the original delivered order.
WITH base AS (
  SELECT CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS band, sum(gmv) AS gmv
  FROM orders_delivered WHERE since_launch GROUP BY 1
),
ref AS (
  SELECT CASE WHEN o.is_night THEN 'Night' ELSE 'Day' END AS band,
         -sum(r.refunded_gmv) AS refunded_gmv  -- refund rows are negative; amount refunded as positive
  FROM refunds r JOIN orders_delivered o ON o.order_id = r.orig_order_id
  WHERE o.since_launch GROUP BY 1
)
SELECT b.band, round(b.gmv, 0) AS gmv, round(coalesce(r.refunded_gmv, 0), 0) AS refunded_gmv,
       round(100.0 * coalesce(r.refunded_gmv, 0) / b.gmv, 2) AS refund_rate_pct
FROM base b LEFT JOIN ref r USING (band) ORDER BY 1;
