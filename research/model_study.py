"""Fixed candidate ridge models, expanding-window discovery evaluation only.

2024+ remains reserved. No current forecast or trading signal is produced.
"""
import gzip
import hashlib
import json
import math
import statistics
import sys
from datetime import date,timedelta
from pathlib import Path
from correlations import load,feature_values,growth,HORIZONS,START,END
from liquidity_study import shift

OUT=Path("docs/data/model-study.json")
VERSION="ridge-discovery-v2"
EVAL_START=date(2020,1,1)
MIN_TRAIN=104
ALPHA=0.1
GROUPS={
 "macro":("us_m2","fed_liquidity","usd","real_yields","nasdaq","vix"),
 "structural":("mvrv","issuance","halving","hash_rate"),
 "combined":("us_m2","fed_liquidity","usd","real_yields","nasdaq","vix","mvrv","issuance","halving","hash_rate","momentum"),
 "combined_global":("us_m2","fed_liquidity","usd","real_yields","nasdaq","vix","mvrv","issuance","halving","hash_rate","momentum","global_usd","global_fixed"),
}
CONSERVATIVE={"structural_shrunk":GROUPS["structural"],"combined_shrunk":GROUPS["combined_global"]}
KEYS=GROUPS["combined_global"]
BASELINES=("zero","mean","momentum")
LABELS={"zero":"Unchanged price","mean":"Expanding mean","momentum":"Trailing horizon return","macro":"Macro ridge","structural":"Supply and valuation ridge","combined":"Combined ridge","combined_global":"Combined + international M2 ridge","structural_shrunk":"Conservative structural ridge","combined_shrunk":"Conservative combined ridge"}

def solve(a,b):
    # Small positive definite regularised normal equation, partial pivoting.
    m=[list(row)+[v] for row,v in zip(a,b)]
    n=len(b)
    for j in range(n):
        k=max(range(j,n),key=lambda i:abs(m[i][j]))
        if abs(m[k][j])<1e-12:raise RuntimeError("Singular ridge system")
        m[j],m[k]=m[k],m[j]
        d=m[j][j];m[j]=[v/d for v in m[j]]
        for i in range(n):
            if i==j:continue
            c=m[i][j]
            m[i]=[u-c*v for u,v in zip(m[i],m[j])]
    return [r[-1] for r in m]

def ridge(train,x,keys,alpha=ALPHA):
    # Standardise using only eligible training rows. Intercept unpenalised.
    cols=[[r["features"][k] for r in train] for k in keys]
    means=[statistics.mean(c) for c in cols]
    scales=[statistics.pstdev(c) or 1.0 for c in cols]
    z=[[ (r["features"][k]-mu)/sd for k,mu,sd in zip(keys,means,scales)] for r in train]
    y=[r["target"] for r in train];ym=statistics.mean(y)
    n=len(y);p=len(keys)
    a=[[sum(r[i]*r[j] for r in z)/n+(alpha if i==j else 0) for j in range(p)] for i in range(p)]
    b=[sum(r[i]*(v-ym) for r,v in zip(z,y))/n for i in range(p)]
    coef=solve(a,b)
    return ym+sum(w*(x[k]-mu)/sd for w,k,mu,sd in zip(coef,keys,means,scales))

def conservative(train,x,keys):
    # Predeclared second experiment, chosen after v1 discovery failure.
    # Train-only means/scales, clipped covariates, regularisation and zero-return shrinkage.
    cols=[[r["features"][k] for r in train] for k in keys]
    means=[statistics.mean(c) for c in cols]
    scales=[statistics.pstdev(c) or 1.0 for c in cols]
    def clip(v):return max(-2.5,min(2.5,v))
    def transform(f):return [clip((f[k]-mu)/sd) for k,mu,sd in zip(keys,means,scales)]
    z=[transform(r["features"]) for r in train]
    y=[r["target"] for r in train]
    # Centre clipped training covariates before fitting the intercept.
    zm=[statistics.mean(c) for c in zip(*z)]
    z=[[v-m for v,m in zip(row,zm)] for row in z]
    ym=statistics.mean(y);n=len(y);p=len(keys)
    a=[[sum(r[i]*r[j] for r in z)/n+(1.0 if i==j else 0) for j in range(p)] for i in range(p)]
    b=[sum(r[i]*(v-ym) for r,v in zip(z,y))/n for i in range(p)]
    w=solve(a,b)
    raw=ym+sum(c*(v-m) for c,v,m in zip(w,transform(x),zm))
    return 0.25*raw

def candidates(rows,h):
    out=[]
    for row in rows:
        t=row["origin"]
        if t<EVAL_START:continue
        # The target date plus a conservative two-day buffer must precede this origin.
        train=[r for r in rows if r["matured"]<=t]
        if len(train)<MIN_TRAIN:continue
        preds={"zero":0.0,"mean":statistics.mean(r["target"] for r in train),"momentum":row["momentum_baseline"]}
        for name,keys in GROUPS.items():preds[name]=ridge(train,row["features"],keys)
        for name,keys in CONSERVATIVE.items():preds[name]=conservative(train,row["features"],keys)
        if not all(math.isfinite(v) for v in preds.values()):raise RuntimeError("Nonfinite model estimate")
        out.append({"origin":t,"target":row["target"],"preds":preds,"train_n":len(train)})
    return out

