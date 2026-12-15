"use strict";
const horizons=[7,30,90,180,365,730];
const groups={"global_m2":"Global M2","fed_liquidity":"Fed liquidity","usd":"US dollar strength","real_yields":"US real yields","nasdaq":"Nasdaq momentum","vix":"Volatility / VIX","stablecoins":"Stablecoin supply","etf_flows":"Spot ETF flows","halving":"Halving and issuance","miners":"Miner economics","mvrv":"MVRV / realised value","holders":"Long-term holder supply","carry":"Futures carry","funding":"Funding / open interest","liquidations":"Liquidation exposure","sentiment":"Sentiment / momentum"};
const byId=id=>document.getElementById(id);
async function fetchReport(name){
 const local="data/"+name+".json";
 const raw="https://raw.githubusercontent.com/madfolio/bitcoin/main/docs/data/"+name+".json";
 const paths=location.hostname==="madfolio.github.io"?[raw,local]:[local];
 const stamp=Math.floor(Date.now()/300000);
 const attempts=await Promise.allSettled(paths.map(async path=>{
   const controller=new AbortController();
   const timer=setTimeout(()=>controller.abort(),8000);
   try{
     const response=await fetch(path+"?v="+stamp,{cache:"no-store",signal:controller.signal});
     if(!response.ok)throw Error("HTTP "+response.status);
     const data=await response.json();
     if(data?.schema_version!==1)throw Error("Invalid schema");
     return data;
   }finally{clearTimeout(timer);}
 }));
 const available=attempts.filter(x=>x.status==="fulfilled").map(x=>x.value);
 const embedded=byId("initial-"+name);
 if(embedded){try{const d=JSON.parse(embedded.textContent);if(d?.schema_version===1)available.push(d);}catch(err){console.warn("Invalid embedded snapshot",name);}}
 if(!available.length)throw Error("No available "+name+" snapshot");
 const time=d=>Date.parse(d.retrieved_at??d.checked_at??d.as_of??"")||0;
 return available.sort((a,b)=>time(b)-time(a))[0];
}

// Reuse the same report promise throughout one dashboard load, so the outlook
// and detailed panels read the same snapshot.
const reportCache=new Map();
function loadReport(name){if(!reportCache.has(name))reportCache.set(name,fetchReport(name));return reportCache.get(name);}

const finite=v=>typeof v==="number"&&Number.isFinite(v);
const usd=v=>finite(v)&&v>0?new Intl.NumberFormat("en-US",{style:"currency",currency:"USD",maximumFractionDigits:0}).format(v):"—";
const pct=v=>finite(v)&&v>=0&&v<=1?(100*v).toFixed(1)+"%":"—";
const num=v=>finite(v)?v.toFixed(2):"—";
function cell(row,tag,value,cls){const el=document.createElement(tag);el.textContent=value;if(tag==="th")el.scope="row";if(cls)el.className=cls;row.append(el);return el}
function head(id){const row=byId(id);for(const h of horizons){const el=cell(row,"th",h+"D");el.scope="col"}}
function heat(id,data,correlation){const body=byId(id);body.replaceChildren();for(const [key,name] of Object.entries(groups)){const row=document.createElement("tr");cell(row,"th",name);for(const h of horizons){const value=data?.[key]?.[h];const v=correlation?value?.r:value;const ok=finite(v)&&(!correlation||Math.abs(v)<=1);const cls=!ok?"missing":v>0?"positive":v<0?"negative":"neutral";const text=ok?(v>0?"+":"")+v.toFixed(2)+(correlation?"":" pp"):"—";const el=cell(row,"td",text,cls);if(correlation&&ok){el.title="Observations: "+(value.n??"unknown")+(Array.isArray(value.ci)?" | CI: "+value.ci.join(" to "):"");}if(ok){const strength=Math.min(1,Math.abs(v)/(correlation?1:10));if(v!==0)el.style.backgroundColor=v>0?"rgba(35,148,107,"+(0.18+strength*0.60)+")":"rgba(200,67,87,"+(0.18+strength*0.60)+")";}}body.append(row)}}
function validForecast(f){if(!f||!["validated","baseline"].includes(f.status))return false;const q=[f.q05,f.q25,f.q50,f.q75,f.q95];return q.every((v,i)=>finite(v)&&v>0&&(i===0||v>=q[i-1]));}
function chart(spot,forecasts){const root=byId("chart");const points=horizons.filter(h=>validForecast(forecasts?.[h])).map(h=>({h,...forecasts[h]}));if(!finite(spot)||spot<=0||points.length===0)return;const ns="http://www.w3.org/2000/svg";const el=(tag,attrs,text)=>{const e=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,String(v));if(text!==undefined)e.textContent=text;return e};const svg=el("svg",{viewBox:"0 0 720 280",role:"img","aria-label":"Forecast median with marginal 50 and 90 percent predictive intervals"});const all=[spot,...points.flatMap(p=>[p.q05,p.q95])];const lo=Math.min(...all)*.9,hi=Math.max(...all)*1.1;const x=h=>85+h/730*600,y=v=>240-(v-lo)/(hi-lo)*215;for(let i=0;i<=4;i++){const p=lo+(hi-lo)*i/4;svg.append(el("line",{x1:85,x2:685,y1:y(p),y2:y(p),stroke:"#344454"}),el("text",{x:77,y:y(p)+4,"text-anchor":"end",fill:"#a3b2c2","font-size":11},usd(p)));}svg.append(el("circle",{cx:x(0),cy:y(spot),r:4,fill:"#f5ae55"}));const series=[{h:0,q05:spot,q25:spot,q50:spot,q75:spot,q95:spot},...points];for(const [a,b,opacity] of [["q05","q95",.15],["q25","q75",.28]]){const path=series.map(p=>x(p.h)+","+y(p[a])).concat([...series].reverse().map(p=>x(p.h)+","+y(p[b]))).join(" ");svg.append(el("polygon",{points:path,fill:"#7b9ac2",opacity}));}svg.append(el("polyline",{points:series.map(p=>x(p.h)+","+y(p.q50)).join(" "),fill:"none",stroke:"#f5ae55","stroke-width":2.5,"stroke-dasharray":"6 3"}));for(const p of points){svg.append(el("circle",{cx:x(p.h),cy:y(p.q50),r:4,fill:"#f5ae55"}));}for(const h of [0,90,180,365,730])svg.append(el("text",{x:x(h),y:260,"text-anchor":"middle",fill:"#a3b2c2","font-size":11},h===0?"As of":h+"D"));root.replaceChildren(svg);const note=document.createElement("span");note.className="note";note.textContent="Median (amber); 50% and 90% intervals (shading). Interpolation is visual only.";root.append(note);}
function render(snapshot){const ready=snapshot?.schema_version===1&&snapshot?.status==="published"&&typeof snapshot?.as_of==="string"&&Number.isFinite(Date.parse(snapshot.as_of));const s=ready?snapshot:{};const f=s.forecasts??{},v=s.validation??{};heat("signal-body",s.signals,false);const fb=byId("forecast-body"),vb=byId("validation-body");fb.replaceChildren();vb.replaceChildren();for(const h of horizons){const row=document.createElement("tr"),p=f[h];cell(row,"th",h+" days"+(validForecast(p)&&p.status==="baseline"?" (baseline)":""));for(const key of ["q05","q25","q50","q75","q95"])cell(row,"td",validForecast(p)?usd(p[key]):"—");cell(row,"td",validForecast(p)?pct(p.p_up):"—");fb.append(row);const vr=document.createElement("tr");cell(vr,"th",h+"D");cell(vr,"td",num(v[h]?.r2));cell(vr,"td",pct(v[h]?.coverage90));cell(vr,"td",Number.isInteger(v[h]?.n)&&v[h].n>0?String(v[h].n):"—");vb.append(vr);}if(!ready)return;byId("status").textContent="Published research snapshot · "+s.as_of+" · check timestamp before use";byId("spot").textContent=usd(s.spot_usd);byId("asof").textContent=s.as_of;byId("model").textContent=typeof s.model_version==="string"?s.model_version:"Model version unavailable";if(validForecast(f[90])){byId("median90").textContent=usd(f[90].q50);byId("prob90").textContent=pct(f[90].p_up);}byId("skill90").textContent=num(v[90]?.r2);if(Number.isInteger(s.cycle?.block_height)&&s.cycle.block_height>=0){const height=s.cycle.block_height;const progress=(height%210000)/210000;byId("cycle-live").textContent="As-of block "+height.toLocaleString("en-US")+" · "+(progress*100).toFixed(1)+"% through subsidy cycle.";}chart(s.spot_usd,f);}
head("signal-head");head("corr-head");
const validationBody=byId("validation-body");if(validationBody){const row=document.createElement("tr"),td=cell(row,"td","Independent validation pending; see prospective scorecard.");td.colSpan=4;validationBody.append(row);}

