"""Publish a non-commercial, attributed daily market observation summary.

No prediction, signal score or holdout evaluation. Source rows stay local.
"""
import gzip
import json
import math
import sys
from datetime import date,timedelta
from pathlib import Path

OUT=Path("docs/data/market.json")

def series(snapshot,source,key,field,time_field,today):
    datasets=[d for d in snapshot["datasets"] if d["source"]==source and d.get("series")==key]
    rows={}
    for dataset in datasets:
        for row in dataset["rows"]:
            try:
                d=date.fromisoformat(row[time_field][:10])
                v=float(row[field])
                if d<today and math.isfinite(v):
                    if d in rows and rows[d]!=v:raise RuntimeError("Conflicting observations")
                    rows[d]=v
            except (ValueError,TypeError,KeyError):
                continue
    return rows

def previous(rows,cutoff,max_gap=0):
    eligible=[d for d in rows if cutoff-timedelta(days=max_gap)<=d<=cutoff]
    if not eligible:return None
    d=max(eligible);return d,rows[d]

def change(now,old):
    return round(100*(now/old-1),2) if now>0 and old is not None and old>0 else None

def build(snap):
    today=date.fromisoformat(snap["retrieved_at"][:10])
    def cm(key):return series(snap,"Coin Metrics API",key,key,"time",today)
    def fred(key):return series(snap,"FRED",key,"value","date",today)
    prices={d:v for d,v in cm("PriceUSD").items() if v>0}
    last=previous(prices,today-timedelta(days=1),3)
    if last is None:raise RuntimeError("No recent Coin Metrics price; refuse to publish stale market snapshot")
    d,p=last
    returns={}
    for h in (7,30,90,365):
        returns[str(h)]=change(p,prices.get(d-timedelta(days=h)))
    # Keep chart data modest: latest available observation of each calendar month,
    # plus the last 366 daily observations; no interpolation or forward filling.
    months={}
    for dt in sorted(prices):months[dt.strftime("%Y-%m")]=dt
    history=[{"date":str(dt),"usd":round(prices[dt],2)} for dt in sorted(months.values())]
    daily=[{"date":str(dt),"usd":round(prices[dt],2)} for dt in sorted(prices) if dt>=d-timedelta(days=365)]
    indicators=[]
    def add(label,value,unit,when,source,series_id):
        indicators.append({"label":label,"value":round(value,3) if value is not None and math.isfinite(value) else None,"unit":unit,"date":str(when) if when else None,"source":source,"series":series_id})
    for label,key,unit,scale in [
        ("MVRV ratio","CapMVRVCur","×",1),("Circulating BTC","SplyCur","million BTC",1e6),
        ("Daily BTC issuance","IssTotNtv","BTC",1)]:
        item=previous(cm(key),d,3)
        add(label,item[1]/scale if item else None,unit,item[0] if item else None,"Coin Metrics",key)
    supply=cm("SplyCur");issue=cm("IssTotNtv")
    window=[issue.get(d-timedelta(days=i)) for i in range(90)]
    rate=100*sum(window)*365/90/supply[d] if d in supply and supply[d]>0 and all(v is not None and v>=0 for v in window) else None
    add("Annualised issuance (90D)",rate,"%",d if rate is not None else None,"Coin Metrics","IssTotNtv / SplyCur")
    # Public-domain Board of Governors series only; don't republish third-party index data.
    for label,key,unit,scale,age in [
        ("US M2","M2SL","USD trillion",1000,90),("Fed total assets","WALCL","USD trillion",1e6,16),
        ("Broad USD index","DTWEXBGS","index",1,7),("US 10Y real yield","DFII10","%",1,7)]:
        rows=fred(key);item=previous(rows,today-timedelta(days=1),age-1)
        add(label,item[1]/scale if item else None,unit,item[0] if item else None,"Board of Governors via FRED",key)
        if key=="M2SL":
            old=None
            if item:
                try:old=rows.get(item[0].replace(year=item[0].year-1))
                except ValueError:pass
            add("US M2 annual growth",change(item[1],old) if item else None,"%",item[0] if item else None,"Board of Governors via FRED",key)
    # Calendar days only; avoid pretending to know block-height progress.
    event=date(2024,4,20)
    cycle={"last_halving":str(event),"elapsed_days":(d-event).days if d>=event else None}
    return {"schema_version":1,"status":"observations","retrieved_at":snap["retrieved_at"],"price_date":str(d),"price_usd":round(p,2),
            "price_source":"Coin Metrics PriceUSD (daily reference observation)","returns_pct":returns,
            "monthly":history,"daily":daily,"indicators":indicators,"cycle":cycle}

def run():
    paths=sorted(Path("research-data").glob("*.json.gz"))
    if not paths:raise SystemExit("No same-run local snapshot")
    with gzip.open(paths[-1],"rt",encoding="utf-8") as f:snap=json.load(f)
    report=build(snap)
    OUT.parent.mkdir(parents=True,exist_ok=True)
    tmp=OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    tmp.replace(OUT)
    print("Market observations:",report["price_date"],"BTC/USD",report["price_usd"],"indicators",len(report["indicators"]))

def self_test():
    s={"retrieved_at":"2026-01-10T09:00:00+00:00","datasets":[{"source":"Coin Metrics API","series":"PriceUSD","rows":[{"time":"2026-01-02","PriceUSD":"100"},{"time":"2026-01-09","PriceUSD":"110"},{"time":"2026-01-10","PriceUSD":"999"}]}]}
    r=build(s)
    assert r["price_date"]=="2026-01-09" and r["price_usd"]==110
    assert r["returns_pct"]["7"]==10 and r["returns_pct"]["30"] is None
    assert len(r["monthly"])==1 and len(r["daily"])==2
    assert all(i["value"] is None for i in r["indicators"])
    print("Market snapshot self-tests passed")

if __name__=="__main__":
    if "--self-test" in sys.argv:self_test()
    else:run()
