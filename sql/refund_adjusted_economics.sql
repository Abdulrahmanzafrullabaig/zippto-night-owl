-- Alternative interpretation in the attached answer sheet.
-- Refund amounts are negative. Apply the goods margin rate to returned GMV.
WITH ref AS (
  SELECT orig_order_id, sum(refunded_gmv) AS refund
  FROM refunds GROUP BY 1
), margins AS (
  SELECT CASE WHEN o.is_night THEN 'Night' ELSE 'Day' END AS band,
         o.city_std AS city,
         o.net_revenue_before_costs + c.gross_margin_on_goods * coalesce(r.refund, 0)
           - o.rider_cost_per_order - o.packaging_cost
           - CASE WHEN o.is_night THEN coalesce(a.store_cost_per_night_order, 0)
                  ELSE 0 END AS cm
  FROM orders_costed o
  LEFT JOIN ref r ON r.orig_order_id = o.order_id
  LEFT JOIN city_night_alloc a ON a.city = o.city_std
  CROSS JOIN cost_config c
  WHERE o.since_launch
)
SELECT band, city, count(*) AS orders, sum(cm) AS total_cm,
       avg(cm) AS cm_per_order
FROM margins GROUP BY GROUPING SETS ((band, city), (band))
ORDER BY band, city NULLS FIRST;