function renderCoverage(report){
 if(report?.schema_version!==1||!Array.isArray(report.series))throw Error("Invalid coverage report");
 if(!report.checked_at)return;
 const stamp=Date.parse(report.checked_at);
 if(!Number.isFinite(stamp))throw Error("Invalid report timestamp");
 const age=(Date.now()-stamp)/86400000;
 byId("coverage-time").textContent="Checked "+report.checked_at+(age>2?" · stale report":"");
 const body=byId("coverage-body");body.replaceChildren();
 for(const r of report.series){
   const row=document.createElement("tr");
   cell(row,"th",String(r.source)+" / "+String(r.series));
   cell(row,"td",String(r.frequency??"—"));
   cell(row,"td",String(r.first??"—"));
   cell(row,"td",String(r.last??"—"));
   cell(row,"td",Number.isInteger(r.observations)?r.observations.toLocaleString("en-US"):"—");
   const state=cell(row,"td",String(r.status??"unknown"),r.status==="collected"?"positive":r.status==="unavailable"||r.status==="stale"?"negative":"missing");
   state.title=[r.reason,r.duplicates!==undefined?"Duplicates: "+r.duplicates:null,r.missing_rows!==undefined?"Missing rows: "+r.missing_rows:null,r.calendar_gaps!==null&&r.calendar_gaps!==undefined?"Calendar gaps: "+r.calendar_gaps:null].filter(Boolean).join(" | ");
   cell(row,"td",r.initial_release_observations!==undefined?r.initial_release_observations+" initial releases":r.vintage_audit??r.availability??"Not audited");
   body.append(row);
 }
 if(!report.series.length){const row=document.createElement("tr");const td=cell(row,"td","No source coverage yet.");td.colSpan=7;body.append(row);}
}
// Actions token commits do not trigger branch-based Pages builds; read the current public metadata directly.
const coverageURL=location.hostname==="madfolio.github.io"?"https://raw.githubusercontent.com/madfolio/bitcoin/main/docs/data/coverage.json":"data/coverage.json";
loadReport("coverage").then(renderCoverage).catch(()=>{byId("coverage-time").textContent="Coverage report unavailable";});

let researchReport=null;
function renderResearch(){
 if(!researchReport)return;
 const metric=byId("corr-metric").value;
 const body=byId("corr-body");body.replaceChildren();
 for(const item of researchReport.rows){
   const row=document.createElement("tr");
   const label=cell(row,"th",item.label);
   label.title=item.source+" | "+item.quality;
   const sub=document.createElement("small");sub.style.display="block";sub.style.color="var(--muted)";sub.textContent=item.quality;label.append(sub);
   for(const h of horizons){
     const c=item.cells?.[h];const v=c?.[metric];
     const ok=finite(v)&&Math.abs(v)<=1;
     const td=cell(row,"td",ok?(v>0?"+":"")+v.toFixed(2):"—",!ok?"missing":v>0?"positive":v<0?"negative":"neutral");
     if(ok){
       const strength=Math.min(1,Math.abs(v));
       if(v!==0)td.style.backgroundColor=v>0?"rgba(35,148,107,"+(0.18+strength*0.60)+")":"rgba(200,67,87,"+(0.18+strength*0.60)+")";
       td.tabIndex=0;
       const note=[c.first+" to "+c.last,"Weekly observations: "+c.n,"Non-overlapping windows: "+c.nonoverlap_n,"Pearson 95% block interval: "+(Array.isArray(c.ci)?c.ci.join(" to "):"unavailable"),"Exploratory, not validated"].join(" | ");
       td.title=note;td.setAttribute("aria-label",td.textContent+" | "+note);
       const count=document.createElement("small");count.style.display="block";count.style.opacity=".8";count.textContent="n="+(metric==="nonoverlap_r"?c.nonoverlap_n:c.n);td.append(count);
     }
   }
   body.append(row);
 }
}
const researchURL=location.hostname==="madfolio.github.io"?"https://raw.githubusercontent.com/madfolio/bitcoin/main/docs/data/correlations.json":"data/correlations.json";
byId("corr-metric").addEventListener("change",renderResearch);
loadReport("correlations").then(r=>{
 if(r.schema_version!==1||r.status!=="exploratory"||!Array.isArray(r.rows))throw Error("Invalid report");
 researchReport=r;
 byId("correlation-time").textContent="Calculated "+r.as_of+" · target: "+r.target+" · discovery labels through "+r.label_cutoff;
 renderResearch();
}).catch(()=>{byId("correlation-time").textContent="Historical correlation report unavailable. No predictions are shown.";});

