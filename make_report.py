import json, pandas as pd, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, pathlib
from reportlab.platypus import *
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
DASHBOARD_URL = "https://zipptonightowl-9to7aq4t2dnf4wnkt3ucrn.streamlit.app/"   # fill in after deploying, then: python make_report.py
REPO_URL = "https://github.com/yuvickasingla/Zippto_night_owl"
R = pathlib.Path("results"); A = json.load(open(R/"answers.json")); a = json.load(open(R/"audit.json"))
ss = getSampleStyleSheet(); B = ss["BodyText"]; B.fontSize = 9.2; B.leading = 12
C = ss["Code"]; C.fontSize = 6.3; C.leading = 7.6; C.leftIndent = 0
S = []
def P(t): S.append(Paragraph(t, B))
def H(t, l=2): S.append(Paragraph(t, ss[f"Heading{l}"]))
def L(items):
    for i in items: S.append(Paragraph(i, B, bulletText="•"))
def T(rows, w=None):
    t = Table([[x if not isinstance(x, str) else Paragraph(x, B) for x in r] for r in rows], colWidths=w, repeatRows=1)
    t.setStyle(TableStyle([("GRID",(0,0),(-1,-1),.4,colors.grey),("BACKGROUND",(0,0),(-1,0),colors.HexColor("#dde6f0")),("VALIGN",(0,0),(-1,-1),"TOP")]))
    S.extend([t, Spacer(1,8)])

# ---- 1. CFO memo (one page)
H("CFO memo: Night Owl (00:00-04:00)", 1)
P("Data: 28 Sep to 22 Nov 2026 (8 weeks, 4 cities). All amounts in rupees.")
H("Decision")
P("<b>Do not keep night delivery in its current form.</b> (1) End free delivery now. (2) Close night delivery in Gurugram and Hyderabad. "
  "(3) Keep Bengaluru and Mumbai for one 8-week trial, and keep them only if night margin after refunds reaches zero or better.")
H("Evidence")
L(["<b>Nights lose money.</b> Margin per order is -21.52 at night against +97.17 by day, a loss of Rs 6.3 lakh in 8 weeks (Rs 10.1 lakh after refunds). "
   "Orders cover rider and packaging but not the Rs 2,300 store-night: about Rs 70 of store cost per order.",
   "<b>The loss is concentrated.</b> Gurugram -50.65 and Hyderabad -52.14 per order, against Bengaluru -1.77 and Mumbai -9.41. At a Rs 25 fee for everyone, "
   "Bengaluru earns about +Rs 73k per 8 weeks, Mumbai -9k, Gurugram -222k, Hyderabad -209k.",
   "<b>Free delivery does not build a habit.</b> It raised night orders per user 14.9% overall, but the lift fell from +37% (week 9) to 0% (week 16). "
   "It did not significantly raise conversion (p=0.38) or day orders (p=0.28), and it cost Rs 14 of total margin per assigned user (95% CI 8 to 20)."])
H("Expected effect (8 weeks)")
T([["Night P&amp;L","Today","Proposed (Bengaluru + Mumbai, Rs 25 fee)"],["Cost-sheet basis","-Rs 6.3 lakh","+Rs 0.6 lakh"],["After refunds","-Rs 10.1 lakh","-Rs 1.8 lakh"]],[120,100,250])
H("Risks and gates")
L(["<b>Refunds decide the trial.</b> The cost sheet excludes them. After refunds Bengaluru is -Rs 58k and Mumbai -Rs 120k even with the fee. Night refund rate is 2.72% against 1.81% by day; fix that or test a higher fee.",
   "<b>Demand assumption.</b> The estimate uses control-group demand in each city. Night orders fell about 10% from week 9 to week 16; further decline makes the loss worse.",
   "<b>Short history.</b> 8 weeks, one season. Night on-time (80%) looks good only because the night promise is 15 minutes; at 10 minutes it is 28% (day 67%).",
   "<b>Exit risk.</b> Night users did not order more by day, but the data cannot show whether losing night service would make some of them leave."])
P("<b>Gate at week 8:</b> per city, night margin per order after refunds is zero or better. Otherwise close that city.")
S.append(PageBreak())

