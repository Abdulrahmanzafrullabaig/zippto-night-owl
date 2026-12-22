-- Q5: On-time % (delivered_minutes <= promised_minutes) for night and day since launch.
SELECT CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS band,
       count(*) AS orders,
       round(100.0 * sum(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) / count(*), 2) AS on_time_pct,
       round(avg(delivered_minutes), 2) AS avg_delivery_minutes
FROM orders_delivered
WHERE since_launch
GROUP BY 1 ORDER BY 1;