let robustReport=null;
function robustCell(row,v,detail){
 const ok=finite(v)&&Math.abs(v)<=1;
 const el=cell(row,"td",ok?(v>0?"+":"")+v.toFixed(2):"—",!ok?"missing":v>0?"positive":v<0?"negative":"neutral");
 if(ok&&v!==0)el.style.backgroundColor=v>0?"rgba(35,148,107,"+(.18+Math.abs(v)*.60)+")":"rgba(200,67,87,"+(.18+Math.abs(v)*.60)+")";
 if(detail)el.title=detail;
 return el;
}
function renderRobust(){
 if(!robustReport)return;
 const h=byId("robust-horizon").value, metric=byId("robust-metric").value;
 const head=byId("lag-head"), lag=byId("lag-body"), stability=byId("stability-body");
 head.replaceChildren();cell(head,"th","Indicator");for(const l of robustReport.lags)cell(head,"th",l+"D");
 lag.replaceChildren();stability.replaceChildren();
 for(const item of robustReport.rows){
   const c=item.cells?.[h],a=document.createElement("tr"),b=document.createElement("tr");
   cell(a,"th",item.label);cell(b,"th",item.label);
   for(const l of robustReport.lags){
     const e=c?.lags?.[l];
     robustCell(a,e?.[metric],e?"Matched weekly n="+e.n+" | "+e.first+" to "+e.last:"Unavailable");
   }
   lag.append(a);
   const base=c?.base;
   robustCell(b,base?.r);robustCell(b,base?.time_adjusted);robustCell(b,base?.time_cycle_adjusted);
   for(let i=0;i<2;i++)robustCell(b,c?.periods?.[i]?.estimate?.r,c?.periods?.[i]?.estimate?"n="+c.periods[i].estimate.n:"Unavailable");
   const roll=(c?.rolling??[]).map(x=>x.r).filter(finite);
   cell(b,"td",roll.length?Math.min(...roll).toFixed(2)+" to "+Math.max(...roll).toFixed(2):"—");
   cell(b,"td",base?.nonoverlap_n??"—");
   cell(b,"td",finite(c?.test?.holm_p)?c.test.holm_p.toFixed(3):"—");
   stability.append(b);
 }
}
const robustURL=location.hostname==="madfolio.github.io"?"https://raw.githubusercontent.com/madfolio/bitcoin/main/docs/data/robustness.json":"data/robustness.json";
byId("robust-horizon").addEventListener("change",renderRobust);
byId("robust-metric").addEventListener("change",renderRobust);
loadReport("robustness").then(r=>{
 if(r.schema_version!==1||r.status!=="exploratory"||!Array.isArray(r.rows))throw Error("Invalid report");
 robustReport=r;byId("robust-time").textContent="Calculated "+r.as_of+" · "+r.available_tests+"/"+r.planned_tests+" zero-lag tests available";renderRobust();
}).catch(()=>{byId("robust-time").textContent="Robustness report unavailable";});

let marketReport=null;
function drawMarket(){
 if(!marketReport)return;
 const root=byId("market-chart"),range=byId("market-range").value;
 const cut=Date.parse(marketReport.price_date)-(Number(range)||0)*86400000;
 const pts=(range==="all"?marketReport.monthly:marketReport.daily.filter(p=>Date.parse(p.date)>=cut)).filter(p=>finite(p.usd)&&p.usd>0&&Number.isFinite(Date.parse(p.date)));
 if(pts.length<2){root.textContent="Insufficient price history.";return;}
 const ns="http://www.w3.org/2000/svg";
 const e=(tag,attrs,label)=>{const n=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,String(v));if(label!==undefined)n.textContent=label;return n;};
 const svg=e("svg",{viewBox:"0 0 760 300",role:"img","aria-label":"Historical Bitcoin USD reference prices, "+(range==="all"?"monthly sampled, logarithmic scale":"daily, linear scale")});
 const log=range==="all",transform=v=>log?Math.log(v):v;
 const values=pts.map(p=>transform(p.usd)),lo=Math.min(...values),hi=Math.max(...values),span=Math.max(hi-lo,log ? 0.01 : 1);
 const min=lo-span*.08,max=hi+span*.08;
 const t0=Date.parse(pts[0].date),t1=Date.parse(pts[pts.length-1].date),x=p=>80+(Date.parse(p.date)-t0)/(t1-t0)*650,y=v=>250-(transform(v)-min)/(max-min)*220;
 for(let i=0;i<=4;i++){const v=min+(max-min)*i/4,p=log?Math.exp(v):v;svg.append(e("line",{x1:80,x2:730,y1:y(p),y2:y(p),stroke:"#344454"}),e("text",{x:74,y:y(p)+4,"text-anchor":"end","font-size":11,fill:"#a3b2c2"},usd(p)));}
 svg.append(e("polyline",{points:pts.map(p=>x(p)+","+y(p.usd)).join(" "),stroke:"#f5ae55","stroke-width":2.3,fill:"none","stroke-linejoin":"round"}));
 for(let i=0;i<=4;i++){const p=pts[Math.round((pts.length-1)*i/4)];svg.append(e("text",{x:x(p),y:273,"text-anchor":i===0?"start":i===4?"end":"middle",fill:"#a3b2c2","font-size":11},p.date.slice(0,7)+(range==="90"?p.date.slice(7):"")));}
 const p=pts[pts.length-1];svg.append(e("circle",{cx:x(p),cy:y(p.usd),r:4,fill:"#f5ae55"}));
 root.replaceChildren(svg);const note=document.createElement("span");note.className="note";note.textContent=log?"Monthly samples (latest observation each month), logarithmic scale.":"Daily observations, linear scale. Hover over the chart for the latest observation.";root.append(note);svg.append(e("title",{},p.date+" · "+usd(p.usd)));
}
function renderMarket(m){
 if(m.schema_version!==1||m.status!=="observations"||!finite(m.price_usd)||m.price_usd<=0||!Array.isArray(m.daily)||!Array.isArray(m.monthly)||!Array.isArray(m.indicators)||!Number.isFinite(Date.parse(m.price_date)))throw Error("Invalid market report");
 marketReport=m;
 const age=(Date.now()-Date.parse(m.price_date))/86400000;
 byId("spot").textContent=usd(m.price_usd);byId("asof").textContent=m.price_date+(age>4?" · stale":"");
 for(const h of [7,30,90]){const v=m.returns_pct?.[h],n=byId("ret"+h);n.textContent=finite(v)?(v>0?"+":"")+v.toFixed(1)+"%":"—";n.style.color=finite(v)?v>0?"#75c9a6":v<0?"#ef8890":"":"";}
 byId("market-date").textContent=m.price_source+" · observed "+m.price_date+" · retrieved "+m.retrieved_at+(age>4?" · STALE":"");
 const body=byId("market-indicators");body.replaceChildren();
 for(const r of m.indicators){const tr=document.createElement("tr");cell(tr,"th",r.label);cell(tr,"td",finite(r.value)?r.value.toLocaleString("en-US",{maximumFractionDigits:3})+" "+r.unit:"—");cell(tr,"td",r.date??"—");cell(tr,"td",r.source+" / "+r.series);body.append(tr);}
 if(Number.isInteger(m.cycle?.elapsed_days))byId("cycle-live").textContent=m.cycle.elapsed_days.toLocaleString("en-US")+" calendar days since "+m.cycle.last_halving+" (as of "+m.price_date+"). Block-height progress not measured.";
 drawMarket();
}
const marketURL=location.hostname==="madfolio.github.io"?"https://raw.githubusercontent.com/madfolio/bitcoin/main/docs/data/market.json":"data/market.json";
byId("market-range").addEventListener("change",drawMarket);
const embeddedMarket=byId("initial-market");if(embeddedMarket){try{renderMarket(JSON.parse(embeddedMarket.textContent));}catch(err){console.warn("Embedded market snapshot unavailable",err);}}
loadReport("market").then(renderMarket).catch(()=>{if(!marketReport)byId("market-date").textContent="Daily market snapshot unavailable; reload or inspect the published data.";});