def metrics(results):
    if not results:return {}
    def mse(key):return statistics.mean((r["preds"][key]-r["target"])**2 for r in results)
    best=min(BASELINES,key=mse);base=mse(best)
    return {"n":len(results),"best_baseline":best,"models":{
        key:{"rmse_log_pct":round(100*math.sqrt(mse(key)),3),
             "mae_log_pct":round(100*statistics.mean(abs(r["preds"][key]-r["target"]) for r in results),3),
             "r2_vs_zero":round(1-mse(key)/mse("zero"),4) if mse("zero")>0 else None,
             "r2_vs_best_baseline":round(1-mse(key)/base,4) if base>0 else None,
             "direction_accuracy":round(statistics.mean((r["preds"][key]>0)==(r["target"]>0) for r in results if r["preds"][key]!=0),4) if any(r["preds"][key]!=0 for r in results) else None}
        for key in LABELS}}

def build(snapshot,liquidity,digest):
    if snapshot["retrieved_at"]!=liquidity["retrieved_at"]:raise RuntimeError("Snapshot mismatch")
    series=load(snapshot);price=series["PriceUSD"].by_observation
    global_rows={date.fromisoformat(r["month"]):r for r in liquidity["history"]}
    origins=[];t=START+timedelta(days=(6-START.weekday())%7)
    while t<=END:
        f=feature_values(series,t)
        # Same conservative two-calendar-month observation buffer as liquidity study.
        r=global_rows.get(shift(t.replace(day=1),-2),{})
        f["global_usd"]=r.get("usd_yoy");f["global_fixed"]=r.get("constant_fx_yoy")
        if all(isinstance(f.get(k),(int,float)) and math.isfinite(f[k]) for k in KEYS):origins.append((t,f))
        t+=timedelta(days=7)
    report={}
    for h in HORIZONS:
        rows=[]
        for t,f in origins:
            end=t+timedelta(days=h)
            matured=end+timedelta(days=2)
            if matured>END:continue
            target=growth(price.get(end),price.get(t))
            # Trailing horizon return ends two days before origin.
            past=t-timedelta(days=2)
            momentum=growth(price.get(past),price.get(past-timedelta(days=h)))
            if target is None or momentum is None:continue
            rows.append({"origin":t,"matured":matured,"features":f,"target":target,"momentum_baseline":momentum})
        results=candidates(rows,h)
        spaced=[]
        for r in results:
            if not spaced or (r["origin"]-spaced[-1]["origin"]).days>=h:spaced.append(r)
        report[str(h)]={"weekly":metrics(results),"nonoverlap":metrics(spaced) if len(spaced)>=8 else {"n":len(spaced)},
            "first":str(results[0]["origin"]) if results else None,"last":str(results[-1]["origin"]) if results else None,
            "min_train":min((r["train_n"] for r in results),default=0)}
    return {"schema_version":1,"status":"experimental","retrieved_at":snapshot["retrieved_at"],"data_sha256":digest,
            "version":VERSION,"discovery_cutoff":str(END),"evaluation_start":str(EVAL_START),"holdout_start":"2024-01-01",
            "alpha":ALPHA,"conservative_spec":{"alpha":1.0,"standardised_clip":2.5,"zero_anchor_weight":0.75},"groups":{k:list(v) for k,v in (GROUPS|CONSERVATIVE).items()},"labels":LABELS,"horizons":report,
            "warning":"Discovery validation only. Revised macro/on-chain data and assumed release delays; not a true point-in-time backtest. No forecasts. Matched complete cases. Nonoverlapping windows not necessarily independent."}

def self_test():
    train=[{"features":{"a":float(i)},"target":2+3*i} for i in range(10)]
    assert abs(ridge(train,{"a":4.5},("a",))-15.5)<1e-9
    assert abs(ridge(train,{"a":9.0},("a",),1e-8)-29)<1e-5
    assert solve([[2.,1.],[1.,2.]],[3.,3.])==[1.,1.]
    rows=[{"target":1.,"preds":{k:0. if k=="zero" else 1. for k in LABELS}}]
    assert metrics(rows)["models"]["mean"]["rmse_log_pct"]==0
    assert metrics(rows)["models"]["zero"]["direction_accuracy"] is None
    assert abs(conservative(train,{"a":4.5},("a",))-15.5*.25)<1e-9
    assert conservative(train,{"a":1e9},("a",))==conservative(train,{"a":1e12},("a",))
    print("Model study self-tests passed")

def run():
    paths=sorted(Path("research-data").glob("*.json.gz"))
    if not paths:raise SystemExit("No same-run snapshot")
    with gzip.open(paths[-1],"rb") as f:payload=f.read()
    snap=json.loads(payload)
    liq=json.loads((OUT.parent/"liquidity.json").read_text())
    report=build(snap,liq,hashlib.sha256(payload).hexdigest())
    if not any(r["weekly"] for r in report["horizons"].values()):raise RuntimeError("No eligible evaluation origins")
    tmp=OUT.with_suffix(".tmp");tmp.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n");tmp.replace(OUT)
    for h,r in report["horizons"].items():
        print("Model study",h,"weekly",r["weekly"],"nonoverlap",r["nonoverlap"].get("n",0))

if __name__=="__main__":
    if "--self-test" in sys.argv:self_test()
    else:run()
