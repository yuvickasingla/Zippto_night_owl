-- Q1
SELECT count(*) AS delivered_orders FROM orders_clean;
-- Q2
SELECT city, round(sum(gmv-refund),2) AS net_gmv FROM orders_clean WHERE since_launch GROUP BY city ORDER BY net_gmv DESC;
-- Q3
SELECT round(100.0*avg(is_night::INT),2) AS night_share_pct FROM orders_clean WHERE since_launch;
-- Q4
SELECT is_night, round(avg(gmv),2) AS aov FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q5
SELECT is_night, round(100.0*avg((delivered_minutes<=promised_minutes)::INT),2) AS on_time_pct FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q6
WITH t AS (SELECT is_night, sum(cm) AS cm, count(*) AS n FROM orders_clean WHERE since_launch GROUP BY 1)
SELECT is_night, round((cm - CASE WHEN is_night THEN (SELECT coalesce(sum(cost),0) FROM empty_store_nights) ELSE 0 END)/n,2) AS cm_per_order FROM t ORDER BY 1 DESC;
-- Q7
SELECT city, round((sum(cm) - coalesce((SELECT sum(e.cost) FROM empty_store_nights e JOIN stores s USING(store_id) WHERE s.city=o.city),0))/count(*),2) AS night_cm_per_order
FROM orders_clean o WHERE since_launch AND is_night GROUP BY city ORDER BY 2;
-- Q8
WITH c AS (SELECT customer_id, count(*) AS n FROM orders_clean WHERE since_launch AND is_night GROUP BY 1)
SELECT round(100.0*avg((n>=2)::INT),2) AS night_repeat_pct, count(*) AS night_customers FROM c;
-- Q9
SELECT is_night, round(100.0*sum(refund)/sum(gmv),3) AS refund_rate_pct FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q10
SELECT (SELECT count(*) FROM std) - (SELECT count(*) FROM dedup) AS duplicate_rows_removed;
-- Q11
SELECT count(*) AS raw_utc_rows FROM raw_orders WHERE created_at LIKE '%Z';
-- Q12
WITH a AS (SELECT experiment_group AS g, count(*) AS users FROM exp GROUP BY 1),
n AS (SELECT experiment_group AS g, count(*) AS orders FROM orders_clean WHERE since_launch AND is_night GROUP BY 1),
r AS (SELECT g, users, orders, orders*1.0/users AS per_user FROM a JOIN n USING (g))
SELECT g, users, orders, round(per_user,4) AS night_orders_per_user,
  round(100*(per_user/max(per_user) FILTER (WHERE g='control') OVER () - 1),2) AS lift_vs_control_pct
FROM r ORDER BY g;
