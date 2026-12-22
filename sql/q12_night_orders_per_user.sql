-- Q12: Intention-to-treat night orders per assigned user and relative lift.
-- Include assigned users with zero orders.
WITH per_user AS (
  SELECT e.customer_id, e.experiment_group,
         count(o.order_id) FILTER (WHERE o.is_night) AS night_orders
  FROM experiment e
  LEFT JOIN orders_delivered o
    ON o.customer_id = e.customer_id AND o.since_launch
  GROUP BY 1, 2
), rates AS (
  SELECT experiment_group, count(*) AS assigned_users,
         sum(night_orders) AS night_orders,
         avg(night_orders) AS orders_per_user
  FROM per_user GROUP BY 1
)
SELECT experiment_group, assigned_users, night_orders,
       round(orders_per_user, 4) AS night_orders_per_user,
       round(100 * (max(orders_per_user) FILTER (WHERE experiment_group = 'free_delivery')
                    OVER () /
                    nullif(max(orders_per_user) FILTER (WHERE experiment_group = 'control')
                    OVER (), 0) - 1), 2) AS lift_pct
FROM rates ORDER BY experiment_group;