let liquidityReport=null;
function drawLiquidity(){
 if(!liquidityReport)return;
 const growth=byId("liq-view").value==="growth",root=byId("liq-chart");
 const keys=growth?["usd_yoy","constant_fx_yoy"]:["usd_trillion"],colors=["#f5ae55","#7fbcdf"];
 const points=liquidityReport.history.filter(p=>keys.every(k=>finite(p[k]))&&Number.isFinite(Date.parse(p.month)));
 if(points.length<2){root.textContent="Insufficient aligned observations.";return;}
 const ns="http://www.w3.org/2000/svg",e=(tag,attrs,label)=>{const el=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,String(v));if(label!==undefined)el.textContent=label;return el;};
 const vals=points.flatMap(p=>keys.map(k=>p[k]));if(growth)vals.push(0);
 const lo=Math.min(...vals),hi=Math.max(...vals),pad=Math.max((hi-lo)*.08,.1);
 const t0=Date.parse(points[0].month),t1=Date.parse(points[points.length-1].month);
 const x=p=>75+(Date.parse(p.month)-t0)/(t1-t0)*650,y=v=>245-(v-lo+pad)/(hi-lo+2*pad)*210;
 const svg=e("svg",{viewBox:"0 0 760 295",role:"img","aria-label":growth?"USD and constant exchange rate annual M2 growth":"Combined M2 in USD trillion"});
 for(let i=0;i<=4;i++){const v=lo-pad+(hi-lo+2*pad)*i/4;svg.append(e("line",{x1:75,x2:725,y1:y(v),y2:y(v),stroke:"#344454"}),e("text",{x:69,y:y(v)+4,"text-anchor":"end","font-size":11,fill:"#a3b2c2"},v.toFixed(1)+(growth?"%":"")));}
 if(growth)svg.append(e("line",{x1:75,x2:725,y1:y(0),y2:y(0),stroke:"#8193a3","stroke-dasharray":"4 4"}));
 keys.forEach((k,i)=>{
   let segment=[];const flush=()=>{if(segment.length>1)svg.append(e("polyline",{points:segment.map(p=>x(p)+","+y(p[k])).join(" "),fill:"none",stroke:colors[i],"stroke-width":2.4}));segment=[];};
   for(const p of points){if(segment.length&&Date.parse(p.month)-Date.parse(segment[segment.length-1].month)>32*86400000)flush();segment.push(p);}flush();
 });
 for(let i=0;i<=4;i++){const p=points[Math.round((points.length-1)*i/4)];svg.append(e("text",{x:x(p),y:267,"font-size":11,fill:"#a3b2c2","text-anchor":i===0?"start":i===4?"end":"middle"},p.month.slice(0,7)));}
 root.replaceChildren(svg);const note=document.createElement("span");note.className="note";note.textContent=growth?"Amber: USD growth · Blue: constant-FX growth":"Monthly M2 equivalent in USD trillion";root.append(note);
}
function renderLiquidity(r){
 if(r?.schema_version!==1||r.status!=="descriptive"||!r.latest||!Array.isArray(r.history)||!Array.isArray(r.latest.regions))throw Error("Invalid liquidity report");
 liquidityReport=r;const l=r.latest;const signed=v=>finite(v)?(v>0?"+":"")+v.toFixed(2)+"%":"—";
 byId("liq-total").textContent=finite(l.usd_trillion)?"$"+l.usd_trillion.toFixed(2)+"tn":"—";
 byId("liq-usd").textContent=signed(l.usd_yoy);byId("liq-fixed").textContent=signed(l.constant_fx_yoy);
 byId("liquidity-time").textContent="Common month "+r.month.slice(0,7)+(Date.now()-Date.parse(r.month)>100*86400000?" · stale":"");
 const body=byId("liq-body");body.replaceChildren();
 for(const region of l.regions){const tr=document.createElement("tr");cell(tr,"th",region.label);cell(tr,"td",num(region.usd_trillion));cell(tr,"td",signed(region.local_yoy));cell(tr,"td",num(region.constant_fx_contribution_pp));body.append(tr);}
 byId("liq-coverage").textContent="Latest source months: "+Object.entries(r.coverage??{}).map(([k,v])=>k+" "+(v.latest_month??"unavailable")).join(" · ")+" · retrieved "+r.retrieved_at;
 drawLiquidity();
}
if(byId("liq-view")){
 byId("liq-view").addEventListener("change",drawLiquidity);
 loadReport("liquidity").then(renderLiquidity).catch(()=>{byId("liquidity-time").textContent="Liquidity calculation unavailable";});
}

let liquidityStudy=null;
function drawLiquidityStudy(){
 if(!liquidityStudy||!byId("liq-study-horizon"))return;
 const h=byId("liq-study-horizon").value,l=byId("liq-study-lead").value,k=byId("liq-study-measure").value;
 const study=liquidityStudy.studies[h],stat=study?.stats?.[k]?.[l],root=byId("liq-study-chart");
 if(!stat){root.textContent="No comparable data.";return;}
 const pts=study.points.map(p=>({x:p.features[l]?.[k],y:p.btc_return,date:p.origin,month:p.features[l]?.observation_month})).filter(p=>finite(p.x)&&finite(p.y));
 byId("liq-study-stats").textContent="Pearson r: "+num(stat.r)+" · monthly origins: "+stat.n+" · non-overlapping windows: "+stat.nonoverlap_n+" · non-overlapping r: "+num(stat.nonoverlap_r);
 const body=byId("liq-study-body");body.replaceChildren();
 for(const lead of liquidityStudy.leads){const tr=document.createElement("tr"),s=study.stats[k][lead];cell(tr,"th",lead+" months");robustCell(tr,s.r);cell(tr,"td",s.n);robustCell(tr,s.nonoverlap_r);cell(tr,"td",s.nonoverlap_n);body.append(tr);}
 if(pts.length<2){root.textContent="Insufficient aligned observations.";return;}
 const ns="http://www.w3.org/2000/svg",e=(tag,a,t)=>{const n=document.createElementNS(ns,tag);for(const [key,val] of Object.entries(a))n.setAttribute(key,String(val));if(t!==undefined)n.textContent=t;return n;};
 const bounds=arr=>{const lo=Math.min(0,...arr),hi=Math.max(0,...arr),pad=Math.max((hi-lo)*.08,.1);return [lo-pad,hi+pad];};
 const [xmin,xmax]=bounds(pts.map(p=>p.x)),[ymin,ymax]=bounds(pts.map(p=>p.y));
 const x=v=>76+(v-xmin)/(xmax-xmin)*650,y=v=>275-(v-ymin)/(ymax-ymin)*235;
 const svg=e("svg",{viewBox:"0 0 760 335",role:"img","aria-label":"Scatterplot of annual four-economy M2 growth against subsequent Bitcoin log returns"});
 for(let i=0;i<=4;i++){const a=xmin+(xmax-xmin)*i/4,b=ymin+(ymax-ymin)*i/4;svg.append(e("line",{x1:x(a),x2:x(a),y1:40,y2:275,stroke:"#344454"}),e("text",{x:x(a),y:292,"text-anchor":"middle",fill:"#a3b2c2","font-size":11},a.toFixed(1)+"%"),e("line",{x1:76,x2:726,y1:y(b),y2:y(b),stroke:"#344454"}),e("text",{x:69,y:y(b)+4,"text-anchor":"end",fill:"#a3b2c2","font-size":11},b.toFixed(0)+"%"));}
 svg.append(e("line",{x1:x(0),x2:x(0),y1:40,y2:275,stroke:"#8193a3","stroke-dasharray":"4 4"}),e("line",{x1:76,x2:726,y1:y(0),y2:y(0),stroke:"#8193a3","stroke-dasharray":"4 4"}));
 for(const p of pts){const dot=e("circle",{cx:x(p.x),cy:y(p.y),r:4,fill:"#7fbcdf",opacity:.75});dot.append(e("title",{},p.date+" · M2 month "+p.month+" · growth "+p.x.toFixed(2)+"% · BTC forward log return "+p.y.toFixed(2)+"%"));svg.append(dot);}
 svg.append(e("text",{x:400,y:320,"text-anchor":"middle",fill:"#a3b2c2","font-size":12},"Annual M2 growth (%)"),e("text",{x:76,y:20,fill:"#a3b2c2","font-size":12},"Future BTC log return (%)"));
 root.replaceChildren(svg);
}
if(byId("liq-study-horizon")){
 for(const id of ["liq-study-horizon","liq-study-lead","liq-study-measure"])byId(id).addEventListener("change",drawLiquidityStudy);
 loadReport("liquidity-study").then(r=>{if(r.status!=="exploratory"||!r.studies)throw Error("Invalid liquidity study");liquidityStudy=r;drawLiquidityStudy();}).catch(()=>{byId("liq-study-stats").textContent="Comparison report unavailable.";});
}

