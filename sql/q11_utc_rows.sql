-- Q11: How many RAW rows have timestamps stamped in UTC?
-- UTC rows come from source_system='legacy_pos' and carry a trailing 'Z' in created_at.
SELECT count(*) AS utc_rows
FROM raw_orders
WHERE ends_with(created_at, 'Z');
