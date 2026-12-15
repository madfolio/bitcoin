"""Descriptive four-economy money supply composite; no predictive claims."""
import gzip
import json
import math
import statistics
import sys
from datetime import date,timedelta
from pathlib import Path
from market import series

OUT=Path("docs/data/liquidity.json")
REGIONS={
 "us":("United States","FRED","M2NS",1e9,"USD",None),
 "euro":("Euro area","ECB","Euro area M2 NSA",1e6,"EUR","DEXUSEU"),
 "china":("China","PBoC via pbocscraper","China M2 NSA",1e8,"CNY","DEXCHUS"),
 "japan":("Japan","Bank of Japan","Japan M2 NSA",1e8,"JPY","DEXJPUS"),
}

def month(d):return d.replace(day=1)
def next_month(d):return date(d.year+(d.month==12),d.month%12+1,1)
def previous_year(d):return d.replace(year=d.year-1)
def fx_months(rows,today,invert):
    buckets={}
    for d,v in rows.items():
        if v>0 and month(d)<month(today):
            buckets.setdefault(month(d),[]).append((d,1/v if invert else v))
    result={}
    for m,obs in buckets.items():
        days=[d for d,v in obs]
        if len(obs)>=15 and min(days).day<=7 and (next_month(m)-max(days)).days<=7:
            result[m]=statistics.mean(v for d,v in obs)
    return result

def build(snap):
    today=date.fromisoformat(snap["retrieved_at"][:10])
    amounts={};rates={}
    for key,(label,source,identifier,scale,currency,fx) in REGIONS.items():
        records=[r for ds in snap["datasets"] if ds["source"]==source and ds.get("series")==identifier for r in ds["rows"]]
        # Fixed units confirmed against the series documentation; reject conflicting supplied metadata.
        if key=="euro" and any(str(r.get("unit_mult")) not in {"6","None",""} or str(r.get("unit")) not in {"EUR","None",""} for r in records):
            raise RuntimeError("ECB unit metadata differs from expected EUR millions")
        if key=="china" and any(r.get("unit")!="100 million yuan" for r in records):
            raise RuntimeError("China M2 unit mismatch")
        a=series(snap,source,identifier,"value","date",today)
        amounts[key]={d:v*scale for d,v in a.items() if d.day==1 and d<month(today) and v>0}
        if fx:
            rates[key]=fx_months(series(snap,"FRED",fx,"value","date",today),today,key!="euro")
        else:rates[key]={d:1.0 for d in amounts[key]}
    common=set.intersection(*(set(amounts[k])&set(rates[k]) for k in REGIONS))
    history=[]
    for m in sorted(common):
        prev=previous_year(m)
        total=sum(amounts[k][m]*rates[k][m] for k in REGIONS)
        if not 1e12<total<1e15:raise RuntimeError("Composite scale outside plausibility range")
        row={"month":str(m),"usd_trillion":round(total/1e12,4),"usd_yoy":None,"constant_fx_yoy":None,"regions":[]}
        if prev in common:
            prior=sum(amounts[k][prev]*rates[k][prev] for k in REGIONS)
            fixed=sum(amounts[k][m]*rates[k][prev] for k in REGIONS)
            row["usd_yoy"]=round(100*(total/prior-1),4)
            row["constant_fx_yoy"]=round(100*(fixed/prior-1),4)
            for k,(label,source,identifier,scale,currency,fx) in REGIONS.items():
                v=amounts[k][m];old=amounts[k][prev]
                row["regions"].append({"id":k,"label":label,"currency":currency,"usd_trillion":round(v*rates[k][m]/1e12,4),
                    "local_yoy":round(100*(v/old-1),4),"constant_fx_contribution_pp":round(100*(v-old)*rates[k][prev]/prior,4)})
        history.append(row)
    if not history or not history[-1]["regions"]:raise RuntimeError("No complete comparable annual observation")
    latest=history[-1]
    return {"schema_version":1,"status":"descriptive","retrieved_at":snap["retrieved_at"],"month":latest["month"],
        "latest":latest,"history":[{k:v for k,v in r.items() if k!="regions"} for r in history],
        "coverage":{k:{"latest_month":str(max(a)) if a else None} for k,a in amounts.items()},
        "method":"NSA M2; same calendar month; monthly mean USD per local currency; constant-FX growth uses prior-year same-month exchange rates. Latest revisions, not publication-date aligned.",
        "warning":"China via third-party mirror; preliminary composite. Mixed stock definitions, not global liquidity in full. Not backtest-ready."}

def self_test():
    ds=[]
    for k,(label,source,identifier,scale,currency,fx) in REGIONS.items():
        rows=[{"date":"2024-01-01","value":str(1e12/scale)},{"date":"2025-01-01","value":str(1.1e12/scale)}]
        if k=="china":
            for r in rows:r["unit"]="100 million yuan"
        ds.append({"source":source,"series":identifier,"rows":rows})
        if fx:
            rr=[]
            for y in (2024,2025):
                for day in range(1,29):rr.append({"date":f"{y}-01-{day:02}","value":"1"})
            ds.append({"source":"FRED","series":fx,"rows":rr})
    r=build({"retrieved_at":"2025-02-15T00:00:00Z","datasets":ds})
    assert r["latest"]["usd_trillion"]==4.4 and r["latest"]["constant_fx_yoy"]==10
    assert abs(sum(i["constant_fx_contribution_pp"] for i in r["latest"]["regions"])-10)<.001
    assert r["history"][0]["usd_yoy"] is None
    print("Liquidity self-tests passed")

def run():
    paths=sorted(Path("research-data").glob("*.json.gz"))
    if not paths:raise SystemExit("No local snapshot")
    with gzip.open(paths[-1],"rt",encoding="utf-8") as f:snap=json.load(f)
    report=build(snap)
    OUT.parent.mkdir(parents=True,exist_ok=True)
    tmp=OUT.with_suffix(".tmp");tmp.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8");tmp.replace(OUT)
    r=report["latest"];print("Liquidity",r["month"],"USD trillion",r["usd_trillion"],"USD YoY",r["usd_yoy"],"Constant FX YoY",r["constant_fx_yoy"])

if __name__=="__main__":
    if "--self-test" in sys.argv:self_test()
    else:run()
