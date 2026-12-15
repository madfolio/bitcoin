"""Exploratory comparison of released-month proxy liquidity and future BTC returns."""
import calendar
import json
import math
import statistics
from datetime import date
from pathlib import Path

OUT=Path("docs/data/liquidity-study.json")
END=date(2023,12,31)
LEADS=(0,1,2,3,6)
HORIZONS=(1,3,6,12)
BUFFER=2
MEASURES=("usd_yoy","constant_fx_yoy")

def shift(m,n):
    i=m.year*12+m.month-1+n
    return date(i//12,i%12+1,1)

def month_end(m):
    return m.replace(day=calendar.monthrange(m.year,m.month)[1])

def corr(x,y):
    try:return round(statistics.correlation(x,y),4) if len(x)>=12 else None
    except statistics.StatisticsError:return None

def build(liq,market):
    if liq["retrieved_at"]!=market["retrieved_at"]:
        raise RuntimeError("Liquidity and market reports must use the same snapshot")
    obs={date.fromisoformat(r["month"]):r for r in liq["history"]}
    prices={}
    for r in market["monthly"]:
        d=date.fromisoformat(r["date"])
        if d==month_end(d) and d<=END and r["usd"]>0:prices[d.replace(day=1)]=r["usd"]
    studies={}
    for h in HORIZONS:
        points=[]
        for m,p in sorted(prices.items()):
            end=shift(m,h)
            if end not in prices or month_end(end)>END:continue
            features={}
            for l in LEADS:
                source=shift(m,-BUFFER-l)
                row=obs.get(source,{})
                if not all(isinstance(row.get(k),(float,int)) and math.isfinite(row[k]) for k in MEASURES):break
                features[str(l)]={"observation_month":str(source),**{k:row[k] for k in MEASURES}}
            if len(features)!=len(LEADS):continue
            points.append({"origin":str(month_end(m)),"target_end":str(month_end(end)),"btc_return":round(100*math.log(prices[end]/p),4),"features":features})
        stats={}
        for k in MEASURES:
            stats[k]={}
            for l in LEADS:
                x=[p["features"][str(l)][k] for p in points];y=[p["btc_return"] for p in points]
                selected=[];last=None
                for i,p in enumerate(points):
                    m=date.fromisoformat(p["origin"]).replace(day=1)
                    if last is None or m>=shift(last,h):selected.append(i);last=m
                stats[k][str(l)]={"r":corr(x,y),"n":len(points),"nonoverlap_n":len(selected),"nonoverlap_r":corr([x[i] for i in selected],[y[i] for i in selected])}
        studies[str(h)]={"points":points,"stats":stats}
    return {"schema_version":1,"status":"exploratory","retrieved_at":liq["retrieved_at"],"cutoff":str(END),"buffer_months":BUFFER,"leads":list(LEADS),"horizons":list(HORIZONS),"studies":studies,
        "method":"Month-end BTC forward log returns; annual M2 growth; same origin dates across both measures and all leads within each horizon; two-calendar-month observation buffer plus selected extra lead. Revised values and assumed delays, not point-in-time."}

def self_test():
    assert shift(date(2023,1,1),-2)==date(2022,11,1)
    assert month_end(date(2020,2,1))==date(2020,2,29)
    months=[shift(date(2016,1,1),i) for i in range(108)]
    l={"retrieved_at":"test","history":[{"month":str(m),"usd_yoy":i/10,"constant_fx_yoy":i/20} for i,m in enumerate(months)]}
    b={"retrieved_at":"test","monthly":[{"date":str(month_end(m)),"usd":100+i*i} for i,m in enumerate(months)]}
    r=build(l,b)
    for h,s in r["studies"].items():
        assert s["points"] and all(p["target_end"]<=str(END) for p in s["points"])
        p=s["points"][0]
        assert p["features"]["0"]["observation_month"]==str(shift(date.fromisoformat(p["origin"]).replace(day=1),-2))
        assert p["features"]["6"]["observation_month"]==str(shift(date.fromisoformat(p["origin"]).replace(day=1),-8))
        assert all(v["n"]==len(s["points"]) for k in s["stats"].values() for v in k.values())
    print("Liquidity study self-tests passed")

if __name__=="__main__":
    import sys
    if "--self-test" in sys.argv:self_test()
    else:
        root=OUT.parent
        r=build(json.loads((root/"liquidity.json").read_text()),json.loads((root/"market.json").read_text()))
        tmp=OUT.with_suffix(".tmp")
        tmp.write_text(json.dumps(r,allow_nan=False,separators=(",",":"))+"\n")
        tmp.replace(OUT)
        for h,s in r["studies"].items():
            print("Liquidity study",h,"months",len(s["points"]),"matched origins",s["stats"])
