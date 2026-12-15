"""Discovery-only robustness diagnostics, never a forecasting or trading model."""
import gzip
import hashlib
import json
import math
import random
import statistics
import sys
from datetime import date,timedelta
from pathlib import Path
from correlations import START,END,HORIZONS,FEATURES,load,feature_values,growth,pearson,rounded

LAGS=(0,7,14,28,56,91,182)
OUT=Path("docs/data/robustness.json")
PERIODS=((date(2015,1,1),date(2018,12,31)),(date(2019,1,1),END))
ROLL_YEARS=3

def residual(values, controls):
    """OLS residual using Gram-Schmidt on centred controls; no third-party deps."""
    out=[v-statistics.mean(values) for v in values]
    basis=[]
    for col in controls:
        mean=statistics.mean(col)
        u=[v-mean for v in col]
        for q in basis:
            projection=sum(a*b for a,b in zip(u,q))
            u=[a-projection*b for a,b in zip(u,q)]
        norm=math.sqrt(sum(a*a for a in u))
        if norm<1e-10: continue
        q=[a/norm for a in u]
        basis.append(q)
        p=sum(a*b for a,b in zip(out,q))
        out=[a-p*b for a,b in zip(out,q)]
    return out

def adjusted(x,y,controls):
    a,b=residual(x,controls),residual(y,controls)
    if min(sum(v*v for v in a),sum(v*v for v in b))<1e-16: return None
    return pearson(a,b)

def nonoverlap(pairs,h):
    result=[]
    for p in pairs:
        if not result or (p[0]-result[-1][0]).days>=h: result.append(p)
    return result

def estimate(pairs,h):
    if len(pairs)<30: return None
    x=[p[1] for p in pairs];y=[p[2] for p in pairs]
    t=[(p[0]-START).days/365.25 for p in pairs]
    r=pearson(x,y)
    if r is None: return None
    spaced=nonoverlap(pairs,h)
    return {"r":rounded(r),"time_adjusted":rounded(adjusted(x,y,[t])),
            "n":len(pairs),"nonoverlap_n":len(spaced),
            "nonoverlap_r":rounded(pearson([p[1] for p in spaced],[p[2] for p in spaced])) if len(spaced)>=8 else None,
            "first":pairs[0][0].isoformat(),"last":pairs[-1][0].isoformat()}

def permutation(pairs,h,seed):
    # Exploratory null: exchangeable, equal-length contiguous blocks after linear detrending.
    # No p-value when fewer than eight complete blocks or weekly gaps.
    block=max(13,math.ceil(h/7))
    nblocks=len(pairs)//block
    if nblocks<8 or any((b[0]-a[0]).days!=7 for a,b in zip(pairs,pairs[1:])): return None
    subset=pairs[:nblocks*block]
    t=[(p[0]-START).days/365.25 for p in subset]
    x=residual([p[1] for p in subset],[t]);y=residual([p[2] for p in subset],[t])
    if min(sum(v*v for v in x),sum(v*v for v in y))<1e-16:return None
    observed=pearson(x,y)
    if observed is None:return None
    blocks=[x[i:i+block] for i in range(0,len(x),block)]
    rng=random.Random(seed)
    count=0
    draws=999
    for _ in range(draws):
        order=list(range(nblocks));rng.shuffle(order)
        perm=[v for i in order for v in blocks[i]]
        r=pearson(perm,y)
        if r is not None and abs(r)>=abs(observed)-1e-12:count+=1
    return {"p":(count+1)/(draws+1),"blocks":nblocks,"block_weeks":block,"n":len(subset)}

def holm(tests):
    # Correct across the fixed zero-lag family (all 66 planned tests, even unavailable ones).
    ordered=sorted(tests,key=lambda v:v["p"])
    prev=0.0
    for i,test in enumerate(ordered):
        prev=max(prev,min(1.0,test["p"]*(len(FEATURES)*len(HORIZONS)-i)))
        test["holm_p"]=rounded(prev)

