"""Raw CSVs (in ./data) -> cleaned table, 12 answers, unit economics, dashboard data."""
import duckdb, json, sys, pathlib
ROOT = pathlib.Path(__file__).parent
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data"
(ROOT/"results").mkdir(exist_ok=True)
db = duckdb.connect()
for t, f in [("raw_orders","orders.csv"),("stores","stores.csv"),("exp","experiment_assignment.csv"),("customers","customers.csv")]:
    opts = ", types={'created_at':'VARCHAR','promo_code':'VARCHAR'}" if t == "raw_orders" else ""
    db.execute(f"CREATE TABLE {t} AS SELECT * FROM read_csv('{DATA/f}', header=true{opts})")
db.execute(f"CREATE TABLE rider_cost AS SELECT * FROM read_csv('{ROOT/'cost_rider_by_hour.csv'}')")
db.execute((ROOT/"sql/01_clean.sql").read_text())

answers = {}
for block in (ROOT/"sql/02_questions.sql").read_text().split("-- Q")[1:]:
    n, q = block.split("\n", 1)
    answers[f"Q{n}"] = db.execute(q).df().to_dict("records")
(ROOT/"results/answers.json").write_text(json.dumps(answers, indent=1))
db.execute((ROOT/"sql/03_unit_economics.sql").read_text()).df().to_csv(ROOT/"results/unit_economics.csv", index=False)

one = lambda q: db.execute(q).fetchone()[0]
audit = {
 "raw_rows": one("select count(*) from raw_orders"),
 "utc_rows_raw": one("select count(*) from raw_orders where created_at like '%Z'"),
 "nonstandard_city_rows_raw": one("select count(*) from raw_orders where city not in ('Mumbai','Bengaluru','Gurugram','Hyderabad')"),
 "unmapped_city_rows": one("select count(*) from std where city is null"),
 "duplicate_rows": one("select (select count(*) from std)-(select count(*) from dedup)"),
 "duplicate_delivered": one("select (select count(*) from std where status='DELIVERED')-(select count(*) from dedup where status='DELIVERED')"),
 "duplicate_refunded": one("select (select count(*) from std where status='REFUNDED')-(select count(*) from dedup where status='REFUNDED')"),
 "test_rows_raw": one("select count(*) from std where is_test"),
 "test_rows_after_dedup": one("select count(*) from dedup where is_test"),
 "refund_rows_clean": one("select count(*) from nontest where status='REFUNDED'"),
 "refunds_orphaned": one("select count(*) from refunds r where not exists (select 1 from orders_clean o where o.order_id=r.order_id)"),
 "refunds_band_would_flip": one("""select count(*) from nontest r join orders_clean o on r.order_id=o.order_id||'-R'
      where r.status='REFUNDED' and (hour(r.ts_ist)<4) <> o.is_night"""),
 "cancelled_rows_clean": one("select count(*) from nontest where status='CANCELLED'"),
 "delivered_clean": one("select count(*) from orders_clean"),
 "night_orders_if_utc_not_converted": one("""select count(*) from orders_clean o join (select order_id, source_system from nontest where status='DELIVERED') s using(order_id)
      where o.since_launch and hour(case when s.source_system='legacy_pos' then ts_ist - interval '330 minutes' else ts_ist end)<4"""),
 "night_orders": one("select count(*) from orders_clean where since_launch and is_night"),
 "empty_store_nights": one("select count(*) from empty_store_nights"),
}
(ROOT/"results/audit.json").write_text(json.dumps(audit, indent=1))

cols = """order_id,customer_id,city,store_id,ts_ist,dt,week,hr,is_night,since_launch,experiment_group,
 gmv,discount,delivery_fee,refund,net_revenue,rider_cost,packaging_cost,store_cost,cm,promised_minutes,delivered_minutes"""
db.execute(f"COPY (SELECT {cols} FROM orders_clean ORDER BY ts_ist) TO '{ROOT/'dashboard_data/orders_clean.parquet'}' (FORMAT parquet, COMPRESSION zstd)")
db.execute(f"COPY exp TO '{ROOT/'dashboard_data/assignment.parquet'}' (FORMAT parquet)")
db.execute(f"COPY customers TO '{ROOT/'dashboard_data/customers.parquet'}' (FORMAT parquet)")
for k,v in answers.items(): print(k, v)
print(audit)
