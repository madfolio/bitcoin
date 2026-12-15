"""Public BTC perpetual positioning snapshots. No accounts, keys or trading."""
import json
import math
import statistics
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta,timezone,date
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError
from forecast import write

ROOT=Path("docs/data")
OUT=ROOT/"derivatives.json"
ARCH=ROOT/"derivatives-archive"
B="https://fapi.binance.com"
Y="https://api.bybit.com"
H="https://api.hyperliquid.xyz/info"

def request(url,params=None,post=None):
    if params:url+="?"+urlencode(params)
    req=Request(url,data=json.dumps(post).encode() if post else None,headers={"User-Agent":"bitcoin-intelligence/1","Content-Type":"application/json"})
    with urlopen(req,timeout=12) as res:return json.load(res)

def num(v):
    x=float(v)
    if not math.isfinite(x):raise ValueError("Nonfinite observation")
    return x

def latest(rows,field,now,age=2*86400000):
    valid=[r for r in rows if 0<=now-int(r[field])<=age]
    if not valid:raise ValueError("No fresh observation")
    return max(valid,key=lambda r:int(r[field]))

def ratio(row,long,short,ts,now):
    a,b=num(row[long]),num(row[short])
    if not(0<=a<=1 and 0<=b<=1 and abs(a+b-1)<.005):raise ValueError("Invalid share pair")
    return {"long_pct":round(100*a,4),"short_pct":round(100*b,4),"ratio":round(a/b,4) if b else None,"timestamp":int(row[ts])}

def funding(rows,tfield,rfield,now):
    # Sum actual settled payments in trailing 24 hours, not predicted rates.
    vals={int(r[tfield]):num(r[rfield]) for r in rows if now-86400000<int(r[tfield])<=now}
    if not vals:raise ValueError("No recent settlements")
    times=sorted(vals)
    # Require regular coverage across the window, rather than annualising a partial series.
    if len(times)<2:
        raise ValueError("Insufficient settlements to establish cadence")
    step=statistics.median(b-a for a,b in zip(times,times[1:]))
    if step<=0 or times[0]-(now-86400000)>step*1.1 or now-times[-1]>step*1.1 or any(b-a>step*1.1 for a,b in zip(times,times[1:])):
        raise ValueError("Incomplete funding window")
    return {"pct_24h":round(100*sum(vals.values()),6),"settlements":len(times),"last_timestamp":times[-1]}

def bybit(path,**params):
    r=request(Y+"/v5/market/"+path,{"category":"linear","symbol":"BTCUSDT",**params})
    if r["retCode"]!=0:raise RuntimeError("Bybit API error "+str(r["retCode"]))
    return r["result"]["list"]

def binance_ratio(path,fields,now):
    r=latest(request(B+"/futures/data/"+path,{"symbol":"BTCUSDT","period":"1h","limit":3}),"timestamp",now,3*3600000)
    return ratio(r,*fields,"timestamp",now)

def binance_oi(now):
    r=request(B+"/fapi/v1/openInterest",{"symbol":"BTCUSDT"})
    mark=request(B+"/fapi/v1/premiumIndex",{"symbol":"BTCUSDT"})
    return {"btc":num(r["openInterest"]),"quote_notional":num(r["openInterest"])*num(mark["markPrice"]),"quote":"USDT","timestamp":int(r["time"])}

def bybit_oi(now):
    r=bybit("tickers")[0]
    return {"btc":num(r["openInterest"]),"quote_notional":num(r["openInterestValue"]),"quote":"USDT","timestamp":now}

def hyper_oi(now):
    meta,ctx=request(H,post={"type":"metaAndAssetCtxs"})
    i=next(i for i,r in enumerate(meta["universe"]) if r["name"]=="BTC")
    r=ctx[i]
    return {"btc":num(r["openInterest"]),"quote_notional":num(r["openInterest"])*num(r["markPx"]),"quote":"USD (USDC collateral)","timestamp":now}

def collect(now):
    jobs={
      ("Binance","accounts"):lambda:binance_ratio("globalLongShortAccountRatio",("longAccount","shortAccount"),now),
      ("Binance","top_positions"):lambda:binance_ratio("topLongShortPositionRatio",("longAccount","shortAccount"),now),
      ("Binance","funding"):lambda:funding(request(B+"/fapi/v1/fundingRate",{"symbol":"BTCUSDT","startTime":now-86400000,"endTime":now,"limit":100}),"fundingTime","fundingRate",now),
      ("Binance","oi"):lambda:binance_oi(now),
      ("Bybit","accounts"):lambda:ratio(latest(bybit("account-ratio",period="1h",limit=3),"timestamp",now,3*3600000),"buyRatio","sellRatio","timestamp",now),
      ("Bybit","funding"):lambda:funding(bybit("funding/history",startTime=now-86400000,endTime=now,limit=100),"fundingRateTimestamp","fundingRate",now),
      ("Bybit","oi"):lambda:bybit_oi(now),
      ("Hyperliquid","funding"):lambda:funding(request(H,post={"type":"fundingHistory","coin":"BTC","startTime":now-86400000,"endTime":now}),"time","fundingRate",now),
      ("Hyperliquid","oi"):lambda:hyper_oi(now)
    }
    rows={k:{"exchange":k,"errors":{}} for k in ("Binance","Bybit","Hyperliquid")}
    def safe(fn):
        try:return fn(),None
        except HTTPError as e:return None,"HTTP "+str(e.code)
        except Exception as e:return None,type(e).__name__
    with ThreadPoolExecutor(max_workers=9) as pool:
        futures={k:pool.submit(safe,fn) for k,fn in jobs.items()}
        for (ex,key),f in futures.items():
            value,error=f.result()
            rows[ex][key]=value
            if error:rows[ex]["errors"][key]=error
    # Binance top position endpoint uses longAccount/shortAccount in the USD-M response.
    for r in rows.values():
        o=r.get("oi")
        if o and (o["btc"]<0 or o["quote_notional"]<0 or abs(now-o["timestamp"])>3600000):
            r["oi"]=None;r["errors"]["oi"]="Invalid or stale observation"
    return list(rows.values())