let modelStudy=null;
function drawModelStudy(){
 if(!modelStudy||!byId("model-study-horizon"))return;
 const h=byId("model-study-horizon").value,mode=byId("model-study-mode").value;
 const r=modelStudy.horizons[h],m=r?.[mode],body=byId("model-study-body");body.replaceChildren();
 byId("model-study-info").textContent=(r?.first??"—")+" to "+(r?.last??"—")+" · n="+(m?.n??0)+" · minimum training rows "+(r?.min_train??0)+" · best baseline: "+(modelStudy.labels[m?.best_baseline]??"unavailable");
 if(!m?.models){const tr=document.createElement("tr"),td=cell(tr,"td","Insufficient evaluation windows");td.colSpan=6;body.append(tr);return;}
 for(const [k,v] of Object.entries(m.models)){
   const tr=document.createElement("tr");cell(tr,"th",modelStudy.labels[k]);cell(tr,"td",num(v.rmse_log_pct));cell(tr,"td",num(v.mae_log_pct));cell(tr,"td",num(v.r2_vs_zero));
   cell(tr,"td",num(v.r2_vs_best_baseline),finite(v.r2_vs_best_baseline)?v.r2_vs_best_baseline>0?"positive":v.r2_vs_best_baseline<0?"negative":"neutral":"missing");
   cell(tr,"td",finite(v.direction_accuracy)?(v.direction_accuracy*100).toFixed(1)+"%":"—");body.append(tr);
 }
}
if(byId("model-study-horizon")){
 for(const id of ["model-study-horizon","model-study-mode"])byId(id).addEventListener("change",drawModelStudy);
 loadReport("model-study").then(r=>{if(r.status!=="experimental"||!r.horizons||!r.labels)throw Error("Invalid model study");modelStudy=r;byId("model-study-date").textContent="Experimental model · "+r.version+" · "+r.retrieved_at;drawModelStudy();}).catch(()=>{byId("model-study-date").textContent="Model evaluation report unavailable.";});
}

let forecastLog=null;
const forecastNames={drift:"Price drift",structural_shrunk:"Structural ridge",combined_shrunk:"Combined ridge",mean:"Discovery mean",zero:"Unchanged"};
function renderForecast(r){
 if(r?.schema_version!==1||r.status!=="experimental"||!Array.isArray(r.latest_batches)||!Array.isArray(r.entries))throw Error("Invalid forecast ledger");
 forecastLog=r;const batches=r.latest_batches.filter(b=>Array.isArray(b.forecasts));
 if(!batches.length)return;
 const ref=batches[0],same=batches.filter(b=>b.price_date===ref.price_date&&b.price_usd===ref.price_usd);
 byId("forecast-time").textContent="Issued "+ref.issued_on;
 byId("forecast-reference").textContent="Reference price "+ref.price_date+": "+ref.price_usd.toLocaleString("en-US",{style:"currency",currency:"USD"})+" · experimental forecasts · target dates measured from reference price.";
 const rows=new Map();
 for(const b of same)for(const f of b.forecasts){const row=rows.get(f.horizon_days)??{target_date:f.target_date,predictions:{}};Object.assign(row.predictions,f.predictions);rows.set(f.horizon_days,row);}
 const body=byId("prospective-body");body.replaceChildren();
 for(const h of horizons){const r=rows.get(h),tr=document.createElement("tr");cell(tr,"th",h+"D");cell(tr,"td",r?.target_date??"—");for(const k of Object.keys(forecastNames))cell(tr,"td",usd(r?.predictions?.[k]));body.append(tr);}
 const ns="http://www.w3.org/2000/svg",e=(tag,attrs,label)=>{const el=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,String(v));if(label!==undefined)el.textContent=label;return el;};
 const lines=Object.keys(forecastNames).filter(k=>k!=="zero").map((k,i)=>({k,color:["#d98c62","#7fbcdf","#75c9a6","#b5a1d5"][i],pts:[{h:0,p:ref.price_usd},...horizons.filter(h=>finite(rows.get(h)?.predictions?.[k])).map(h=>({h,p:rows.get(h).predictions[k]}))]})).filter(l=>l.pts.length>1);
 const vals=[ref.price_usd,...lines.flatMap(l=>l.pts.map(p=>p.p))],lo=Math.min(...vals),hi=Math.max(...vals),pad=Math.max((hi-lo)*.08,ref.price_usd*.02);
 const x=h=>85+h/730*630,y=p=>240-(p-lo+pad)/(hi-lo+2*pad)*210;
 const svg=e("svg",{viewBox:"0 0 760 300",role:"img","aria-label":"Experimental Bitcoin point forecasts by horizon"});
 for(let i=0;i<=4;i++){const p=lo-pad+(hi-lo+2*pad)*i/4;svg.append(e("line",{x1:85,x2:715,y1:y(p),y2:y(p),stroke:"#344454"}),e("text",{x:78,y:y(p)+4,"text-anchor":"end",fill:"#a3b2c2","font-size":11},usd(p)));}
 svg.append(e("line",{x1:85,x2:715,y1:y(ref.price_usd),y2:y(ref.price_usd),stroke:"#a3b2c2","stroke-dasharray":"5 4"}));
 for(const l of lines){svg.append(e("polyline",{points:l.pts.map(p=>x(p.h)+","+y(p.p)).join(" "),fill:"none",stroke:l.color,"stroke-width":2.2,"stroke-dasharray":"5 3"}));for(const p of l.pts.slice(1)){const dot=e("circle",{cx:x(p.h),cy:y(p.p),r:3.5,fill:l.color});dot.append(e("title",{},forecastNames[l.k]+" · "+p.h+"D · "+usd(p.p)));svg.append(dot);}}
 for(const h of [0,90,180,365,730])svg.append(e("text",{x:x(h),y:265,"text-anchor":"middle","font-size":11,fill:"#a3b2c2"},h?h+"D":"Reference"));
 const root=byId("prospective-chart");root.replaceChildren(svg);
 const legend=document.createElement("div");legend.className="legend";for(const l of lines){const t=document.createElement("span");t.style.color=l.color;t.textContent=forecastNames[l.k];legend.append(t);}const base=document.createElement("span");base.textContent="Dashed grey: unchanged";legend.append(base);root.append(legend);
 const sb=byId("forecast-score-body");sb.replaceChildren();
 if(!(r.scores??[]).length){const tr=document.createElement("tr"),td=cell(tr,"td","No target dates have settled yet.");td.colSpan=6;sb.append(tr);}
 for(const q of r.scores??[]){const tr=document.createElement("tr");cell(tr,"th",q.model_version+" / "+(forecastNames[q.model]??q.model));cell(tr,"td",q.horizon_days+"D");cell(tr,"td",q.n);cell(tr,"td",num(q.mape)+"%");cell(tr,"td",pct(q.direction_accuracy));cell(tr,"td",pct(q.beat_unchanged_rate));sb.append(tr);}
 drawArchive();
}
function drawArchive(){
 if(!forecastLog)return;
 const h=byId("archive-horizon").value,state=byId("archive-state").value;
 const rows=forecastLog.entries.filter(r=>(h==="all"||String(r.horizon_days)===h)&&(state==="all"||r.status===state));
 const body=byId("forecast-archive-body");body.replaceChildren();
 byId("archive-info").textContent=rows.length+" matching predictions · showing latest "+Math.min(200,rows.length)+" · original dated records preserved on GitHub.";
 for(const r of rows.slice(0,200)){const tr=document.createElement("tr");cell(tr,"th",r.issued_on);cell(tr,"td",forecastNames[r.model]??r.model);cell(tr,"td",r.horizon_days+"D");cell(tr,"td",r.target_date);cell(tr,"td",usd(r.predicted_usd));cell(tr,"td",usd(r.actual_usd));cell(tr,"td",finite(r.absolute_pct_error)?num(r.absolute_pct_error)+"%":"—");cell(tr,"td",r.status);body.append(tr);}
}
if(byId("archive-horizon")){
 for(const id of ["archive-horizon","archive-state"])byId(id).addEventListener("change",drawArchive);
 const initial=byId("initial-forecast-batch");
 if(initial){try{const b=JSON.parse(initial.textContent);renderForecast({schema_version:1,status:"experimental",latest_batches:[b],scores:[],entries:b.forecasts.flatMap(f=>Object.entries(f.predictions).map(([model,p])=>({issued_on:b.issued_on,model,horizon_days:f.horizon_days,target_date:f.target_date,predicted_usd:p,actual_usd:null,status:"pending"})))});}catch(err){console.warn("Forecast fallback",err);}}
 loadReport("forecast-log").then(renderForecast).catch(()=>{if(!forecastLog)byId("forecast-time").textContent="Forecast ledger unavailable";});
}

