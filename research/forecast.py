"""Prospective experimental forecasts. Immutable issuance files, separate scored ledger."""
import gzip
import hashlib
import json
import math
import statistics
import sys
from datetime import date,datetime,timedelta,timezone
from pathlib import Path
from correlations import load,feature_values,growth,HORIZONS,START,END
from model_study import conservative,CONSERVATIVE,KEYS,MIN_TRAIN,solve
from liquidity_study import shift

ROOT=Path("docs/data")
ARCHIVE=ROOT/"forecast-archive"
OUT=ROOT/"forecast-log.json"
SIGNALS=ROOT/"signals.json"
VERSION="ridge-v2-frozen-discovery"
MODELS={"zero":"Unchanged price","drift":"Price-only shrunk drift","mean":"Discovery mean","structural_shrunk":"Conservative structural ridge","combined_shrunk":"Conservative combined ridge"}

def write(path,obj,exclusive=False):
    payload=json.dumps(obj,indent=2,allow_nan=False)+"\n"
    path.parent.mkdir(parents=True,exist_ok=True)
    if exclusive:
        try:
            with path.open("x",encoding="utf-8") as f:f.write(payload)
        except FileExistsError:
            pass  # Never overwrite a forecast for an already issued day and version.
    else:
        tmp=path.with_suffix(".tmp");tmp.write_text(payload,encoding="utf-8");tmp.replace(path)

def valid(f,keys):
    return all(isinstance(f.get(k),(int,float)) and math.isfinite(f[k]) for k in keys)

def attribution(train,x,keys):
    # Exact decomposition of model_study.conservative; guard against divergence.
    cols=[[r["features"][k] for r in train] for k in keys]
    means=[statistics.mean(c) for c in cols]
    scales=[statistics.pstdev(c) or 1.0 for c in cols]
    def transform(f):return [max(-2.5,min(2.5,(f[k]-mu)/sd)) for k,mu,sd in zip(keys,means,scales)]
    z=[transform(r["features"]) for r in train]
    y=[r["target"] for r in train]
    zm=[statistics.mean(c) for c in zip(*z)]
    z=[[v-m for v,m in zip(row,zm)] for row in z]
    ym=statistics.mean(y);n=len(y);p=len(keys)
    a=[[sum(r[i]*r[j] for r in z)/n+(1.0 if i==j else 0) for j in range(p)] for i in range(p)]
    b=[sum(r[i]*(v-ym) for r,v in zip(z,y))/n for i in range(p)]
    w=solve(a,b)
    parts={k:25*c*(v-m) for k,c,v,m in zip(keys,w,transform(x),zm)}
    intercept=25*ym
    total=intercept+sum(parts.values())
    expected=100*conservative(train,x,keys)
    if not math.isclose(total,expected,rel_tol=1e-10,abs_tol=1e-10):
        raise RuntimeError("Attribution does not reproduce conservative ridge")
    return {"intercept_pp":intercept,"contributions_pp":parts,"total_pp":total}

def explain_archive(archived,current,as_of):
    # Archived predictions are never edited. A reconstructed explanation is
    # published only if its rounded reference price and forecast exactly match.
    models={k:{} for k in CONSERVATIVE}
    same=archived["id"]==current["id"] and archived["price_date"]==current["price_date"] and archived["price_usd"]==current["price_usd"]
    fresh={f["horizon_days"]:f for f in current["forecasts"]}
    for f in archived["forecasts"]:
        h=f["horizon_days"]
        candidate=fresh.get(h,{})
        for k in models:
            if k not in f["predictions"]:
                models[k][str(h)]={"reason":"Model input missing at original issue"}
                continue
            original=f.get("attribution",{}).get(k)
            rebuilt=candidate.get("attribution",{}).get(k) if same and candidate.get("predictions",{}).get(k)==f["predictions"][k] else None
            part=original or rebuilt
            if not part:
                models[k][str(h)]={"reason":"Could not reproduce archived prediction; not substituted"}
                continue
            predicted=round(archived["price_usd"]*math.exp(part["total_pp"]/100),2)
            if predicted!=f["predictions"][k]:
                raise RuntimeError("Attribution and archived price disagree")
            models[k][str(h)]={**part,"predicted_usd":predicted,"provenance":"issued with forecast" if original else "reconstructed; matches archived price to cent"}
    return {"schema_version":1,"status":"experimental","as_of":as_of,"batch_id":archived["id"],"price_date":archived["price_date"],"price_usd":archived["price_usd"],"model_version":archived["model_version"],
            "method":"Exact ridge decomposition; original issue components where available, otherwise reconstruction checked against archived price. Matching rounded prediction is not proof of identical historical inputs.","models":models}

