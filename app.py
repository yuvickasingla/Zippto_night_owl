import pandas as pd, streamlit as st, plotly.express as px, pathlib
st.set_page_config(page_title="Zippto Night Owl", layout="wide")
D = pathlib.Path(__file__).parent / "dashboard_data"
BANDS = ["00-04 night","06-12","12-17","17-22","22-24"]

@st.cache_data
def load():
    o = pd.read_parquet(D/"orders_clean.parquet")
    o["band"] = pd.cut(o.hr, [-1,3,11,16,21,23], labels=BANDS).astype(str)
    o["on_time"] = (o.delivered_minutes <= o.promised_minutes).astype(float)
    o["margin_after_refunds"] = o.cm - o.refund
    return o
o = load()
st.title("Zippto Night Owl")
st.caption("Cleaned delivered orders, IST. Night store cost is spread over each store-night's orders. Night launch = week 9 (28 Sep 2026).")

s = st.sidebar
city = s.multiselect("City", sorted(o.city.unique()), placeholder="All cities")
band = s.multiselect("Hour band", BANDS, placeholder="All hours")
w = s.slider("Week", 1, 16, (9, 16))
grp = s.multiselect("Experiment group", ["free_delivery","control"], placeholder="All customers")
refunds = s.toggle("Deduct refunds from margin", False)
m = "margin_after_refunds" if refunds else "cm"

f = o[o.week.between(*w)]
if city: f = f[f.city.isin(city)]
if band: f = f[f.band.isin(band)]
if grp: f = f[f.experiment_group.isin(grp)]
if f.empty: st.warning("No orders for these filters."); st.stop()

def kpis(g):
    per_cust = g.groupby("customer_id").size()
    return {"Orders": len(g), "GMV (Rs)": g.gmv.sum(), "AOV (Rs)": g.gmv.mean(), "Margin/order (Rs)": g[m].mean(),
            "Repeat rate %": 100*(per_cust >= 2).mean(), "On-time %": 100*g.on_time.mean()}
k = kpis(f)
for col, (name, v) in zip(st.columns(6), k.items()):
    col.metric(name, f"{v/1e6:.2f} M" if name.startswith("GMV") else f"{v:,.0f}" if name=="Orders" else f"{v:,.2f}")

tabs = st.tabs(["Trend","Drill-down","Hour x city","Experiment"])
with tabs[0]:
    t = pd.DataFrame([{"week": wk, "band": "night" if n else "day", **kpis(g)} for (wk,n), g in f.groupby(["week","is_night"])])
    pick = st.selectbox("Metric", list(k))
    st.plotly_chart(px.line(t, x="week", y=pick, color="band", markers=True), width="stretch")
with tabs[1]:
    def table(col, frame): return pd.DataFrame([{col: key, **kpis(g)} for key, g in frame.groupby(col)]).round(2)
    st.subheader("City"); st.dataframe(table("city", f), hide_index=True, width="stretch")
    c = st.selectbox("Open a city", sorted(f.city.unique())); fc = f[f.city==c]
    st.subheader("Stores"); st.dataframe(table("store_id", fc), hide_index=True, width="stretch")
    sid = st.selectbox("Open a store", sorted(fc.store_id.unique())); fs = fc[fc.store_id==sid]
    st.subheader("Days"); st.dataframe(table("dt", fs), hide_index=True, width="stretch")
    day = st.selectbox("Open a day", sorted(fs.dt.unique()), format_func=lambda d: str(d)[:10])
    cols = ["order_id","ts_ist","customer_id","experiment_group","gmv","discount","delivery_fee","rider_cost","store_cost","refund",m,"delivered_minutes","promised_minutes"]
    st.subheader("Orders"); st.dataframe(fs[fs.dt==day][cols].round(2), hide_index=True, width="stretch")
with tabs[2]:
    p = f.pivot_table(index="band", columns="city", values=m, aggfunc="mean").round(1)
    p = p.reindex([b for b in BANDS if b in p.index])
    fig = px.imshow(p, text_auto=True, aspect="auto", color_continuous_scale="RdBu", color_continuous_midpoint=0, labels={"color":"Rs/order"})
    fig.update_xaxes(type="category"); fig.update_yaxes(type="category")  # or "06-12" is read as June 2000
    st.plotly_chart(fig, width="stretch")
with tabs[3]:
    st.caption("Night orders per ASSIGNED user by week. Respects the week filter only, so the comparison stays unbiased.")
    users = pd.read_parquet(D/"assignment.parquet").experiment_group.value_counts()
    e = o[o.is_night & o.since_launch & o.week.between(*w)].groupby(["week","experiment_group"]).size().rename("orders").reset_index()
    e = e[e.experiment_group.isin(users.index)]
    if e.empty: st.info("The experiment started in week 9.")
    else:
        e["per_user"] = e.orders / e.experiment_group.map(users)
        st.plotly_chart(px.line(e, x="week", y="per_user", color="experiment_group", markers=True), width="stretch")
