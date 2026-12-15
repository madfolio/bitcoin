"""Exploratory weekly forward-return correlations; no forecasts or trading signals.

Uses the same-run local snapshot. The 2024+ period is reserved for later testing.
Raw observations never enter the public result.
"""
import gzip
import hashlib
import json
import math
import random
import statistics
import sys
from bisect import bisect_right
from datetime import date, timedelta
from pathlib import Path

HORIZONS = (7, 30, 90, 180, 365, 730)
START = date(2015, 1, 1)
END = date(2023, 12, 31)
OUT = Path("docs/data/correlations.json")
# These are fixed hypotheses, not selected by inspecting results.
FEATURES = {
    "us_m2": ("US M2 • 3-month growth", "Initial-release values", "ALFRED M2SL"),
    "fed_liquidity": ("Fed net liquidity • 13-week change", "Exploratory; revised reverse repo input", "FRED WALCL, WDTGAL, RRPONTSYD"),
    "usd": ("US dollar • 30-day return", "Exploratory; latest revision", "FRED DTWEXBGS"),
    "real_yields": ("US real yield • 30-day change", "Exploratory; latest revision", "FRED DFII10"),
    "nasdaq": ("Nasdaq 100 • 30-day return", "Exploratory; latest revision", "FRED NASDAQ100"),
    "vix": ("VIX • level", "Exploratory; latest revision", "FRED VIXCLS"),
    "mvrv": ("MVRV • log ratio", "Exploratory; retrospective on-chain data", "Coin Metrics CapMVRVCur"),
    "issuance": ("BTC issuance • annualised 90-day rate", "Exploratory; retrospective on-chain data", "Coin Metrics IssTotNtv, SplyCur"),
    "halving": ("Halving • days since last event", "Known historical event dates; few independent cycles", "Bitcoin protocol"),
    "hash_rate": ("Hash rate • 90-day growth", "Exploratory; retrospective on-chain data", "Coin Metrics HashRate"),
    "momentum": ("BTC • 30-day momentum", "Exploratory; retrospective price", "Coin Metrics PriceUSD"),
}

def parse_day(s):
    return date.fromisoformat(s[:10])

