-- Q2: Net GMV (GMV minus refunds) by city since launch, ranked.
-- Refunds are negative rows; each is attributed to its original order's city.
WITH gmv AS (
  SELECT city_std AS city, sum(gmv) AS gross_gmv, count(*) AS orders
  FROM orders_delivered WHERE since_launch GROUP BY 1
),
ref AS (
  SELECT o.city_std AS city, -sum(r.refunded_gmv) AS refunded_gmv  -- refund rows are negative; report the amount refunded as a positive number
  FROM refunds r JOIN orders_delivered o ON o.order_id = r.orig_order_id
  WHERE o.since_launch GROUP BY 1
)
SELECT g.city, g.orders, round(g.gross_gmv, 2) AS gross_gmv,
       round(coalesce(f.refunded_gmv, 0), 2) AS refunded_gmv,
       round(g.gross_gmv - coalesce(f.refunded_gmv, 0), 2) AS net_gmv,
       rank() OVER (ORDER BY g.gross_gmv - coalesce(f.refunded_gmv, 0) DESC) AS rank_by_net_gmv
FROM gmv g LEFT JOIN ref f USING (city)
ORDER BY net_gmv DESC;