let signalReport=null;
const signalLabels={us_m2:"US M2 growth",global_usd:"International M2 · USD growth",global_fixed:"International M2 · constant FX",fed_liquidity:"Fed net liquidity",usd:"US dollar strength",real_yields:"Real yields",nasdaq:"Nasdaq momentum",vix:"VIX",mvrv:"MVRV",issuance:"Bitcoin supply inflation",halving:"Halving cycle position",hash_rate:"Hash rate growth",momentum:"Bitcoin momentum",stablecoins:"Stablecoin supply",etf_flows:"ETF flows",holders:"Long-term holder supply",carry:"Futures carry",funding:"Funding / open interest",liquidations:"Liquidation exposure",intercept:"Baseline intercept",total:"Total predicted log return"};
function drawSignals(){
 if(!signalReport)return;
 const model=byId("signal-model").value,body=byId("signal-body");body.replaceChildren();
 for(const [key,label] of Object.entries(signalLabels)){
  const row=document.createElement("tr");cell(row,"th",label);
  for(const h of horizons){
   const entry=signalReport.models?.[model]?.[h];
   const v=key==="total"?entry?.total_pp:key==="intercept"?entry?.intercept_pp:entry?.contributions_pp?.[key];
   const ok=finite(v),td=cell(row,"td",ok?(v>0?"+":"")+v.toFixed(2)+" pp":"—",!ok?"missing":v>0?"positive":v<0?"negative":"neutral");
   if(ok&&v!==0){const a=.18+.6*Math.min(1,Math.abs(v)/10);td.style.backgroundColor=v>0?"rgba(35,148,107,"+a+")":"rgba(200,67,87,"+a+")";}
   td.title=ok?"Log-return contribution: "+v.toFixed(4)+" pp · forecast "+usd(entry?.predicted_usd):entry?.reason??"Not used or unavailable";
   if(ok)td.tabIndex=0;
  }
  body.append(row);
 }
}
if(byId("signal-model")){
 byId("signal-model").addEventListener("change",drawSignals);
 loadReport("signals").then(r=>{
  if(r.status!=="experimental"||!r.models)throw Error("Invalid attribution report");
  signalReport=r;
  byId("signal-time").textContent="Forecast "+r.batch_id+" · reference "+r.price_date;
  byId("signal-detail").textContent="Reference "+usd(r.price_usd)+" · calculated "+r.as_of+" · "+r.method;
  drawSignals();
 }).catch(()=>{byId("signal-time").textContent="Attribution unavailable";byId("signal-detail").textContent="No verified model contributions available. Historical correlations are shown separately.";});
}

function renderRegime(m){
 const root=byId("regime-body");if(!root||!m)return;
 const p=m.daily??[],last=p[p.length-1],price=m.price_usd;
 const complete=p.length>=200&&last?.date===m.price_date&&p.every((r,i)=>finite(r.usd)&&r.usd>0&&(!i||Date.parse(r.date)-Date.parse(p[i-1].date)===86400000));
 const avg=n=>complete?p.slice(-n).reduce((a,r)=>a+r.usd,0)/n:null;
 const a=avg(50),b=avg(200),rel=(x,y)=>finite(x)&&finite(y)&&y>0?100*(x/y-1):null;
 const trend=[["Price vs 200-day SMA",rel(price,b),finite(b)?"200-day SMA "+usd(b):"Requires consecutive daily prices"],["50-day vs 200-day SMA",rel(a,b),finite(a)?"50-day SMA "+usd(a):"Requires consecutive daily prices"],["90-day price return",m.returns_pct?.[90],"Exact 90-calendar-day return"]];
 const vote=v=>!finite(v)?"Unavailable":v>0?"Bullish":v<0?"Bearish":"Neutral";
 const bull=trend.filter(r=>vote(r[1])==="Bullish").length,bear=trend.filter(r=>vote(r[1])==="Bearish").length,n=trend.filter(r=>finite(r[1])).length;
 const state=n<3?"Insufficient data":bull>=2?"Bullish":bear>=2?"Bearish":"Mixed";
 const title=byId("regime-state");title.textContent=state;title.style.color=state==="Bullish"?"#75c9a6":state==="Bearish"?"#ef8890":"";
 byId("regime-votes").textContent=bull+" bullish · "+bear+" bearish · "+n+"/3 available";
 byId("regime-date").textContent="Daily observation "+m.price_date;
 let rsi=null,drawdown=null;
 if(complete&&p.length>=15){
  let gain=0,loss=0;for(let i=1;i<=14;i++){const d=p[i].usd-p[i-1].usd;gain+=Math.max(0,d)/14;loss+=Math.max(0,-d)/14;}
  for(let i=15;i<p.length;i++){const d=p[i].usd-p[i-1].usd;gain=(13*gain+Math.max(0,d))/14;loss=(13*loss+Math.max(0,-d))/14;}
  rsi=loss===0?(gain===0?50:100):100-100/(1+gain/loss);
  if(p.length>=365)drawdown=rel(price,Math.max(...p.slice(-365).map(r=>r.usd)));
 }
 const mv=m.indicators?.find(i=>i.series==="CapMVRVCur");
 const rows=trend.map(([label,v,detail])=>[label,vote(v),finite(v)?v.toFixed(2)+"%":"—",detail]);
 rows.push(["14-day RSI",!finite(rsi)?"Unavailable":rsi<30?"Oversold":rsi>70?"Overbought":"Neutral",finite(rsi)?rsi.toFixed(2):"—","Wilder smoothing; not a trend vote"]);
 rows.push(["365-day high drawdown",!finite(drawdown)?"Unavailable":drawdown<=-40?"Deep drawdown":drawdown<=-20?"Drawdown":"Within 20% of high",finite(drawdown)?drawdown.toFixed(2)+"%":"—","Relative to highest daily reference price in last 365 observations"]);
 rows.push(["MVRV valuation",!finite(mv?.value)?"Unavailable":mv.value<1?"Below realised value":mv.value>1?"Above realised value":"At realised value",finite(mv?.value)?mv.value.toFixed(3)+"×":"—",mv?.date??"No observation"]);
 root.replaceChildren();
 for(const [label,signal,value,detail] of rows){const tr=document.createElement("tr");cell(tr,"th",label);cell(tr,"td",value);cell(tr,"td",signal,signal==="Bullish"?"positive":signal==="Bearish"?"negative":signal==="Unavailable"?"missing":"");cell(tr,"td",detail);root.append(tr);}
}
if(byId("regime-body")){
 const initial=byId("initial-market");if(initial){try{renderRegime(JSON.parse(initial.textContent));}catch(err){console.warn("Regime fallback",err);}}
 loadReport("market").then(renderRegime).catch(()=>{if(!initial)byId("regime-date").textContent="Market report unavailable";});
 loadReport("liquidity").then(r=>{const v=r.latest?.constant_fx_yoy;byId("regime-liquidity").textContent=finite(v)?(v>0?"+":"")+v.toFixed(2)+"% · "+(v>0?"Expanding":v<0?"Contracting":"Unchanged")+" · "+r.month.slice(0,7):"Unavailable";}).catch(()=>{});
}

