-- Service runs for the eight post-launch weeks of the 16-week brief.
-- Generate every enabled store × service date, including zero-order nights.
CREATE OR REPLACE TABLE orders_costed AS
SELECT o.*, r.rider_cost_per_order,
       c.packaging_cost_per_order AS packaging_cost
FROM orders_delivered o
JOIN read_csv('cost_rider_by_hour.csv') r ON r.hour = o.order_hour
CROSS JOIN cost_config c;

CREATE OR REPLACE TABLE store_night_costs AS
SELECT s.city, s.store_id, CAST(d.service_date AS DATE) AS order_date,
       c.night_store_cost_per_store_per_night_inr AS store_night_cost
FROM stores s
CROSS JOIN generate_series(DATE '2026-09-28', DATE '2026-11-22',
                           INTERVAL 1 DAY) d(service_date)
CROSS JOIN cost_config c
WHERE s.night_enabled;

CREATE OR REPLACE TABLE store_cost_by_city AS
SELECT city, count(*) AS store_nights, sum(store_night_cost) AS total_night_store_cost
FROM store_night_costs GROUP BY city;

CREATE OR REPLACE TABLE night_orders_since_launch AS
SELECT * FROM orders_costed WHERE is_night AND since_launch;

-- City-level allocation retains the cost of empty store-nights.
-- At this grain, the entire city's fixed cost is assigned to its night orders.
CREATE OR REPLACE TABLE city_night_alloc AS
SELECT c.city, c.total_night_store_cost / nullif(n.night_orders, 0)
       AS store_cost_per_night_order
FROM store_cost_by_city c
LEFT JOIN (SELECT city_std AS city, count(*) AS night_orders
           FROM night_orders_since_launch GROUP BY 1) n USING (city);
