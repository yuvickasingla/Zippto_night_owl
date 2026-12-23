-- hour band x city, since launch
SELECT CASE WHEN hr<4 THEN '00-04 night' WHEN hr<12 THEN '06-12' WHEN hr<17 THEN '12-17' WHEN hr<22 THEN '17-22' ELSE '22-24' END AS hour_band,
  coalesce(city,'All') AS city, count(*) AS orders, round(avg(gmv),2) AS gmv, round(avg(discount),2) AS discount,
  round(avg(net_revenue),2) AS net_rev, round(avg(rider_cost),2) AS rider, 7.0 AS packaging,
  round(avg(store_cost),2) AS store, round(avg(cm),2) AS cm, round(avg(cm - refund),2) AS cm_after_refunds,
  round(sum(cm)) AS total_cm
FROM orders_clean WHERE since_launch
GROUP BY GROUPING SETS ((1,city),(1)) ORDER BY 1,2;