function renderCycleIndicators(report){
 if(report?.status!=="descriptive"||!Array.isArray(report.rows))throw Error("Invalid cycle report");
 const body=byId("cycle-indicators-body");body.replaceChildren();
 for(const r of report.rows){
  const tr=document.createElement("tr");cell(tr,"th",r.label);
  cell(tr,"td",finite(r.value)?r.unit==="USD"?usd(r.value):r.unit==="/100"?r.value+"/100":r.value.toFixed(3)+"×":"—");
  cell(tr,"td",r.state??"Unavailable",finite(r.value)?"":"missing");
  cell(tr,"td",r.date??"—");
  const detail=cell(tr,"td",r.detail+(finite(r.deviation_pct)?" Price vs SMA: "+r.deviation_pct.toFixed(2)+"%.":""));
  if(r.id==="fear"){const a=document.createElement("a");a.href="https://alternative.me/crypto/fear-and-greed-index/";a.textContent=" Data: Alternative.me";detail.append(a);}
  body.append(tr);
 }
 byId("cycle-indicators-date").textContent="BTC reference "+report.price_date+" · retrieved "+report.retrieved_at;
}
if(byId("cycle-indicators-body"))loadReport("cycle-indicators").then(renderCycleIndicators).catch(()=>{byId("cycle-indicators-date").textContent="Cycle report unavailable";});

function renderOutlook(m,c,l,f,s,d){
 const root=byId("market-outlook-text"),stamp=byId("market-outlook-date");
 if(!root||!finite(m?.price_usd)||m.price_usd<=0||!Number.isFinite(Date.parse(m.price_date)))return;
 const price=m.price_usd,p=m.daily??[],last=p[p.length-1];
 const complete=p.length>=200&&last?.date===m.price_date&&p.every((r,i)=>finite(r.usd)&&r.usd>0&&(!i||Date.parse(r.date)-Date.parse(p[i-1].date)===86400000));
 const avg=n=>complete?p.slice(-n).reduce((a,r)=>a+r.usd,0)/n:null;
 const a=avg(50),b=avg(200),votes=[finite(b)?price-b:null,finite(a)&&finite(b)?a-b:null,m.returns_pct?.[90]];
 const bull=votes.filter(v=>finite(v)&&v>0).length,bear=votes.filter(v=>finite(v)&&v<0).length,n=votes.filter(finite).length;
 const regime=n<3?"unclassified":bull>=2?"bullish":bear>=2?"bearish":"mixed";
 const paragraphs=[document.createElement("p"),document.createElement("p")];
 let paragraph=paragraphs[0];
 const add=(t,href)=>{if(href){const el=document.createElement("a");el.href=href;el.textContent=t;paragraph.append(el);}else paragraph.append(document.createTextNode(t));};
 const fmt=v=>Math.abs(v).toFixed(1)+"%";
 const approximate=v=>usd(Math.max(1,Math.round(v/100)*100));
 const r90=m.returns_pct?.[90];
 add(regime==="bearish"?"Bitcoin remains under pressure":regime==="bullish"?"Bitcoin's price trend is positive":regime==="mixed"?"Bitcoin's price trend is mixed":"There is not enough data to classify Bitcoin's price trend");
 if(finite(r90))add(r90<0?", having fallen "+fmt(r90)+" over the past three months":r90>0?", having gained "+fmt(r90)+" over the past three months":", with little net change over the past three months");
 add(". ");
 if(n===3){
   if(bear===3||bull===3){add("All three ");add("market trend indicators","#regime");add(" are "+(bear===3?"bearish":"bullish")+". ");}
   else{add("The ");add("market trend indicators","#regime");add(" show "+bull+" positive and "+bear+" negative readings. ");}
 }
 const fear=c?.price_date===m.price_date?c.rows?.find(r=>r.id==="fear"):null;
 const fearAge=fear?.date?(Date.now()-Date.parse(fear.date))/86400000:Infinity;
 if(finite(fear?.value)&&fearAge<=4&&fearAge>=-1){
   add("Investor sentiment","#cycle-indicators");
   add(" is classified as "+String(fear.state).toLowerCase()+" ("+fear.value+"/100 on the Fear & Greed Index). ");
 }
 const mv=m.indicators?.find(i=>i.series==="CapMVRVCur");
 if(finite(mv?.value)&&mv.date===m.price_date){
   add("Bitcoin's ");add("market value relative to its estimated on-chain cost basis (MVRV)","#regime");
   add(" is "+mv.value.toFixed(2)+(mv.value<1?", suggesting depressed valuations, although prices could still fall. ":mv.value>1?", meaning market value exceeds that estimate of cost basis. ":", meaning the two valuations are approximately equal. "));
 }
 const v=l?.latest?.constant_fx_yoy;
 if(finite(v)&&typeof l.month==="string"){
   add("Money supply across four major economies","#liquidity");
   add(v>0?" grew by "+fmt(v):v<0?" contracted by "+fmt(v):" was unchanged");
   add(" year on year in "+l.month.slice(0,7)+", excluding exchange-rate effects. ");
 }
 const crowd=(d?.exchanges??[]).filter(x=>x.crowding?.startsWith("Long tilt")||x.crowding?.startsWith("Short tilt"));
 const age=(Date.now()-Date.parse(d?.retrieved_at??""))/86400000;
 if(crowd.length&&age>=-1&&age<=2){
   add("Futures positioning","#derivatives");add(" shows ");
   add(crowd.map(x=>x.exchange+(x.crowding.startsWith("Long")?" tilted towards buyers":" tilted towards sellers")+(x.crowding.includes("rising OI")?" with growing outstanding positions":"")).join("; ")+". Crowded positions can amplify a move in the opposite direction. ");
 }
 paragraph=paragraphs[1];
 const batch=f?.latest_batches?.find(b=>b.forecasts?.some(z=>finite(z.predictions?.structural_shrunk)||finite(z.predictions?.combined_shrunk)));
 const matching=batch?.price_date===m.price_date&&batch.price_usd===price;
 function pair(h){const r=batch?.forecasts?.find(z=>z.horizon_days===h)?.predictions;return [r?.structural_shrunk,r?.combined_shrunk].filter(v=>finite(v)&&v>0);}
 function targets(values){return values.length===1||approximate(Math.min(...values))===approximate(Math.max(...values))?approximate(values[0]):approximate(Math.min(...values))+"–"+approximate(Math.max(...values));}
 function direction(values){
  if(values.length===1)return values[0]>price?"one available model projects a rise":values[0]<price?"one available model projects a fall":"one available model projects little change";
  if(values.every(v=>v>price))return "both models project gains";
  if(values.every(v=>v<price))return "both models project declines";
  if(values.every(v=>v===price))return "both models project no change";
  return "the models differ on direction";
 }
 const p90=matching?pair(90):[],p365=matching?pair(365):[];
 if(p90.length||p365.length){
  add("Looking ahead, our ");add("experimental price forecasts","#forecast");add(" ");
  if(p90.length){
    const small=p90.every(v=>Math.abs(v/price-1)<.05);
    add(small?"suggest little net change over the next three months, with model targets around "+targets(p90):"indicate that "+direction(p90)+" over the next three months, with targets around "+targets(p90));
    add(". ");
  }
  if(p365.length){add("Over the next year, "+direction(p365)+", with targets around "+targets(p365)+". ");}
  const entry=s?.batch_id===batch.id?s.models?.combined_shrunk?.["90"]:null;
  if(entry&&entry.predicted_usd===batch.forecasts.find(z=>z.horizon_days===90)?.predictions?.combined_shrunk){
   const neg=Object.entries(entry.contributions_pp??{}).filter(([k,v])=>finite(v)&&v<0).sort((a,b)=>a[1]-b[1]);
   const labels={usd:"US dollar movements",real_yields:"changes in inflation-adjusted US interest rates",mvrv:"Bitcoin valuation",issuance:"the rate of new Bitcoin issuance",halving:"the position in the halving cycle",momentum:"recent Bitcoin price momentum",global_fixed:"money supply growth excluding currency movements",global_usd:"money supply growth measured in dollars",fed_liquidity:"Federal Reserve net liquidity",us_m2:"US money supply growth",nasdaq:"Nasdaq performance",vix:"equity market volatility",hash_rate:"mining hash rate growth"};
   if(neg.length){add("The main factor weighing on the combined three-month forecast is ");add(labels[neg[0][0]]??signalLabels[neg[0][0]]??neg[0][0],"#signals");add(". ");}
  }
  add("These are model estimates, not reliable price targets; ");add("live forecast accuracy","#forecast");add(" is still being measured.");
 }else{add("A matching current ");add("experimental price forecast","#forecast");add(" is not available. ");}
 root.replaceChildren(...paragraphs);
 const stale=(Date.now()-Date.parse(m.price_date))/86400000>4;
 stamp.textContent="BTC observation "+m.price_date+" · data retrieved "+m.retrieved_at+(stale?" · STALE DATA":"");
}
if(byId("market-outlook-text")){
 Promise.allSettled(["market","cycle-indicators","liquidity","forecast-log","signals","derivatives"].map(loadReport)).then(results=>{
  const values=results.map(r=>r.status==="fulfilled"?r.value:null);
  if(!values[0]){byId("market-outlook-date").textContent="Dated fallback below · latest market data unavailable";return;}
  renderOutlook(...values);
 }).catch(()=>{byId("market-outlook-date").textContent="Dated fallback below · latest outlook unavailable";});
}

