-- Q1: How many delivered orders are there after cleaning (all 16 weeks)?
-- Base: orders_delivered = raw -> tz fixed -> deduped on order_id -> test orders removed
--       -> refunds split out -> status = 'DELIVERED'.
SELECT count(*) AS delivered_orders_after_cleaning
FROM orders_delivered;
