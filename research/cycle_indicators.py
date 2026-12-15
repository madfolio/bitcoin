"""Daily cycle and sentiment context, separate from forecast coefficients."""
import gzip
import json
import math
import statistics
import sys
from datetime import date,datetime,timedelta,timezone
from pathlib import Path
from collect import fetch
from market import series

OUT=Path("docs/data/cycle-indicators.json")

def build(snap,fear=None):
    today=date.fromisoformat(snap["retrieved_at"][:10])
    prices={d:v for d,v in series(snap,"Coin Metrics API","PriceUSD","PriceUSD","time",today).items() if v>0}
    issue=series(snap,"Coin Metrics API","IssTotNtv","IssTotNtv","time",today)
    d=max(prices)
    if (today-d).days>4:raise RuntimeError("Stale price observations")
    p=prices[d]
    def window(n):
        return [d-timedelta(days=i) for i in range(n)]
    def sma(n):
        days=window(n)
        return statistics.mean(prices[x] for x in days) if all(x in prices for x in days) else None
    a,b=sma(111),sma(350)
    pi=a/(2*b) if a is not None and b else None
    # Weekly sampled Sunday reference prices, not a 1400-day SMA.
    sunday=d-timedelta(days=(d.weekday()+1)%7)
    weeks=[sunday-timedelta(weeks=i) for i in range(200)]
    weekly=statistics.mean(prices[x] for x in weeks) if all(x in prices for x in weeks) else None
    days=window(365)
    revenue=[prices[x]*issue[x] for x in days] if all(x in prices and x in issue and issue[x]>=0 for x in days) else []
    puell=revenue[0]/statistics.mean(revenue) if revenue and statistics.mean(revenue)>0 else None
    rows=[
      {"id":"pi","label":"Pi Cycle Top ratio","value":pi,"unit":"×","date":str(d),"state":"Above threshold" if pi is not None and pi>=1 else "Below threshold" if pi is not None else "Unavailable","detail":"111-day SMA / (2 × 350-day SMA); level 1 is the crossover threshold, not a guaranteed top.","source":"Coin Metrics"},
      {"id":"weekly","label":"200-week moving average","value":weekly,"unit":"USD","date":str(sunday),"state":"Above average" if weekly is not None and p>weekly else "Below average" if weekly is not None and p<weekly else "At average" if weekly is not None else "Unavailable","detail":"200 consecutive Sunday reference observations; current price deviation shown separately.","deviation_pct":100*(p/weekly-1) if weekly else None,"source":"Coin Metrics"},
      {"id":"puell","label":"Puell Multiple","value":puell,"unit":"×","date":str(d),"state":"Below annual average" if puell is not None and puell<1 else "Above annual average" if puell is not None and puell>1 else "At annual average" if puell is not None else "Unavailable","detail":"Daily new issuance × reference price, divided by its 365-day mean; excludes fees.","source":"Coin Metrics"},
    ]
    rows.append(fear or {"id":"fear","label":"Fear & Greed Index","value":None,"unit":"/100","date":None,"state":"Unavailable","detail":"Source request unsuccessful or stale; no substitute sentiment score.","source":"Alternative.me"})
    return {"schema_version":1,"status":"descriptive","retrieved_at":snap["retrieved_at"],"price_date":str(d),"rows":rows}

def sentiment(today):
    try:
        data=json.loads(fetch("https://api.alternative.me/fng/",{"limit":7,"format":"json"}))["data"]
        for row in sorted(data,key=lambda r:int(r["timestamp"]),reverse=True):
            d=datetime.fromtimestamp(int(row["timestamp"]),timezone.utc).date()
            v=int(row["value"])
            if d<=today and (today-d).days<=3 and 0<=v<=100:
                return {"id":"fear","label":"Fear & Greed Index","value":v,"unit":"/100","date":str(d),"state":str(row["value_classification"]),"detail":"Provider's sentiment classification; may have a different observation date from BTC.","source":"Alternative.me"}
    except Exception as exc:
        print("Sentiment unavailable:",type(exc).__name__)
    return None

def self_test():
    d=date(2026,1,1)
    rows=[{"time":str(d-timedelta(days=i)),"PriceUSD":100,"IssTotNtv":10} for i in range(1500)]
    snap={"retrieved_at":"2026-01-02T00:00:00Z","datasets":[{"source":"Coin Metrics API","series":k,"rows":rows} for k in ("PriceUSD","IssTotNtv")]}
    r=build(snap)
    assert [x["value"] for x in r["rows"]]==[.5,100,1,None]
    assert r["rows"][1]["deviation_pct"]==0
    print("Cycle indicator self-tests passed")

def run():
    paths=sorted(Path("research-data").glob("*.json.gz"))
    if not paths:raise SystemExit("No same-run snapshot")
    with gzip.open(paths[-1],"rt",encoding="utf-8") as f:snap=json.load(f)
    report=build(snap,sentiment(datetime.now(timezone.utc).date()))
    tmp=OUT.with_suffix(".tmp");tmp.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n");tmp.replace(OUT)
    print("Cycle indicators:",report["rows"])

if __name__=="__main__":
    if "--self-test" in sys.argv:self_test()
    else:run()
