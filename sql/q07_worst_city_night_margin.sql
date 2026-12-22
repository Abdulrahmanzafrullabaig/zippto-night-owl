-- Q7: City with the most negative contribution margin per night order (since launch).
WITH margins AS (
  SELECT o.city_std AS city, o.order_id,
         o.net_revenue_before_costs - o.rider_cost_per_order - o.packaging_cost
           - a.store_cost_per_night_order AS margin
  FROM night_orders_since_launch o
  JOIN city_night_alloc a ON a.city = o.city_std
)
SELECT city, count(*) AS night_orders,
       round(avg(margin), 2) AS contribution_margin_per_night_order
FROM margins GROUP BY 1 ORDER BY 3 ASC;
