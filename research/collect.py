"""Daily data coverage audit. Research only; never publish source observations."""
import csv
import io
import json
import math
import os
import re
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

START = "2015-01-01"
FRED = {"M2SL":"monthly","WALCL":"weekly","WDTGAL":"weekly",
        "RRPONTSYD":"business daily","DTWEXBGS":"business daily",
        "DFII10":"business daily","NASDAQ100":"business daily","VIXCLS":"business daily"}
BTC = ["PriceUSD","ReferenceRateUSD","CapMVRVCur","SplyCur","IssTotNtv","HashRate","BlkCnt"]
BTC_URL = "https://raw.githubusercontent.com/coinmetrics/data/master/csv/btc.csv"
FRED_URL = "https://api.stlouisfed.org/fred/series/observations"
OUT = Path("docs/data/coverage.json")

def fetch(url, params=None):
    if params:
        url += "?" + urlencode(params)
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers={"User-Agent":"bitcoin-intelligence/0.1"}), timeout=60) as response:
                return response.read()
        except HTTPError as exc:
            if exc.code not in (429,500,502,503,504) or attempt == 2:
                # Do not publish arbitrary provider error bodies: they may contain credentials.
                reason = f"HTTP {exc.code}"
                if exc.code == 400 and url.startswith(FRED_URL):
                    try:
                        msg = json.loads(exc.read()).get("error_message", "").lower()
                        if "api_key" in msg or "api key" in msg:
                            reason = "HTTP 400: FRED rejected API key"
                        else:
                            reason = "HTTP 400: FRED rejected request parameters"
                    except (ValueError, AttributeError, TypeError):
                        pass
                raise RuntimeError(reason) from None
        except (URLError, TimeoutError):
            if attempt == 2:
                raise RuntimeError("Network request failed") from None
        time.sleep(2 ** attempt)
    raise RuntimeError("Request failed")

def number(value):
    try:
        n = float(value)
        return n if math.isfinite(n) else None
    except (ValueError, TypeError):
        return None

def day(value):
    return date.fromisoformat(value[:10])

def coverage(rows, frequency, today):
    seen = {}
    duplicates = 0
    for stamp, value in rows:
        d = day(stamp)
        if d >= today:  # exclude incomplete current UTC day
            continue
        if d in seen:
            duplicates += 1
        seen[d] = number(value)
    valid = sorted(d for d,v in seen.items() if v is not None)
    last = valid[-1] if valid else None
    age = (today-last).days if last else None
    limit = {"daily":4,"business daily":7,"weekly":16,"monthly":65}[frequency]
    status = "empty" if not valid else "review" if duplicates else "stale" if age > limit else "collected"
    return {"status":status,"first":str(valid[0]) if valid else None,
            "last":str(last) if last else None,"observations":len(valid),
            "missing_rows":sum(v is None for v in seen.values()),"duplicates":duplicates,
            "calendar_gaps":(last-valid[0]).days+1-len(valid) if valid and frequency=="daily" else None,
            "age_days":age,"frequency":frequency}

def unavailable(provider, series, frequency, reason):
    return {"source":provider,"series":series,"frequency":frequency,"status":"unavailable","reason":reason}

def fred_observations(series,key,today,initial=False):
    params={"series_id":series,"api_key":key,"file_type":"json",
            "observation_start":START,"observation_end":today.isoformat(),"limit":100000}
    if initial:
        params.update(realtime_start="1776-07-04",realtime_end=today.isoformat(),output_type=4)
    rows=[]
    while True:
        response=json.loads(fetch(FRED_URL,{**params,"offset":len(rows)}))
        page=response["observations"]
        rows.extend(page)
        if len(rows)>=int(response["count"]):
            return rows
        if not page:
            raise RuntimeError("Incomplete response")

def vintage_summary(rows,today):
    dated=[]
    for r in rows:
        if number(r["value"]) is None:
            continue
        observed=day(r["date"])
        vintage=day(r["realtime_start"])
        if observed <= vintage < today:
            dated.append((observed,vintage))
    return {"initial_release_observations":len({o for o,v in dated}),
            "first_vintage":str(min(v for o,v in dated)) if dated else None,
            "last_vintage":str(max(v for o,v in dated)) if dated else None,
            "availability":"initial-release dates only; full revision reconstruction pending"}

def run():
    now=datetime.now(timezone.utc)
    today=now.date()
    key=os.getenv("FRED_API_KEY", "").strip()
    results=[]
    try:
        reader=csv.DictReader(io.StringIO(fetch(BTC_URL).decode("utf-8-sig")))
        fields=reader.fieldnames or []
        rows=list(reader)
        for series in BTC:
            if series not in fields:
                results.append(unavailable("Coin Metrics",series,"daily","Column not supplied"))
                continue
            result=coverage(((r["time"],r[series]) for r in rows),"daily",today)
            results.append({"source":"Coin Metrics","series":series,**result,
                            "availability":"retrospective archive; original release timing not verified"})
    except Exception as exc:
        reason=str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__
        results.extend(unavailable("Coin Metrics",s,"daily",reason) for s in BTC)
    for series,freq in FRED.items():
        if not key:
            results.append(unavailable("FRED",series,freq,"FRED_API_KEY missing"))
            continue
        if not re.fullmatch(r"[a-z0-9]{32}",key):
            results.append(unavailable("FRED",series,freq,"FRED_API_KEY must be 32 lowercase alphanumeric characters"))
            continue
        try:
            rows=fred_observations(series,key,today)
            result=coverage(((r["date"],r["value"]) for r in rows),freq,today)
            entry={"source":"FRED","series":series,**result,
                   "availability":"current revision only; not backtest-ready"}
            if series in {"M2SL","WALCL"}:
                try:
                    entry.update(vintage_summary(fred_observations(series,key,today,True),today))
                except Exception:
                    entry["vintage_audit"]="Initial-release request failed"
            results.append(entry)
        except Exception as exc:
            reason=str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__
            results.append(unavailable("FRED",series,freq,reason))
    report={"schema_version":1,"checked_at":now.isoformat(),"fred_start":START,
            "status":"coverage audit only","series":results}
    OUT.parent.mkdir(parents=True,exist_ok=True)
    tmp=OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    tmp.replace(OUT)
    for r in results:
        print(r["source"],r["series"],r["status"],r.get("observations",0))
    # Per-source failures remain visible in report; CI fails after publishing if none collected.
    return 0

def self_test():
    today=date(2026,1,5)
    r=coverage([("2026-01-01","1"),("2026-01-02","."),("2026-01-03","3"),
                ("2026-01-05","4")],"daily",today)
    assert r["observations"]==2 and r["calendar_gaps"]==1 and r["missing_rows"]==1
    assert r["last"]=="2026-01-03"
    assert coverage([("2026-01-03","1"),("2026-01-03","2")],"daily",today)["status"]=="review"
    assert number("nan") is None and number(".") is None
    assert coverage([],"monthly",today)["status"]=="empty"
    v=vintage_summary([{"date":"2025-12-01","realtime_start":"2026-01-02","value":"4"}],today)
    assert v["initial_release_observations"]==1
    print("Coverage self-tests passed")

if __name__=="__main__":
    if "--self-test" in sys.argv:
        self_test()
    else:
        sys.exit(run())