# ---- links, data quality
H("Zippto Night Owl: analysis report", 1)
P(f"Live dashboard: {DASHBOARD_URL or '[add link]'}<br/>Code and SQL: {REPO_URL or '[add link]'}")
H("M1. Data quality")
n = lambda k: f"{a[k]:,}"
T([["Issue","Rows affected","Fix"],
 ["UTC and IST mixed: legacy_pos is UTC ('...Z'), app is IST", n("utc_rows_raw"), f"Added 5:30 to UTC rows. Without this, night orders since launch would read {n('night_orders_if_utc_not_converted')} instead of {n('night_orders')}."],
 ["City spelled 13 ways, some with trailing spaces", n("nonstandard_city_rows_raw"), "Trim, lower-case, map to 4 cities; 0 unmapped."],
 ["Duplicate rows (copies differ only in city spelling or time zone)", n("duplicate_rows"), f"Keep one per order_id + status ({n('duplicate_delivered')} delivered, {n('duplicate_refunded')} refund rows, rest cancelled)."],
 ["Test orders (is_test, customer C_TEST_QA, Rs 1)", f"{n('test_rows_raw')} raw, {n('test_rows_after_dedup')} after dedup", "Removed."],
 ["Refunds are negative rows with id '&lt;order_id&gt;-R'", n("refund_rows_clean"), "Netted to the parent order; 0 orphans."],
 ["Refund rows are stamped 6 hours after the order", f"{n('refunds_band_would_flip')} would change night/day", "Refund takes the order's time, not its own."],
 ["Cancelled orders", n("cancelled_rows_clean"), "Excluded (not delivered)."]], [185,80,240])
T([["Stage","Rows"],["Raw",n("raw_rows")],["After removing duplicates",f"{a['raw_rows']-a['duplicate_rows']:,}"],["After removing test orders",f"{a['raw_rows']-a['duplicate_rows']-a['test_rows_after_dedup']:,}"],["Delivered orders (refunds netted, cancelled excluded)",n("delivered_clean")]],[330,100])

# ---- unit economics
H("M2. Unit economics")
P("Contribution margin = 22% x (GMV - discount) + delivery fee - rider cost for the hour - Rs 7 packaging - night store cost. "
  "Night store cost is Rs 2,300 x 16 night-enabled stores x 56 nights = Rs 20.6 lakh, split over each store-night's delivered orders. "
  f"All 896 store-nights had at least one order (empty store-nights: {a['empty_store_nights']}); the SQL still adds any empty ones. Refunds are shown separately because the cost sheet's revenue formula excludes them.")
u = pd.read_csv(R/"unit_economics.csv"); cols = ["hour_band","city","orders","gmv","discount","net_rev","rider","packaging","store","cm","cm_after_refunds"]
t = Table([["Band","City","Orders","GMV","Disc.","Net rev","Rider","Pack","Store","CM","CM-refunds"]]+u[cols].astype(str).values.tolist(), repeatRows=1)
t.setStyle(TableStyle([("FONTSIZE",(0,0),(-1,-1),7),("GRID",(0,0),(-1,-1),.3,colors.grey),("BACKGROUND",(0,0),(-1,0),colors.HexColor("#dde6f0"))])); S.extend([t,Spacer(1,6)])
P("<b>Night orders are not margin-positive.</b> Before store cost they earn +48.7 per order; after it, -21.5. With the fee charged to everyone and demand at control levels, "
  "break-even needs 37 orders per store-night against 30 achieved; with free delivery for everyone it needs 62 against 35.")

# ---- answers
S.append(PageBreak()); H("M3. The 12 questions")
P("Night = 00:00-04:00 IST; since launch = from 28 Sep. Queries run on orders_clean, built by sql/01_clean.sql.")
ans = ["<b>316,981</b>","Bengaluru 32,123,772; Mumbai 29,164,027; Gurugram 17,017,373; Hyderabad 16,815,853","<b>16.89%</b>","Night Rs 475.08; day Rs 575.30",
 "Night 80.31%; day 66.58%","Night Rs -21.52; day Rs 97.17","<b>Hyderabad</b> (Rs -52.14)","<b>85.72%</b> of 8,968 customers","Night 2.72%; day 1.81%","<b>3,702</b>","<b>102,224</b>",
 "Free 0.7467; control 0.6501; lift <b>+14.85%</b>"]
qs = [b.split("\n",1)[1].strip() for b in open("sql/02_questions.sql").read().split("-- Q")[1:]]
T([["#","Answer","Query"]]+[[str(i+1), ans[i], Preformatted(q, C, maxLineLength=82, newLineChars="")] for i,q in enumerate(qs)], [26,125,364])

# ---- experiment
S.append(PageBreak()); H("M4. Experiment: free delivery vs control")
P("Intention to treat over 8 weeks, all 42,000 assigned users. Per-order metrics use user-level (delta method) errors. Intervals are 95%.")
H("Randomisation check",3)
b = pd.read_csv(R/"balance.csv"); T([["Check","Free","Control","p"]]+[[r.check,f"{r.free_delivery:,.2f}",f"{r.control:,.2f}",f"{r.p_value:.3f}"] for r in b.itertuples()],[180,90,90,60])
P("Group sizes, city mix and pre-launch behaviour are balanced. Account age differs by 3 days (p=0.009). Adjusting for pre-launch orders, account age and city leaves results essentially unchanged "
  "(night orders/user +0.0968; total margin/user -14.0), so it does not drive the findings.")
