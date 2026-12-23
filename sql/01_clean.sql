-- DuckDB. Run through run_pipeline.py, which loads the raw CSVs from data/.
-- Step 1: standardise timestamps (legacy_pos 'Z' = UTC, app = IST) and city spellings.
CREATE OR REPLACE TABLE std AS
SELECT order_id, customer_id, store_id, rider_id,
  CASE lower(trim(city))
    WHEN 'bombay' THEN 'Mumbai' WHEN 'mumbai' THEN 'Mumbai'
    WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru' WHEN 'bengaluru' THEN 'Bengaluru'
    WHEN 'gurgaon' THEN 'Gurugram' WHEN 'gurugram' THEN 'Gurugram'
    WHEN 'hyd' THEN 'Hyderabad' WHEN 'hyderabad' THEN 'Hyderabad' END AS city,
  CASE WHEN created_at LIKE '%Z'
       THEN CAST(replace(replace(created_at,'T',' '),'Z','') AS TIMESTAMP) + INTERVAL '330 minutes'
       ELSE CAST(created_at AS TIMESTAMP) END AS ts_ist,
  source_system, status, gmv, discount, delivery_fee, promo_code,
  promised_minutes, delivered_minutes, is_test
FROM raw_orders;

-- Step 2: duplicates = same order_id AND status (copies can differ in city spelling / time zone only).
CREATE OR REPLACE TABLE dedup AS
SELECT * FROM std
QUALIFY row_number() OVER (PARTITION BY order_id, status ORDER BY source_system, city) = 1;

-- Step 3: drop test orders.
CREATE OR REPLACE TABLE nontest AS SELECT * FROM dedup WHERE NOT is_test;

-- Step 4: refunds are '<order_id>-R' rows with negative GMV, stamped 6 h after the order.
CREATE OR REPLACE TABLE refunds AS
SELECT regexp_replace(order_id,'-R$','') AS order_id, -sum(gmv) AS refund, count(*) AS n
FROM nontest WHERE status='REFUNDED' GROUP BY 1;

-- Final fact table: one row per delivered order; the refund inherits the ORDER's time.
CREATE OR REPLACE TABLE orders_clean AS
WITH d AS (
  SELECT o.*, coalesce(r.refund,0) AS refund, hour(o.ts_ist) AS hr,
         CAST(o.ts_ist AS DATE) AS dt,
         hour(o.ts_ist) < 4 AS is_night,
         o.ts_ist >= TIMESTAMP '2026-09-28 00:00:00' AS since_launch,
         1 + date_diff('day', DATE '2026-08-03', CAST(o.ts_ist AS DATE)) // 7 AS week
  FROM nontest o LEFT JOIN refunds r USING (order_id)
  WHERE o.status='DELIVERED'),
store_nights AS (   -- every night-enabled store x every night, even with zero orders
  SELECT s.store_id, CAST(g.d AS DATE) AS dt
  FROM stores s, generate_series(TIMESTAMP '2026-09-28', TIMESTAMP '2026-11-22', INTERVAL 1 DAY) g(d)
  WHERE s.night_enabled),
night_n AS (SELECT store_id, dt, count(*) AS n FROM d WHERE is_night AND since_launch GROUP BY 1,2)
SELECT d.*, coalesce(e.experiment_group,'unassigned') AS experiment_group,
  0.22*(d.gmv-d.discount) + d.delivery_fee AS net_revenue,
  c.rider_cost_per_order AS rider_cost, 7.0 AS packaging_cost,
  CASE WHEN d.is_night AND d.since_launch THEN 2300.0/n.n ELSE 0 END AS store_cost,
  0.22*(d.gmv-d.discount) + d.delivery_fee - c.rider_cost_per_order - 7.0
    - CASE WHEN d.is_night AND d.since_launch THEN 2300.0/n.n ELSE 0 END AS cm
FROM d
JOIN rider_cost c ON c.hour = d.hr
LEFT JOIN night_n n ON n.store_id=d.store_id AND n.dt=d.dt
LEFT JOIN exp e ON e.customer_id=d.customer_id;

-- Store cost that no order can absorb (store-nights with zero delivered orders).
CREATE OR REPLACE TABLE empty_store_nights AS
SELECT s.store_id, CAST(g.d AS DATE) AS dt, 2300.0 AS cost
FROM stores s, generate_series(TIMESTAMP '2026-09-28', TIMESTAMP '2026-11-22', INTERVAL 1 DAY) g(d)
WHERE s.night_enabled AND NOT EXISTS (
  SELECT 1 FROM orders_clean o WHERE o.store_id=s.store_id AND o.dt=CAST(g.d AS DATE) AND o.is_night);
