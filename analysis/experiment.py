"""Experiment readout, habit test, break-even scenarios and demand forecast. Run after run_pipeline.py."""
import pandas as pd, numpy as np, json, pathlib
from scipy import stats
ROOT=pathlib.Path(__file__).resolve().parents[1]; R=ROOT/"results"
o=pd.read_parquet(ROOT/"dashboard_data/orders_clean.parquet")
e=pd.read_parquet(ROOT/"dashboard_data/assignment.parquet"); c=pd.read_parquet(ROOT/"dashboard_data/customers.parquet")
u=e[["customer_id","experiment_group"]].merge(c,on="customer_id",how="left").set_index("customer_id")
pre=o[~o.since_launch]; post=o[o.since_launch]; night=post[post.is_night]; day=post[~post.is_night]
def add(name,s): u[name]=s; u[name]=u[name].fillna(0)
add("pre_orders",pre.groupby("customer_id").size()); add("pre_gmv",pre.groupby("customer_id").gmv.sum())
add("n_orders",night.groupby("customer_id").size()); add("n_gmv",night.groupby("customer_id").gmv.sum())
night=night.assign(var_cm=night.cm+night.store_cost)
add("n_var",night.groupby("customer_id").var_cm.sum()); add("n_cm",night.groupby("customer_id").cm.sum())
add("d_orders",day.groupby("customer_id").size()); add("all_orders",post.groupby("customer_id").size())
day=day.assign(var_cm=day.cm); add("d_cm",day.groupby("customer_id").var_cm.sum())
u["conv"]=(u.n_orders>0).astype(float); u["all_cm"]=u.n_cm+u.d_cm
t=u[u.experiment_group=="free_delivery"]; k=u[u.experiment_group=="control"]

# 1. randomisation
bal=[("Users (SRM vs 50/50)",len(t),len(k),stats.binomtest(len(t),len(u),.5).pvalue)]
for col,lab in [("pre_orders","Pre-launch orders/user"),("pre_gmv","Pre-launch GMV/user")]:
    bal.append((lab,t[col].mean(),k[col].mean(),stats.ttest_ind(t[col],k[col],equal_var=False).pvalue))
sd=lambda g: (pd.Timestamp("2026-09-28")-pd.to_datetime(g.signup_date)).dt.days
bal.append(("Account age (days)",sd(t).mean(),sd(k).mean(),stats.ttest_ind(sd(t),sd(k)).pvalue))
ct=pd.crosstab(u.city,u.experiment_group)
for city in ct.index: bal.append((f"Share in {city} %",100*(t.city==city).mean(),100*(k.city==city).mean(),stats.chi2_contingency(ct)[1]))
pd.DataFrame(bal,columns=["check","free_delivery","control","p_value"]).to_csv(R/"balance.csv",index=False)

# 2. effects (intention to treat: every assigned user counts)
rows=[]
def row(name,a,b,se): 
    d=a-b; rows.append((name,a,b,d,d-1.96*se,d+1.96*se,100*d/b,2*stats.norm.sf(abs(d/se))))
def mean(name,col,scale=1):
    a,b=t[col]*scale,k[col]*scale; row(name,a.mean(),b.mean(),np.sqrt(a.var()/len(a)+b.var()/len(b)))
def ratio(name,num,den):   # per-order metric, user-clustered delta method
    v=[]
    for g in (t,k):
        g=g[g[den]>0]; x,y=g[num],g[den]; r=x.sum()/y.sum(); v.append((r,(x-r*y).var()/len(g)/y.mean()**2))
    row(name,v[0][0],v[1][0],np.sqrt(v[0][1]+v[1][1]))
mean("Night conversion (% of users)","conv",100)
mean("Night orders per assigned user","n_orders")
ratio("Night orders per night user","n_orders","conv")
ratio("Night AOV (Rs)","n_gmv","n_orders")
ratio("Night margin per night order, before store cost (Rs)","n_var","n_orders")
ratio("Night margin per night order, fully loaded (Rs)","n_cm","n_orders")
mean("Night margin per assigned user, before store cost (Rs)","n_var")
mean("Night margin per assigned user, fully loaded (Rs)","n_cm")
mean("Day orders per assigned user","d_orders")
mean("All orders per assigned user","all_orders")
mean("Total margin per assigned user (Rs)","all_cm")
eff=pd.DataFrame(rows,columns=["metric","free_delivery","control","diff","ci_low","ci_high","lift_pct","p_value"])
eff.to_csv(R/"experiment_effects.csv",index=False)

# 3. novelty: weekly lift and its trend
wk=[]
for w,g in night.groupby("week"):
    n=g.groupby("customer_id").size(); a=n.reindex(t.index,fill_value=0); b=n.reindex(k.index,fill_value=0)
    d=a.mean()-b.mean(); se=np.sqrt(a.var()/len(a)+b.var()/len(b))
    wk.append((w,a.mean(),b.mean(),100*d/b.mean(),100*(d-1.96*se)/b.mean(),100*(d+1.96*se)/b.mean(),d,se))
wk=pd.DataFrame(wk,columns=["week","free","control","lift_pct","lo","hi","diff","se"])
X=np.c_[np.ones(len(wk)),wk.week-wk.week.mean()]; W=np.diag(1/wk.se**2)
cov=np.linalg.inv(X.T@W@X); beta=cov@X.T@W@wk["diff"]
wk.to_csv(R/"experiment_weekly.csv",index=False)
trend=dict(slope_orders_per_user_per_week=beta[1],se=np.sqrt(cov[1,1]),p=2*stats.norm.sf(abs(beta[1]/np.sqrt(cov[1,1]))),
  first2_lift=100*(wk.free[:2].sum()/wk.control[:2].sum()-1), last4_lift=100*(wk.free[-4:].sum()/wk.control[-4:].sum()-1))

