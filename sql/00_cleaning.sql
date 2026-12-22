-- Zippto Night Owl | DuckDB SQL (also runs on Postgres/BigQuery with minor syntax swaps)
-- Run order: 00_cleaning.sql first (builds cleaned tables from the raw CSVs), then q01..q12.
-- Tables produced by cleaning: raw_orders, stg_orders, orders_dedup, refunds, orders_valid, orders_delivered.
-- Run from the directory containing orders.csv (read_csv paths are relative).

-- CLEANING STEP 0: load raw orders (all_varchar so the two timestamp flavours survive parsing).
CREATE OR REPLACE TABLE raw_orders AS
SELECT * FROM read_csv('orders.csv', all_varchar = true);

CREATE OR REPLACE TABLE cost_config AS
SELECT * FROM read_json_auto('cost_sheet.json');

-- Dimension + experiment tables used by later queries.
CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv('stores.csv');
CREATE OR REPLACE TABLE riders AS SELECT * FROM read_csv('riders.csv');
CREATE OR REPLACE TABLE customers AS SELECT * FROM read_csv('customers.csv');
CREATE OR REPLACE TABLE experiment AS SELECT * FROM read_csv('experiment_assignment.csv');


-- CLEANING STEP 1: stage rows — parse both timestamp flavours to IST and map city spellings.
-- 'app' rows are already IST (naive). 'legacy_pos' rows are UTC (trailing Z) -> add 5h30m.
CREATE OR REPLACE TABLE stg_orders AS
SELECT
  order_id,
  customer_id,
  store_id,
  rider_id,
  city AS city_raw,
  trim(city) AS city_trim,
  created_at AS created_at_raw,
  CASE WHEN ends_with(created_at, 'Z')
       THEN strptime(replace(created_at, 'Z', ''), '%Y-%m-%dT%H:%M:%S')
            + INTERVAL 5 HOUR + INTERVAL 30 MINUTE
       ELSE strptime(created_at, '%Y-%m-%d %H:%M:%S') END AS ts_ist,
  source_system,
  status,
  CAST(gmv AS DOUBLE) AS gmv,
  CAST(discount AS DOUBLE) AS discount,
  CAST(delivery_fee AS DOUBLE) AS delivery_fee,
  promo_code,
  CAST(promised_minutes AS INTEGER) AS promised_minutes,
  CAST(delivered_minutes AS DOUBLE) AS delivered_minutes,
  CAST(is_test AS BOOLEAN) AS is_test,
  CASE lower(trim(city))
    WHEN 'bengaluru' THEN 'Bengaluru'
    WHEN 'bangalore' THEN 'Bengaluru'
    WHEN 'blr'       THEN 'Bengaluru'
    WHEN 'mumbai'    THEN 'Mumbai'
    WHEN 'bombay'    THEN 'Mumbai'
    WHEN 'gurugram'  THEN 'Gurugram'
    WHEN 'gurgaon'   THEN 'Gurugram'
    WHEN 'hyderabad' THEN 'Hyderabad'
    WHEN 'hyd'       THEN 'Hyderabad'
  END AS city_std
FROM raw_orders;


-- CLEANING STEP 2: duplicates — 3,702 order_ids appear exactly twice: (a) exact row copies,
-- (b) the same order double-logged by 'app' (IST) and 'legacy_pos' (UTC). Keep one row per
-- order_id, preferring the native-IST 'app' row. Rows removed = raw rows - unique order_ids.
CREATE OR REPLACE TABLE orders_dedup AS
SELECT * EXCLUDE (rn) FROM (
  SELECT *,
         row_number() OVER (
           PARTITION BY order_id
           ORDER BY CASE WHEN source_system = 'app' THEN 0 ELSE 1 END, created_at_raw
         ) AS rn
  FROM stg_orders
) WHERE rn = 1;


-- CLEANING STEP 3: refunds are SEPARATE negative rows (order_id = '<orig>-R', status REFUNDED).
-- Pull them into their own table, keyed on the original order_id, then drop them from orders.
CREATE OR REPLACE TABLE refunds AS
SELECT replace(order_id, '-R', '') AS orig_order_id,
       order_id AS refund_row_id,
       gmv AS refunded_gmv,
       ts_ist AS refund_ts_ist
FROM orders_dedup
WHERE status = 'REFUNDED';

-- CLEANING STEP 4: drop test orders (is_test = TRUE; a single fake QA customer, 'T'-prefixed ids).
CREATE OR REPLACE TABLE orders_valid AS
SELECT * FROM orders_dedup WHERE status <> 'REFUNDED' AND NOT is_test;

-- CLEANING STEP 5: delivered orders = the analysis base (order grain, one row per real order).
CREATE OR REPLACE TABLE orders_delivered AS
SELECT
  o.*,
  hour(o.ts_ist) AS order_hour,
  CAST(o.ts_ist AS DATE) AS order_date,
  hour(o.ts_ist) < 4 AS is_night,
  CASE WHEN hour(o.ts_ist) < 4 THEN 'Night'
       WHEN hour(o.ts_ist) < 6 OR hour(o.ts_ist) >= 22 THEN 'Shoulder'
       ELSE 'Day' END AS hour_band,
  CAST((date_diff('day', DATE '2026-08-03', CAST(o.ts_ist AS DATE)) // 7) + 1 AS INTEGER) AS week_no,
  o.ts_ist >= TIMESTAMP '2026-09-28 00:00:00' AS since_launch,
  c.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee AS net_revenue_before_costs
FROM orders_valid o CROSS JOIN cost_config c
WHERE o.status = 'DELIVERED';