def build_batches(snap,liq,digest,issued):
    s=load(snap);price=s["PriceUSD"].by_observation
    today=issued.date()
    d=max((d for d,p in price.items() if d<today and p>0),default=None)
    if d is None or (today-d).days>3:raise RuntimeError("No recent reference price")
    if snap["retrieved_at"]!=liq["retrieved_at"]:raise RuntimeError("Snapshot mismatch")
    p=round(price[d],2);day=str(today)
    def base(version,kind,method):
        return {"schema_version":1,"id":day+"-"+kind,"issued_on":day,"issued_at":issued.isoformat(),
            "price_date":str(d),"price_usd":p,"model_version":version,"data_retrieved_at":snap["retrieved_at"],
            "data_sha256":digest,"source":"Coin Metrics PriceUSD","method":method,"forecasts":[]}
    drift=base("price-drift-v1","drift-v1","25% of trailing 365-day log return, scaled linearly by horizon; unchanged-price comparator. Experimental price-only comparator, not ridge.")
    prior=d-timedelta(days=365)
    old=price.get(prior)
    g=growth(p,round(old,2) if old else None)
    if g is not None:
        drift["training"]={"past_date":str(prior),"past_usd":round(old,2)}
        for h in HORIZONS:
            drift["forecasts"].append({"horizon_days":h,"target_date":str(d+timedelta(days=h)),"predictions":{"zero":p,"drift":round(p*math.exp(.25*g*h/365),2)}})
    model=base(VERSION,"ridge-v2","Fixed discovery training through 2023; conservative ridge alpha 1, z clip 2.5, 75% zero-return weight. Experimental, not validated. Current data features use historical availability assumptions.")
    global_rows={date.fromisoformat(r["month"]):r for r in liq["history"]}
    def features(t):
        f=feature_values(s,t);r=global_rows.get(shift(t.replace(day=1),-2),{})
        f["global_usd"]=r.get("usd_yoy");f["global_fixed"]=r.get("constant_fx_yoy")
        return f
    origins=[];t=START+timedelta(days=(6-START.weekday())%7)
    while t<=END:
        f=features(t)
        if valid(f,KEYS):origins.append((t,f))
        t+=timedelta(days=7)
    x=features(d)
    for h in HORIZONS:
        train=[]
        for t,f in origins:
            end=t+timedelta(days=h)
            if end+timedelta(days=2)>END:continue
            y=growth(price.get(end),price.get(t))
            past=t-timedelta(days=2)
            # Match discovery study's complete-case cohort, including momentum benchmark.
            if y is None or growth(price.get(past),price.get(past-timedelta(days=h))) is None:continue
            train.append({"features":f,"target":y})
        if len(train)<MIN_TRAIN:continue
        preds={"zero":p,"mean":round(p*math.exp(statistics.mean(r["target"] for r in train)),2)}
        parts={}
        for name,keys in CONSERVATIVE.items():
            if valid(x,keys):
                preds[name]=round(p*math.exp(conservative(train,x,keys)),2)
                parts[name]=attribution(train,x,keys)
        model["forecasts"].append({"horizon_days":h,"target_date":str(d+timedelta(days=h)),"training_n":len(train),"predictions":preds,"attribution":parts})
    model["training"]={"label_cutoff":str(END),"feature_version":"ridge-discovery-v2","holdout_used":False}
    return [b for b in (drift,model) if b["forecasts"]],price