H("Effects",3)
e = pd.read_csv(R/"experiment_effects.csv")
T([["Metric","Free","Control","Difference (95% CI)","p"]]+[[r.metric,f"{r.free_delivery:,.3f}",f"{r.control:,.3f}",f"{r.diff:+.3f} ({r.ci_low:+.3f} to {r.ci_high:+.3f})",("&lt;0.001" if r.p_value<.001 else f"{r.p_value:.3f}")] for r in e.itertuples()],[180,55,55,160,45])
H("Novelty effect",3)
w = pd.read_csv(R/"experiment_weekly.csv"); fig,ax = plt.subplots(figsize=(6.5,2.3))
ax.errorbar(w.week,w.lift_pct,yerr=[w.lift_pct-w.lo,w.hi-w.lift_pct],marker="o",capsize=3); ax.axhline(0,c="grey",lw=.8); ax.set_xlabel("Week"); ax.set_ylabel("Lift in night orders/user %"); plt.tight_layout(); plt.savefig(R/"novelty.png",dpi=170)
S.append(Image(str(R/"novelty.png"),width=470,height=166))
x = json.load(open(R/"extra.json"))
P(f"Strong novelty effect: lift in weeks 9-10 was {x['trend']['first2_lift']:.0f}%, in the last four weeks {x['trend']['last4_lift']:.1f}%, and zero in week 16 (trend p&lt;0.001). The 8-week average of 14.85% overstates what to expect going forward.")
H("Could the result be wrong?",3)
L(["Week 16 is one week. The decline is consistent, but whether the long-run lift is exactly zero is uncertain.",
   "Seasonality cannot bias the comparison between groups, but it can change the size of the effect.",
   "Users may share accounts or households across groups; this would blur the difference.",
   "Fully loaded margin per user depends on how fixed store cost is split between groups. The before-store-cost figure (-12.5 per user) does not.",
   "The test measures the fee waiver, not the value of night delivery itself: there is no group without night service."])

# ---- dashboard + bonus
H("M5. Dashboard")
P("Streamlit (app.py): filters for city, hour band, week and experiment group; orders, GMV, AOV, margin per order, repeat rate, on-time %; refund toggle; drill-down city to store to day to order. "
  "Repeat rate under filters = share of customers in the selection with 2 or more orders.")
H("Bonus: do night users order more by day?")
P(f"No evidence that they do. Night users' weekly day orders moved from 0.432 to 0.430 and non-night users' from 0.425 to 0.430 (difference-in-differences {x['did_day_orders_per_week']:.4f}, 95% CI {x['did_ci'][0]:.4f} to {x['did_ci'][1]:.4f}). "
  "This comparison is observational. The randomised test agrees: free delivery changed day orders by +1.0% (p=0.28). Total day orders were flat before and after launch, so night orders look mostly additional.")
H("Bonus: 4-week night demand forecast (from 23 Nov)")
f = pd.read_csv(R/"forecast_4w.csv"); T([list(f.columns)]+[[str(v) if i==0 else f"{v:,.0f}" for i,v in enumerate(r)] for r in f.values.tolist()])
P(f"Method: average by city and weekday over the last 4 weeks. Backtest on the final 2 weeks: mean absolute percentage error {x['forecast_mape']:.1f}%, bias {x['forecast_bias_pct']:.1f}%. It is a flat baseline with no trend or holiday effects, and reflects the test's mix of free and paid delivery.")

# ---- AI judgment
H("M7. AI judgment")
P("<b>Where AI helped:</b> Claude (Anthropic) explored the data, wrote the SQL pipeline, experiment analysis and dashboard, and drafted this report.")
P("<b>How it was checked:</b> row counts reconcile from raw to clean; 0 refunds are orphaned; after time-zone conversion neither source has orders between 04:00 and 06:00; "
  "duplicate twins match on time only after conversion; all 12 answers were recomputed in a separate pandas script (also AI-written) and matched the SQL; dashboard night figures match Q3-Q6 and Q8.")
P("<b>Where AI was wrong:</b> its first refund join assumed refund rows share the parent's order_id. All 10,005 refunds came back orphaned. Inspecting rows showed the '-R' suffix; after stripping it, orphans were 0. "
  "That check also exposed the 6-hour refund timestamp offset. "
  "Second error: the dashboard's hour x city heatmap rendered blank because the plotting library read labels such as 06-12 as dates. The automated test only checked for crashes; a person looking at the screen found it.")
SimpleDocTemplate("report/Zippto_Night_Owl_report.pdf",pagesize=A4,leftMargin=40,rightMargin=40,topMargin=36,bottomMargin=36).build(S)
