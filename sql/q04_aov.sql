-- Q4: Average order value (gross GMV) of night vs day orders since launch.
SELECT CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS band,
       count(*) AS orders, round(avg(gmv), 2) AS aov_gmv, round(sum(gmv), 2) AS total_gmv
FROM orders_delivered
WHERE since_launch
GROUP BY 1 ORDER BY 1;