def numeric(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None

class Series:
    def __init__(self, rows, field, time_field, delay, initial=False):
        self.events = []
        for row in rows:
            try:
                obs = parse_day(row[time_field])
                v = numeric(row.get(field))
                if v is None:
                    continue
                available = parse_day(row["realtime_start"]) + timedelta(days=1) if initial else obs + timedelta(days=delay)
                if available < obs:
                    continue
                self.events.append((available, obs, v))
            except (KeyError, ValueError, TypeError):
                continue
        self.events.sort()
        self.times = [x[0] for x in self.events]
        self.by_observation = {obs: v for _, obs, v in self.events}
    def at(self, t, max_age, before=None):
        # Choose latest observation released by t, not simply the most recent release.
        i = bisect_right(self.times, t)
        best = None
        for available, obs, v in reversed(self.events[:i]):
            if obs <= (before or t) and (t-obs).days <= max_age:
                if best is None or obs > best[0]:
                    best = (obs, v)
        return best

def load(snapshot):
    def get(source, series, kind=None):
        return next((d["rows"] for d in snapshot["datasets"] if d["source"] == source and d.get("series") == series and (kind is None or d.get("type") == kind)), [])
    def cm(metric):
        return Series(get("Coin Metrics API", metric), metric, "time", 2)
    def fred(series, initial=False, delay=7):
        return Series(get("ALFRED" if initial else "FRED", series, "initial_release" if initial else "current_revision"), "value", "date", delay, initial)
    return {k: cm(k) for k in ("PriceUSD","CapMVRVCur","SplyCur","IssTotNtv","HashRate")} | {
        "M2SL":fred("M2SL",True), "WALCL":fred("WALCL",True),
        "WDTGAL":fred("WDTGAL",True), "RRPONTSYD":fred("RRPONTSYD"),
        "DTWEXBGS":fred("DTWEXBGS"), "DFII10":fred("DFII10"),
        "NASDAQ100":fred("NASDAQ100"), "VIXCLS":fred("VIXCLS")}

def val(item):
    return item[1] if item else None

def growth(a,b):
    return math.log(a/b) if a is not None and b is not None and a>0 and b>0 else None

def difference(a,b):
    return a-b if a is not None and b is not None else None

def feature_values(s,t):
    def daily(key, lookback=0):
        cutoff=t-timedelta(days=lookback)
        return val(s[key].at(cutoff, 18))
    m=s["M2SL"].at(t,100)
    old_m=s["M2SL"].at(t,200,before=m[0]-timedelta(days=85)) if m else None
    def liquidity(cutoff):
        a=s["WALCL"].at(cutoff,21)
        if not a:
            return None
        # All components must be available by cutoff and refer to the same Wednesday.
        obs=a[0]
        b=s["WDTGAL"].at(cutoff,21,before=obs)
        c=s["RRPONTSYD"].at(cutoff,21,before=obs)
        if b and c and b[0]==obs and c[0]==obs:
            return (a[1]-b[1])/1000-c[1]
        # Reverse repo has a conservative publication lag; try earlier Wednesdays.
        for weeks in (1,2):
            a2=s["WALCL"].at(cutoff,35,before=obs-timedelta(days=7*weeks))
            if not a2: continue
            b2=s["WDTGAL"].at(cutoff,35,before=a2[0])
            c2=s["RRPONTSYD"].at(cutoff,35,before=a2[0])
            if b2 and c2 and b2[0]==c2[0]==a2[0]:
                return (a2[1]-b2[1])/1000-c2[1]
        return None
    issuance=s["IssTotNtv"].by_observation
    last=t-timedelta(days=2)
    issuance90=[issuance.get(last-timedelta(days=i)) for i in range(90)]
    supply=daily("SplyCur")
    inflation=sum(issuance90)*365/90/supply if all(v is not None and v>=0 for v in issuance90) and supply and supply>0 else None
    # Event dates already elapsed at the origin; no realised future halving date.
    events=[date(2012,11,28),date(2016,7,9),date(2020,5,11),date(2024,4,20)]
    last_halving=max(d for d in events if d<t)
    mvrv=daily("CapMVRVCur")
    return {
        "us_m2":growth(val(m),val(old_m)),
        "fed_liquidity":difference(liquidity(t),liquidity(t-timedelta(days=91))),
        "usd":growth(daily("DTWEXBGS"),daily("DTWEXBGS",30)),
        "real_yields":difference(daily("DFII10"),daily("DFII10",30)),
        "nasdaq":growth(daily("NASDAQ100"),daily("NASDAQ100",30)),
        "vix":daily("VIXCLS"),"mvrv":math.log(mvrv) if mvrv and mvrv>0 else None,
        "issuance":inflation,"halving":(t-last_halving).days,
        "hash_rate":growth(daily("HashRate"),daily("HashRate",90)),
        "momentum":growth(daily("PriceUSD"),daily("PriceUSD",30))}

def pearson(x,y):
    if len(x)<3: return None
    try: return statistics.correlation(x,y)
    except statistics.StatisticsError: return None

def ranks(values):
    indexed=sorted(enumerate(values),key=lambda p:p[1])
    result=[0.0]*len(values)
    i=0
    while i<len(indexed):
        j=i+1
        while j<len(indexed) and indexed[j][1]==indexed[i][1]: j+=1
        rank=(i+j+1)/2
        for k in range(i,j): result[indexed[k][0]]=rank
        i=j
    return result

def rounded(v):
    return round(v,4) if v is not None and math.isfinite(v) else None

def summarize(pairs,h):
    if len(pairs)<30: return None
    x=[p[1] for p in pairs]; y=[p[2] for p in pairs]
    r=pearson(x,y)
    if r is None: return None
    # Separate forward-return windows by at least h days; not independent by guarantee.
    spaced=[]
    for p in pairs:
        if not spaced or (p[0]-spaced[-1][0]).days>=h: spaced.append(p)
    sr=pearson([p[1] for p in spaced],[p[2] for p in spaced])
    # Moving-block bootstrap over consecutive weekly origins; at least eight blocks.
    # Skip if origins are irregular, because the resampling unit would be ambiguous.
    block=max(4,math.ceil(h/7))
    ci=None
    if len(pairs)>=8*block and all((b[0]-a[0]).days==7 for a,b in zip(pairs,pairs[1:])):
        rng=random.Random(20261215+h)
        samples=[]
        for _ in range(300):
            idx=[]
            while len(idx)<len(x):
                j=rng.randrange(0,len(x)-block+1)
                idx.extend(range(j,j+block))
            idx=idx[:len(x)]
            br=pearson([x[i] for i in idx],[y[i] for i in idx])
            if br is not None: samples.append(br)
        if len(samples)>=250:
            samples.sort()
            ci=[rounded(samples[int(.025*(len(samples)-1))]),rounded(samples[int(.975*(len(samples)-1))])]
    return {"r":rounded(r),"spearman":rounded(pearson(ranks(x),ranks(y))),
            "n":len(pairs),"nonoverlap_n":len(spaced),"nonoverlap_r":rounded(sr),
            "ci":ci,"first":pairs[0][0].isoformat(),"last":pairs[-1][0].isoformat()}

def run(snapshot_path):
    with gzip.open(snapshot_path,"rb") as f: payload=f.read()
    snapshot=json.loads(payload)
    s=load(snapshot)
    price=s["PriceUSD"].by_observation
    # Freeze discovery sample; labels must mature by END, even for 730D.
    # Price timestamps are source date labels. No claim of exact trading-time alignment.
    origins=[]
    t=START+timedelta(days=(6-START.weekday())%7)
    while t<=END:
        origins.append((t,feature_values(s,t)))
        t+=timedelta(days=7)
    rows=[]
    for key,(label,quality,source) in FEATURES.items():
        cells={}
        for h in HORIZONS:
            pairs=[]
            for t,features in origins:
                end=t+timedelta(days=h)
                if end>END: continue
                x=features[key]
                y=growth(price.get(end),price.get(t))
                if x is not None and y is not None: pairs.append((t,x,y))
            cells[str(h)]=summarize(pairs,h)
        rows.append({"id":key,"label":label,"quality":quality,"source":source,"cells":cells})
    if not any(c for row in rows for c in row["cells"].values()):
        raise RuntimeError("No usable correlations")
    report={"schema_version":1,"status":"exploratory","as_of":snapshot["retrieved_at"],
            "data_sha256":hashlib.sha256(payload).hexdigest(),"sample_start":START.isoformat(),
            "label_cutoff":END.isoformat(),"holdout_start":"2024-01-01","target":"Coin Metrics PriceUSD forward log return",
            "horizons":list(HORIZONS),"rows":rows}
    OUT.parent.mkdir(parents=True,exist_ok=True)
    tmp=OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    tmp.replace(OUT)
    for row in rows:
        print(row["id"]," ".join(f"{h}D:{c['r']:+.3f} (n={c['n']})" if c else f"{h}D: unavailable" for h,c in row["cells"].items()))

def self_test():
    s=Series([{"date":"2020-01-01","realtime_start":"2020-02-05","value":"5"}],"value","date",0,True)
    assert s.at(date(2020,2,5),100) is None
    assert val(s.at(date(2020,2,6),100))==5
    s=Series([{"date":"2020-01-01","value":"2"}],"value","date",7)
    assert s.at(date(2020,1,7),18) is None
    assert val(s.at(date(2020,1,8),18))==2
    assert ranks([2,1,2])==[2.5,1,2.5]
    pairs=[(date(2015,1,4)+timedelta(days=7*i),i,2*i) for i in range(50)]
    result=summarize(pairs,30)
    assert result["r"]==1 and result["nonoverlap_n"]==10 and result["spearman"]==1
    assert summarize(pairs[:5],7) is None
    assert growth(0,2) is None and growth(2,2)==0
    print("Correlation self-tests passed")

if __name__=="__main__":
    if "--self-test" in sys.argv: self_test()
    else:
        paths=sorted(Path("research-data").glob("*.json.gz"))
        if not paths: raise SystemExit("No local snapshot; run collect.py --store first")
        run(paths[-1])