def run(path):
    with gzip.open(path,"rb") as f: payload=f.read()
    snap=json.loads(payload)
    s=load(snap);price=s["PriceUSD"].by_observation
    dates=[]
    t=START+timedelta(days=(6-START.weekday())%7)
    while t<=END:
        dates.append(t);t+=timedelta(days=7)
    features={t:feature_values(s,t) for t in dates}
    rows=[];tests=[]
    for k,(label,quality,source) in FEATURES.items():
        cells={}
        for h in HORIZONS:
            pairs=[]
            matched=[]
            for t in dates:
                if t+timedelta(days=h)>END:continue
                y=growth(price.get(t+timedelta(days=h)),price.get(t))
                if y is None:continue
                x=features[t][k]
                if x is not None:pairs.append((t,x,y))
                lagged=[features.get(t-timedelta(days=l),{}).get(k) for l in LAGS]
                if all(v is not None for v in lagged):matched.append((t,lagged,y))
            e=estimate(pairs,h)
            if e is None:
                cells[str(h)]=None;continue
            lag_grid={str(l):estimate([(t,xx[i],y) for t,xx,y in matched],h) for i,l in enumerate(LAGS)}
            periods=[]
            for a,b in PERIODS:
                pp=[p for p in pairs if a<=p[0] and p[0]+timedelta(days=h)<=b]
                periods.append({"label":f"{a.year}–{b.year}","estimate":estimate(pp,h)})
            rolling=[]
            for year in range(2015,2022):
                a=date(year,1,1);b=date(year+ROLL_YEARS-1,12,31)
                pp=[p for p in pairs if a<=p[0] and p[0]+timedelta(days=h)<=b]
                est=estimate(pp,h)
                if est:rolling.append({"period":f"{a.year}–{b.year}","r":est["r"],"n":est["n"],"nonoverlap_n":est["nonoverlap_n"]})
            if k in {"issuance","mvrv","hash_rate"}:
                x=[p[1] for p in pairs];y=[p[2] for p in pairs]
                tt=[(p[0]-START).days/365.25 for p in pairs]
                cycle=[features[p[0]]["halving"] for p in pairs]
                e["time_cycle_adjusted"]=rounded(adjusted(x,y,[tt,cycle]))
            test=permutation(pairs,h,20261215+list(FEATURES).index(k)*1000+h)
            if test:tests.append(test)
            cells[str(h)]={"base":e,"lags":lag_grid,"periods":periods,"rolling":rolling,"test":test}
        rows.append({"id":k,"label":label,"quality":quality,"cells":cells})
    holm(tests)
    report={"schema_version":1,"status":"exploratory","as_of":snap["retrieved_at"],"data_sha256":hashlib.sha256(payload).hexdigest(),
            "sample_start":START.isoformat(),"label_cutoff":END.isoformat(),"holdout_start":"2024-01-01",
            "lags":list(LAGS),"horizons":list(HORIZONS),"planned_tests":len(FEATURES)*len(HORIZONS),
            "available_tests":len(tests),"rows":rows}
    if not any(c for r in rows for c in r["cells"].values()):raise RuntimeError("No robustness results")
    OUT.parent.mkdir(parents=True,exist_ok=True)
    tmp=OUT.with_suffix(".tmp");tmp.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8");tmp.replace(OUT)
    for row in rows:
        for h in ("90","180","730"):
            c=row["cells"][h]
            if c:print(row["id"],h,"base",c["base"],"p",c["test"],"periods",[(p["label"],p["estimate"]["r"] if p["estimate"] else None) for p in c["periods"]])
    print("Available permutation tests:",len(tests))

def self_test():
    x=list(range(50));y=[3*i+2 for i in x]
    assert adjusted(x,y,[x]) is None
    t=[date(2015,1,4)+timedelta(days=7*i) for i in range(50)]
    pairs=list(zip(t,x,y));e=estimate(pairs,730)
    assert e["r"]==1 and e["nonoverlap_r"] is None and e["nonoverlap_n"]==1
    assert permutation(pairs,730,1) is None
    tests=[{"p":.001},{"p":.02}];holm(tests)
    assert tests[0]["holm_p"]==.066 and tests[1]["holm_p"]==1
    assert abs(adjusted([1,0,2,0,3],[1,0,2,0,3],[[0,1,2,3,4]])-1)<1e-9
    print("Robustness self-tests passed")

if __name__=="__main__":
    if "--self-test" in sys.argv:self_test()
    else:
        paths=sorted(Path("research-data").glob("*.json.gz"))
        if not paths:raise SystemExit("No local snapshot")
        run(paths[-1])
