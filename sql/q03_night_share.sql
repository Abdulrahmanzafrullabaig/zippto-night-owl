-- Q3: Share of orders since launch that are night orders (%).
SELECT round(100.0 * sum(CASE WHEN is_night THEN 1 ELSE 0 END) / count(*), 2) AS night_share_pct,
       sum(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
       count(*) AS total_orders_since_launch
FROM orders_delivered
WHERE since_launch;
