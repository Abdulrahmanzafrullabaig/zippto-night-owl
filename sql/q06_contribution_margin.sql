-- Q6: Contribution margin per order for night and day orders since launch.
-- Margin build-up (cost_sheet.json):
--   net revenue = 22% of (GMV - discount) + delivery fee
--   minus rider cost (cost_rider_by_hour.csv, by order hour IST)
--   minus packaging Rs 7/order
--   night orders additionally bear the night store cost:
--     Rs 2,300 x 16 night-enabled stores x 56 nights since launch
--     = Rs 2,060,800, spread over the night orders of each city
--     (store-nights with zero orders still accrue cost, by design).
CREATE OR REPLACE TABLE night_orders_since_launch AS
SELECT * FROM orders_costed WHERE is_night AND since_launch;

CREATE OR REPLACE TABLE city_night_alloc AS
SELECT c.city,
       s.total_night_store_cost / no.night_orders AS store_cost_per_night_order
FROM (SELECT DISTINCT city FROM store_night_costs) c
JOIN store_cost_by_city s USING (city)
JOIN (SELECT city_std AS city, count(*) AS night_orders
      FROM night_orders_since_launch GROUP BY 1) no USING (city);

WITH margins AS (
  SELECT CASE WHEN o.is_night THEN 'Night' ELSE 'Day' END AS band,
         o.order_id, o.city_std AS city, o.gmv, o.discount, o.delivery_fee,
         o.net_revenue_before_costs, o.rider_cost_per_order, o.packaging_cost,
         CASE WHEN o.is_night THEN COALESCE(a.store_cost_per_night_order, 0) ELSE 0 END AS store_cost_alloc
  FROM orders_costed o
  LEFT JOIN city_night_alloc a ON a.city = o.city_std
  WHERE o.since_launch
)
SELECT band,
       count(*) AS orders,
       round(sum(net_revenue_before_costs), 0) AS total_net_revenue,
       round(sum(rider_cost_per_order), 0) AS total_rider_cost,
       round(sum(packaging_cost), 0) AS total_packaging_cost,
       round(sum(store_cost_alloc), 0) AS total_night_store_cost,
       round(sum(net_revenue_before_costs - rider_cost_per_order - packaging_cost - store_cost_alloc), 0) AS total_contribution_margin,
       round(avg(net_revenue_before_costs - rider_cost_per_order - packaging_cost - store_cost_alloc), 2) AS contribution_margin_per_order
FROM margins
GROUP BY 1 ORDER BY 1;