function renderDerivatives(r){
 if(r?.status!=="descriptive"||!Array.isArray(r.exchanges))throw Error("Invalid derivatives report");
 const body=byId("derivatives-body");body.replaceChildren();
 const fp=v=>finite(v)?(v>0?"+":"")+v.toFixed(3)+"%":"—";
 for(const x of r.exchanges){
   const tr=document.createElement("tr");cell(tr,"th",x.exchange);
   const a=x.accounts,t=x.top_positions,o=x.oi,f=x.funding;
   const split=(r)=>r&&finite(r.long_pct)&&finite(r.short_pct)?r.long_pct.toFixed(1)+"% / "+r.short_pct.toFixed(1)+"%":"—";
   const account=cell(tr,"td",split(a));if(a){account.title="Account shares, not position size; "+new Date(a.timestamp).toISOString();}
   const top=cell(tr,"td",split(t));if(t)top.title="Top trader position shares; "+new Date(t.timestamp).toISOString();
   const fund=cell(tr,"td",fp(f?.pct_24h));if(f)fund.title=f.settlements+" settlements; last "+new Date(f.last_timestamp).toISOString();
   cell(tr,"td",finite(o?.btc)?o.btc.toLocaleString("en-US",{maximumFractionDigits:1})+" BTC":"—");
   cell(tr,"td",finite(o?.quote_notional)?(o.quote_notional/1e9).toFixed(3)+"bn "+o.quote:"—");
   cell(tr,"td",fp(x.oi_7d_pct));cell(tr,"td",fp(x.oi_supply_pct));
   const flag=cell(tr,"td",x.crowding??"Unavailable");flag.title="Account tilt and funding agree; rising OI is an additional context flag, not a liquidation probability.";
   cell(tr,"td",Object.entries(x.errors??{}).map(([k,v])=>k+": "+v).join("; ")||"—");body.append(tr);
 }
 byId("derivatives-date").textContent="Retrieved "+r.retrieved_at+" · "+r.archive_days+" archived days"+((Date.now()-Date.parse(r.retrieved_at))/86400000>2?" · STALE":"");
 const hist=byId("derivatives-history-body");hist.replaceChildren();
 for(const b of [...(r.history??[])].reverse().slice(0,14))for(const x of b.exchanges){const tr=document.createElement("tr");cell(tr,"th",b.day);cell(tr,"td",x.exchange);cell(tr,"td",finite(x.accounts?.long_pct)?x.accounts.long_pct.toFixed(1)+"%":"—");cell(tr,"td",fp(x.funding?.pct_24h));cell(tr,"td",finite(x.oi?.btc)?num(x.oi.btc):"—");hist.append(tr);}
 if(!hist.children.length){const tr=document.createElement("tr"),td=cell(tr,"td","No successful archived observations yet.");td.colSpan=5;hist.append(tr);}
 const cb=byId("derivatives-corr-body");cb.replaceChildren();
 for(const x of r.correlations??[]){const tr=document.createElement("tr");cell(tr,"th",x.exchange);cell(tr,"td",x.indicator==="long_pct"?"Long account share":x.indicator==="funding_24h"?"24h funding":"7d OI change");cell(tr,"td",x.horizon_days+"D");cell(tr,"td",x.n);cell(tr,"td",num(x.r),!finite(x.r)?"missing":x.r>0?"positive":x.r<0?"negative":"neutral");cb.append(tr);}
}
if(byId("derivatives-body"))loadReport("derivatives").then(renderDerivatives).catch(()=>{byId("derivatives-date").textContent="No published derivatives snapshot yet";});