def evaluate(batches,price,asof,prior_outcomes=None):
    # Preserve first observed settlement value (not silently rewritten on revisions).
    previous=prior_outcomes or {}
    entries=[];scores={}
    for b in sorted(batches,key=lambda b:b["id"],reverse=True):
        for f in b["forecasts"]:
            target=date.fromisoformat(f["target_date"])
            outcome_key=b["id"]+":"+str(f["horizon_days"])
            actual=previous.get(outcome_key)
            if actual is None and target<asof and price.get(target,0)>0:actual=round(price[target],2)
            for name,pred in f["predictions"].items():
                row={"batch":b["id"],"issued_on":b["issued_on"],"price_date":b["price_date"],"model":name,"model_version":b["model_version"],
                     "horizon_days":f["horizon_days"],"target_date":f["target_date"],"reference_usd":b["price_usd"],"predicted_usd":pred,
                     "actual_usd":actual,"status":"settled" if actual is not None else "awaiting observation" if target<asof else "pending"}
                if actual is not None:
                    row["absolute_pct_error"]=round(100*abs(pred/actual-1),4)
                    row["direction_correct"]=None if pred==b["price_usd"] else (pred>b["price_usd"])==(actual>b["price_usd"])
                    row["beat_unchanged"]=abs(math.log(pred/actual))<abs(math.log(b["price_usd"]/actual))
                    key=b["model_version"]+":"+name+":"+str(f["horizon_days"])
                    scores.setdefault(key,[]).append(row)
                entries.append(row)
    summary=[]
    for key,rs in sorted(scores.items()):
        direction=[r["direction_correct"] for r in rs if r["direction_correct"] is not None]
        summary.append({"model_version":rs[0]["model_version"],"model":rs[0]["model"],"horizon_days":rs[0]["horizon_days"],"n":len(rs),
            "mape":round(statistics.mean(r["absolute_pct_error"] for r in rs),3),
            "direction_accuracy":round(statistics.mean(direction),4) if direction else None,
            "beat_unchanged_rate":round(statistics.mean(r["beat_unchanged"] for r in rs),4)})
    return entries,summary

def run():
    paths=sorted(Path("research-data").glob("*.json.gz"))
    if not paths:raise SystemExit("No same-run snapshot")
    with gzip.open(paths[-1],"rb") as f:payload=f.read()
    snap=json.loads(payload);liq=json.loads((ROOT/"liquidity.json").read_text())
    issued=datetime.now(timezone.utc)
    batches,prices=build_batches(snap,liq,hashlib.sha256(payload).hexdigest(),issued)
    for b in batches:write(ARCHIVE/(b["id"]+".json"),b,True)
    all_batches=[json.loads(p.read_text()) for p in sorted(ARCHIVE.glob("*.json"))]
    prior={}
    if OUT.exists():
        for r in json.loads(OUT.read_text()).get("entries",[]):
            if r.get("actual_usd") is not None:prior[r["batch"]+":"+str(r["horizon_days"])]=r["actual_usd"]
    entries,scores=evaluate(all_batches,prices,issued.date(),prior)
    report={"schema_version":1,"status":"experimental","retrieved_at":snap["retrieved_at"],"as_of":issued.isoformat(),
            "labels":MODELS,"latest_batches":[b for b in all_batches if b["issued_on"]==max(a["issued_on"] for a in all_batches)],
            "entries":entries,"scores":scores,"warning":"Experimental point forecasts, no calibrated probabilities or intervals. Discovery-only training; historical input availability assumptions. Overlapping forecasts are not independent."}
    write(OUT,report)
    current=next((b for b in batches if b["model_version"]==VERSION),None)
    if current:
        archived=next(b for b in all_batches if b["id"]==current["id"])
        signals=explain_archive(archived,current,issued.isoformat())
        write(SIGNALS,signals)
        print("Attribution cells:",sum("total_pp" in v for m in signals["models"].values() for v in m.values()))
    print("Forecast ledger:",len(all_batches),"batches",len(entries),"forecasts",sum(r["status"]=="settled" for r in entries),"settled")
    for b in report["latest_batches"]:print(b["id"],b["forecasts"])

def self_test():
    b={"id":"test","issued_on":"2026-01-01","price_date":"2025-12-31","price_usd":100,"model_version":"test",
       "forecasts":[{"horizon_days":7,"target_date":"2026-01-07","predictions":{"zero":100,"drift":110}}]}
    rs,sc=evaluate([b],{date(2026,1,7):120},date(2026,1,8))
    assert len(rs)==2 and rs[1]["actual_usd"]==120 and rs[1]["beat_unchanged"]
    assert rs[1]["direction_correct"] and len(sc)==2
    rs,_=evaluate([b],{date(2026,1,7):130},date(2026,1,8),{"test:7":120})
    assert rs[1]["actual_usd"]==120
    rs,_=evaluate([b],{date(2026,1,7):120},date(2026,1,7))
    assert all(r["status"]=="pending" for r in rs)
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/"test.json";write(p,{"first":1},True);write(p,{"second":2},True)
        assert json.loads(p.read_text())=={"first":1}
    train=[{"features":{"a":float(i)},"target":.01*i} for i in range(10)]
    p=attribution(train,{"a":8.0},("a",))
    assert math.isclose(p["total_pp"],p["intercept_pp"]+sum(p["contributions_pp"].values()))
    assert math.isclose(p["total_pp"],100*conservative(train,{"a":8.0},("a",)))
    print("Forecast ledger self-tests passed")

if __name__=="__main__":
    if "--self-test" in sys.argv:self_test()
    else:run()
