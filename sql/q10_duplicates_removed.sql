-- Q10: How many duplicate order rows were removed?
-- 3,702 order_ids carry exactly two rows (exact copies + cross-system double-logs);
-- one row per id is kept, so 3,702 rows are removed.
SELECT (SELECT count(*) FROM raw_orders) - (SELECT count(DISTINCT order_id) FROM raw_orders)
       AS duplicate_rows_removed,
       (SELECT count(*) FROM (SELECT order_id FROM raw_orders GROUP BY 1 HAVING count(*) > 1))
       AS order_ids_duplicated;