# 4. habit: do night adopters order more in the day? (observational, difference-in-differences)
u["adopter"]=u.n_orders>0
h=u.assign(pre_w=u.pre_orders/8, post_w=u.d_orders/8).groupby("adopter")[["pre_w","post_w"]].mean()
h.to_csv(R/"habit.csv")
ch=(u.d_orders-u.pre_orders)/8
a,b=ch[u.adopter],ch[~u.adopter]; did=a.mean()-b.mean(); se=np.sqrt(a.var()/len(a)+b.var()/len(b))
weekly_day=o[~o.is_night].groupby("since_launch").size()/8

# 5. break-even: what if everyone paid / nobody paid, store cost fixed
N=len(u); store_total=night.store_cost.sum(); sc=[]
for lab,g in [("Everyone pays Rs25",k),("Everyone gets free delivery",t)]:
    orders=g.n_orders.mean()*N; var=g.n_var.mean()*N
    sc.append(dict(scenario=lab,night_orders=orders,variable_cm=var,store_cost=store_total,net=var-store_total,
      per_order=(var-store_total)/orders,breakeven_orders_per_store_night=2300/(var/orders),actual_orders_per_store_night=orders/896))
pd.DataFrame(sc).to_csv(R/"scenarios.csv",index=False)
# by store at the Rs25 price: control users' orders scaled to the whole base
st=night[night.experiment_group=="control"].groupby(["city","store_id"]).var_cm.sum()*(N/len(k))-56*2300
st.rename("net_at_rs25").reset_index().to_csv(R/"store_breakeven.csv",index=False)

# 6. forecast: city x weekday mean of last 4 weeks; backtest on the final 2 weeks
all_n=o[o.is_night&o.since_launch]
dd=all_n.groupby(["city","dt"]).size().rename("y").reset_index(); dd["dt"]=pd.to_datetime(dd.dt); dd["dow"]=dd.dt.dt.dayofweek
def fc(train,dates):
    m=train[train.dt>train.dt.max()-pd.Timedelta(days=28)].groupby(["city","dow"]).y.mean().rename("f").reset_index()
    f=pd.DataFrame({"dt":dates}); f["dow"]=f.dt.dt.dayofweek; return f.merge(m,on="dow")
end=dd.dt.max(); test=dd[dd.dt>end-pd.Timedelta(days=14)]
bt=fc(dd[dd.dt<=end-pd.Timedelta(days=14)],test.dt.unique()).merge(test,on=["city","dt"])
mape=100*(abs(bt.f-bt.y)/bt.y).mean(); err=(bt.y/bt.f-1)
f=fc(dd,pd.date_range(end+pd.Timedelta(days=1),periods=28)); f["week_start"]=f.dt-pd.to_timedelta((f.dt-f.dt.min()).dt.days%7,unit="D")
fw=f.groupby(["week_start","city"]).f.sum().unstack(); fw.round(0).to_csv(R/"forecast_4w.csv")

extra=dict(trend=trend,did_day_orders_per_week=did,did_ci=[did-1.96*se,did+1.96*se],
  day_orders_per_week_pre=weekly_day.get(False),day_orders_per_week_post=weekly_day.get(True),
  forecast_mape=mape,forecast_bias_pct=100*err.mean(),
  night_minutes=float(post[post.is_night].delivered_minutes.mean()),day_minutes=float(post[~post.is_night].delivered_minutes.mean()),
  ontime_at_10={str(n):100*float((g.delivered_minutes<=10).mean()) for n,g in post.groupby("is_night")},
  night_cm_after_refunds=float((post[post.is_night].cm-post[post.is_night].refund).mean()),
  day_cm_after_refunds=float((post[~post.is_night].cm-post[~post.is_night].refund).mean()))
(R/"extra.json").write_text(json.dumps(extra,indent=1,default=float))
for d in [pd.DataFrame(bal),eff,wk,h,pd.DataFrame(sc),st,fw]: print(d.round(4).to_string())
print(json.dumps(extra,indent=1,default=float))

# 7. robustness: covariate adjustment (pre-launch orders, account age, city), and refunds
u["age"]=sd(u)
Z=pd.get_dummies(u.city,drop_first=True,dtype=float); Z["pre"]=u.pre_orders; Z["age"]=u.age
Z=(Z-Z.mean()).values; rob=[]
for col in ["n_orders","d_orders","n_cm","all_cm"]:
    y=u[col].values; th=np.linalg.lstsq(Z,y-y.mean(),rcond=None)[0]; adj=y-Z@th
    a=adj[u.experiment_group=="free_delivery"]; b=adj[u.experiment_group=="control"]
    se=np.sqrt(a.var(ddof=1)/len(a)+b.var(ddof=1)/len(b)); d=a.mean()-b.mean()
    rob.append(dict(metric=col,adjusted_diff=d,ci_low=d-1.96*se,ci_high=d+1.96*se))
pd.DataFrame(rob).to_csv(R/"experiment_adjusted.csv",index=False)
cn=night[night.experiment_group=="control"].groupby("city")[["var_cm","refund"]].sum()*(N/len(k))
nstores=night.groupby("city").store_id.nunique()
cn["net_at_rs25"]=cn.var_cm-nstores*56*2300; cn["net_at_rs25_after_refunds"]=cn.net_at_rs25-cn.refund
cn.to_csv(R/"city_breakeven.csv")
print(pd.DataFrame(rob).round(4).to_string()); print(cn.round(0).to_string())