def enrich(rows,history,day,market):
    prior=next((b for b in history if b["day"]==str(day-timedelta(days=7))),None)
    for r in rows:
        oi=r.get("oi")
        old=next((x.get("oi") for x in prior["exchanges"] if x["exchange"]==r["exchange"]),None) if prior else None
        r["oi_7d_pct"]=100*(oi["btc"]/old["btc"]-1) if oi and old and old["btc"]>0 else None
        supply=next((v for v in market.get("indicators",[]) if v.get("series")=="SplyCur" and v.get("date")==market.get("price_date")),None)
        r["oi_supply_pct"]=100*oi["btc"]/(1e6*supply["value"]) if oi and supply and supply.get("value") and supply["value"]>0 else None
        a=r.get("accounts");f=r.get("funding");g=r["oi_7d_pct"]
        # Provisional crowding flag: never imply liquidation probability or leverage multiple.
        r["crowding"]="Unavailable"
        if a and f:
            r["crowding"]="Long tilt" if a["long_pct"]>=55 and f["pct_24h"]>0 else "Short tilt" if a["short_pct"]>=55 and f["pct_24h"]<0 else "Mixed"
            if r["crowding"] in ("Long tilt","Short tilt") and g is not None and g>0:r["crowding"]+=" · rising OI"
    return rows

def research(history,prices):
    # Prospective collection only: matched archive-day records and exact matured targets.
    result=[]
    for ex in ("Binance","Bybit","Hyperliquid"):
        for key in ("long_pct","funding_24h","oi_7d_pct"):
            for h in (7,30):
                pairs=[]
                for b in history:
                    # Snapshot may occur intraday; use next day's reference price as origin.
                    d=date.fromisoformat(b["day"])+timedelta(days=1)
                    r=next((r for r in b["exchanges"] if r["exchange"]==ex),{})
                    v=(r.get("accounts") or {}).get("long_pct") if key=="long_pct" else (r.get("funding") or {}).get("pct_24h") if key=="funding_24h" else r.get("oi_7d_pct")
                    if v is not None and prices.get(d,0)>0 and prices.get(d+timedelta(days=h),0)>0:
                        pairs.append((v,math.log(prices[d+timedelta(days=h)]/prices[d])))
                corr=None
                if len(pairs)>=30:
                    try:corr=statistics.correlation(*zip(*pairs))
                    except statistics.StatisticsError:pass
                result.append({"exchange":ex,"indicator":key,"horizon_days":h,"n":len(pairs),"r":corr})
    return result

def run():
    now=datetime.now(timezone.utc);ms=int(now.timestamp()*1000);day=now.date()
    market=json.loads((ROOT/"market.json").read_text())
    history=[json.loads(p.read_text()) for p in sorted(ARCH.glob("*.json"))]
    rows=enrich(collect(ms),history,day,market)
    batch={"schema_version":1,"day":str(day),"retrieved_at":now.isoformat(),"exchanges":rows}
    # First successful daily observation retained; failed-only days never masquerade as data.
    if any(r.get(k) is not None for r in rows for k in ("accounts","top_positions","funding","oi")):
        write(ARCH/(str(day)+".json"),batch,True)
    history=[json.loads(p.read_text()) for p in sorted(ARCH.glob("*.json"))]
    prices={date.fromisoformat(r["date"]):r["usd"] for r in market["daily"]}
    # Current report can be newer than daily archived observation; archive remains immutable.
    report={**batch,"status":"descriptive","archive_days":len(history),"history":history[-90:],"correlations":research(history,prices),"warning":"Selected BTC perpetual venues only. Account counts are not notional exposure; open interest is matched long/short contracts, not leverage. Funding is trailing settled payments; USDT notional is not exact USD. No liquidation map or average side leverage inferred."}
    write(OUT,report)
    print("Derivatives source coverage:",[(r["exchange"],r["errors"]) for r in rows])

def self_test():
    now=86400000
    r=ratio({"a":".6","b":".4","t":now},"a","b","t",now)
    assert r["long_pct"]==60 and r["ratio"]==1.5
    rows=[{"t":i*28800000,"r":".0001"} for i in (1,2,3)]
    assert funding(rows,"t","r",now)["pct_24h"]==.03
    assert len(research([],{}))==18
    print("Derivatives self-tests passed")

if __name__=="__main__":
    if "--self-test" in sys.argv:self_test()
    else:run()
