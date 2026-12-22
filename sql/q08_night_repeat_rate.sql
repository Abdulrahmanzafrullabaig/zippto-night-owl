-- Q8: Night repeat rate — of customers with >=1 night order since launch, % placed >=2.
WITH per_cust AS (
  SELECT customer_id, count(*) AS night_orders
  FROM orders_delivered
  WHERE since_launch AND is_night
  GROUP BY 1
)
SELECT count(*) AS customers_with_night_order,
       round(100.0 * sum(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / count(*), 2) AS night_repeat_rate_pct,
       round(avg(night_orders), 2) AS avg_night_orders_per_night_customer
FROM per_cust;
