"""`reports/openings.html`: a light, role-first page. Every open role in one list, newest first, with quick filters.

The main report (index.html) is organised by company and carries every full job description, so it is large and you
expand a company to see its roles. This page answers "what is open right now that I could apply to?" instead: one row
per role, no descriptions (each row links to the posting), so it opens instantly. Filter choices are remembered in the
browser. Built from the same data as index.html, so it never needs the network.
"""
from __future__ import annotations

import json
from pathlib import Path


def _round_label(c: dict) -> str:
    f = c["funding"][0] if c.get("funding") else {}
    parts = [f.get("round") or ""]
    if f.get("amount_text"):
        parts.append(f["amount_text"])
    return " · ".join(p for p in parts if p)


def build(data: dict) -> dict:
    """Compact data for the page: companies once, then one small record per role."""
    comps, jobs = [], []
    for c in data["companies"]:
        if not c["jobs"]:
            continue
        ci = len(comps)
        f = c["funding"][0] if c.get("funding") else {}
        comps.append({"n": c["name"], "r": _round_label(c), "a": f.get("announced_at"), "w": c.get("website"),
                      "b": c.get("board_url") or c.get("careers_url"), "new": bool(c.get("is_new")),
                      "yc": (c.get("yc") or {}).get("batch"), "k": c["kind"], "one": bool(f.get("single_source"))})
        for j in c["jobs"]:
            jobs.append({"c": ci, "t": j["title"], "l": j.get("location") or "", "w": j.get("workplace") or "",
                         "rm": bool(j.get("remote")), "s": j.get("seniority") or "", "f": j.get("family") or "",
                         "e": j.get("exp_label") or "", "x": j.get("exp_min"), "$": j.get("salary") or "",
                         "p": j.get("posted_at"), "seen": j.get("seen_at"), "nw": bool(j.get("is_new")), "o": bool(j.get("old")),
                         "m": bool(j.get("matches")), "u": j.get("url") or j.get("apply_url") or "", "k": j.get("code") or ""})
    return {"generated_at": data["generated_at"], "as_of": data.get("data_as_of"), "old_days": data.get("old_role_days") or 0, "demo": bool(data.get("demo")),
            "profile": bool((data.get("profile") or {}).get("active")), "companies": comps, "jobs": jobs}


def write(data: dict, out_dir: Path) -> Path:
    page = build(data)
    blob = json.dumps(page, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = HTML.replace("__DATA__", blob)
    if data.get("public"):
        html = html.replace('<meta charset="utf-8">', '<meta charset="utf-8"><meta name="robots" content="noindex, nofollow">', 1)
    path = Path(out_dir) / "openings.html"
    path.write_text(html, encoding="utf-8")
    return path


HTML = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Openings · RaiseRadar</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Ccircle cx='16' cy='16' r='14' fill='none' stroke='%234f6bed' stroke-width='3'/%3E%3Ccircle cx='16' cy='16' r='7' fill='none' stroke='%234f6bed' stroke-width='3'/%3E%3Ccircle cx='16' cy='16' r='2.5' fill='%234f6bed'/%3E%3C/svg%3E">
<style>
:root{--bg:#f7f7f5;--panel:#fff;--ink:#1b1d21;--mut:#6b7079;--faint:#9aa0a8;--line:#e7e6e1;--acc:#4f6bed;--accbg:#eef1fe;--new:#0f8a55;--newbg:#e4f5ec;--chip:#f1f1ee}
@media (prefers-color-scheme:dark){:root{--bg:#121316;--panel:#191b1f;--ink:#e9eaec;--mut:#9aa0a8;--faint:#6b7079;--line:#2a2d33;--acc:#8ea2ff;--accbg:#1f2540;--new:#5fd39a;--newbg:#12301f;--chip:#22252b}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;-webkit-font-smoothing:antialiased}
a{color:inherit;text-decoration:none}
.wrap{max-width:980px;margin:0 auto;padding:0 20px}
header{padding:28px 0 14px;display:flex;align-items:flex-end;justify-content:space-between;gap:16px;flex-wrap:wrap}
h1{margin:0;font-size:24px;letter-spacing:-.02em;font-weight:680}
.sub{color:var(--mut);font-size:13px;margin-top:3px}
.alt{font-size:13px;color:var(--mut);border:1px solid var(--line);border-radius:8px;padding:6px 11px;background:var(--panel)}
.alt:hover{color:var(--ink);border-color:var(--faint)}
.bar{position:sticky;top:0;z-index:5;background:color-mix(in srgb,var(--bg) 92%,transparent);backdrop-filter:blur(8px);border-bottom:1px solid var(--line)}
.bar .wrap{padding-top:10px;padding-bottom:10px;display:grid;gap:8px}
.row{display:flex;gap:6px;flex-wrap:wrap;align-items:center}
.lab{font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--faint);width:52px;flex:none}
input[type=search],input[type=text]{background:var(--panel);color:var(--ink);border:1px solid var(--line);border-radius:9px;padding:8px 11px;font:inherit;outline:none}
input[type=search]{flex:1;min-width:220px}input[type=text]{width:180px;padding:5px 10px;font-size:13px}
input:focus{border-color:var(--acc)}
.chip{border:1px solid var(--line);background:var(--panel);color:var(--mut);border-radius:999px;padding:4px 11px;font:inherit;font-size:13px;cursor:pointer;user-select:none}
.chip:hover{color:var(--ink)}.chip.on{background:var(--accbg);border-color:var(--acc);color:var(--acc);font-weight:550}
.chip small{color:var(--faint);margin-left:3px;font-weight:400}.chip.on small{color:inherit;opacity:.7}
.seg{display:inline-flex;border:1px solid var(--line);border-radius:9px;overflow:hidden;background:var(--panel)}
.seg button{border:0;background:none;color:var(--mut);font:inherit;font-size:13px;padding:4px 10px;cursor:pointer}
.seg button+button{border-left:1px solid var(--line)}.seg button.on{background:var(--accbg);color:var(--acc);font-weight:550}
.sp{flex:1}.reset{background:none;border:0;color:var(--faint);font:inherit;font-size:13px;cursor:pointer}.reset:hover{color:var(--ink)}
.count{color:var(--mut);font-size:13px;padding:14px 0 4px}
h2{font-size:12px;text-transform:uppercase;letter-spacing:.07em;color:var(--faint);font-weight:600;margin:22px 0 6px}
.list{background:var(--panel);border:1px solid var(--line);border-radius:12px;overflow:hidden}
.job{display:grid;grid-template-columns:1fr auto;gap:4px 16px;padding:12px 16px;border-top:1px solid var(--line)}
.job:first-child{border-top:0}.job:hover{background:color-mix(in srgb,var(--accbg) 45%,var(--panel))}
.t{font-weight:600;font-size:15px;letter-spacing:-.005em}.t a:hover{color:var(--acc)}
.co{color:var(--mut);font-size:13px;margin-top:1px}.co b{color:var(--ink);font-weight:550}.co a:hover{text-decoration:underline}
.tags{display:flex;gap:5px;flex-wrap:wrap;margin-top:6px}
.tag{font-size:12px;color:var(--mut);background:var(--chip);border-radius:6px;padding:1px 7px}
.tag.lv{color:var(--acc);background:var(--accbg)}.tag.pay{color:var(--new);background:var(--newbg)}
.when{text-align:right;color:var(--faint);font-size:12px;white-space:nowrap;font-variant-numeric:tabular-nums}
.dot{display:inline-block;font-size:11px;font-weight:650;color:var(--new);background:var(--newbg);border-radius:5px;padding:0 6px;margin-bottom:4px}
.go{display:inline-block;margin-top:8px;font-size:12.5px;font-weight:550;color:var(--acc);border:1px solid var(--line);border-radius:7px;padding:3px 10px}
.go:hover{border-color:var(--acc)}
.more{display:block;margin:14px auto 60px;border:1px solid var(--line);background:var(--panel);color:var(--ink);border-radius:9px;padding:8px 16px;font:inherit;cursor:pointer}
.stale{margin-top:8px;color:var(--ink);background:var(--chip);border:1px solid var(--line);border-left:3px solid #d9822b;border-radius:8px;padding:6px 11px;font-size:13px}
.empty{padding:40px;text-align:center;color:var(--mut)}
@media (max-width:640px){.job{grid-template-columns:1fr}.when{text-align:left}.lab{width:auto}}
</style></head><body>
<div class="wrap"><header><div><h1>Openings</h1><div class="sub" id="sub"></div><div class="stale" id="stale" role="status" hidden></div></div>
<a class="alt" href="index.html">Companies &amp; funding →</a></header></div>
<div class="bar"><div class="wrap">
  <div class="row"><input type="search" id="q" placeholder="Search role, company, location…" autocomplete="off"></div>
  <div class="row"><span class="lab">Level</span><span id="lv" class="row"></span></div>
  <div class="row"><span class="lab">Where</span><span id="wh" class="row"></span><input type="text" id="loc" placeholder="other places, comma-separated"></div>
  <div class="row"><span class="lab">Company</span><span id="kd" class="row"></span></div>
  <div class="row"><span class="lab">Posted</span><span class="seg" id="age"></span><span class="sp"></span>
    <span id="oldb"></span><span id="fit"></span><button class="reset" id="reset">Reset</button></div>
</div></div>
<div class="wrap"><div class="count" id="count"></div><div id="out"></div></div>
<script>
const D=__DATA__;
const LEVELS=[["intern","Intern"],["junior","Junior"],["mid","Mid"],["senior","Senior"],["lead/manager","Lead"],["principal+","Principal+"],["director","Director"],["exec","Exec"]];
const INDIA=["india","bengaluru","bangalore","mumbai","delhi","gurugram","gurgaon","noida","hyderabad","pune","chennai","kolkata","ahmedabad"];
const WHERE=[["remote","Remote"],["india","India"],["hybrid","Hybrid"],["onsite","On-site"]];
const KINDS=[["funded","Recently funded"],["yc","Y Combinator, no recent round found"],["manual","Added by me"]];
const AGES=[[0,"Any"],[3,"3 days"],[7,"Week"],[30,"Month"]];
const KEY="rr-openings-v1",PAGE=150;
const def={q:"",lv:[],wh:[],kd:[],loc:"",age:0,fit:false,old:false};
let S=Object.assign({},def,JSON.parse(localStorage.getItem(KEY)||"{}")),shown=PAGE;
const $=id=>document.getElementById(id),esc=s=>String(s??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const now=Date.now(),day=864e5;
const when=j=>{const d=Date.parse(j.p||j.seen||"");return isNaN(d)?null:d};
const ago=t=>{if(t==null)return"";const d=Math.floor((now-t)/day);return d<=0?"today":d==1?"yesterday":d<30?d+"d ago":d<365?Math.floor(d/30)+"mo ago":Math.floor(d/365)+"y ago"};
D.jobs.forEach(j=>{j.at=when(j);j.co=D.companies[j.c];j.hay=(j.t+" "+j.co.n+" "+j.l+" "+j.f).toLowerCase();j.ll=(j.l+" "+j.w).toLowerCase()});
const isRemote=j=>j.w=="remote"||j.rm||j.ll.includes("remote"),isIndia=j=>INDIA.some(x=>j.ll.includes(x));
const whereOk=j=>{const extra=S.loc.split(",").map(s=>s.trim().toLowerCase()).filter(Boolean);
  if(!S.wh.length&&!extra.length)return true;
  return S.wh.some(w=>w=="remote"?isRemote(j):w=="india"?isIndia(j):j.w==w)||extra.some(x=>j.ll.includes(x))};
function base(skip){const q=S.q.trim().toLowerCase().split(/\s+/).filter(Boolean);
  return D.jobs.filter(j=>(!q.length||q.every(w=>j.hay.includes(w)))&&(skip=="lv"||!S.lv.length||S.lv.includes(j.s))
    &&(skip=="kd"||!S.kd.length||S.kd.includes(j.co.k))&&(skip=="old"||S.old||!j.o)&&(skip=="wh"||whereOk(j))&&(!S.age||(j.at!=null&&now-j.at<=S.age*day))&&(!S.fit||j.m))}
function chips(el,items,key,counts){$(el).innerHTML=items.map(([v,l])=>`<button class="chip${S[key].includes(v)?" on":""}" data-v="${esc(v)}">${l}<small>${counts[v]||0}</small></button>`).join("");
  $(el).onclick=e=>{const b=e.target.closest("button");if(!b)return;const v=b.dataset.v,a=S[key];a.includes(v)?a.splice(a.indexOf(v),1):a.push(v);go()}}
function controls(){const lc={},wc={},kc={};base("kd").forEach(j=>kc[j.co.k]=(kc[j.co.k]||0)+1);
  const present=KINDS.filter(([k])=>D.companies.some(c=>c.k==k)),nOld=base("old").filter(j=>j.o).length;
  if(present.length>1)chips("kd",present,"kd",kc);else $("kd").parentElement.style.display="none";
  $("oldb").innerHTML=nOld?`<button class="chip${S.old?" on":""}" id="oldc" title="Roles posted long ago are often evergreen adverts that nobody took down">Older than ${D.old_days} days<small>${nOld}</small></button>`:"";
  base("lv").forEach(j=>lc[j.s]=(lc[j.s]||0)+1);
  base("wh").forEach(j=>{if(isRemote(j))wc.remote=(wc.remote||0)+1;if(isIndia(j))wc.india=(wc.india||0)+1;if(j.w=="hybrid")wc.hybrid=(wc.hybrid||0)+1;if(j.w=="onsite")wc.onsite=(wc.onsite||0)+1});
  chips("lv",LEVELS,"lv",lc);chips("wh",WHERE,"wh",wc);
  $("age").innerHTML=AGES.map(([v,l])=>`<button class="${S.age==v?"on":""}" data-v="${v}">${l}</button>`).join("");
  $("fit").innerHTML=D.profile?`<button class="chip${S.fit?" on":""}" id="fitb">Fits my profile</button>`:"";}
function row(j){const c=j.co,lvl=(LEVELS.find(l=>l[0]==j.s)||[0,""])[1],wp={remote:"Remote",hybrid:"Hybrid",onsite:"On-site"}[j.w];
  const tags=[lvl&&`<span class="tag lv">${lvl}</span>`,wp&&`<span class="tag">${wp}</span>`,j.l&&`<span class="tag">${esc(j.l.length>60?j.l.slice(0,58)+"…":j.l)}</span>`,
    j.e&&j.e!="unknown"&&`<span class="tag">${esc(j.e)} exp</span>`,j.$&&`<span class="tag pay">${esc(j.$)}</span>`].filter(Boolean).join("");
  const site=c.w?`<a href="${esc(c.w)}" target="_blank" rel="noopener"><b>${esc(c.n)}</b></a>`:`<b>${esc(c.n)}</b>`;
  return `<div class="job"><div><div class="t"><a href="${esc(j.u)}" target="_blank" rel="noopener">${esc(j.t)}</a></div>
  <div class="co">${site}${c.r?" · "+esc(c.r):""}${c.a?" · raised "+ago(Date.parse(c.a)):""}${c.one?' · <span title="Only one publisher reports this round">one source only</span>':""}${c.yc?" · YC "+esc(c.yc):""}${c.k=="yc"?" · no recent round found":""}</div><div class="tags">${tags}</div></div>
  <div class="when">${j.nw?'<div><span class="dot">NEW</span></div>':""}${j.at!=null?(j.p?"posted ":"seen ")+ago(j.at):"no date"}<br>
  ${j.u?`<a class="go" href="${esc(j.u)}" target="_blank" rel="noopener">Open ↗</a>`:""}</div></div>`}
function render(){const list=base().sort((a,b)=>(b.at??-1)-(a.at??-1)||a.co.n.localeCompare(b.co.n));
  $("count").textContent=`${list.length.toLocaleString()} role${list.length==1?"":"s"}`+(list.length>shown?` · showing ${shown}`:"");
  const groups=[["Last 3 days",3],["This week",7],["This month",30],["Older",1e9],["No date",null]],seen=list.slice(0,shown),bins=new Map();
  for(const j of seen){const d=j.at==null?null:(now-j.at)/day,g=d==null?"No date":groups.find(([,n])=>n!=null&&d<=n)[0];(bins.get(g)||bins.set(g,[]).get(g)).push(j)}
  $("out").innerHTML=list.length?[...bins].map(([g,js])=>`<h2>${g}</h2><div class="list">${js.map(row).join("")}</div>`).join("")+(list.length>shown?`<button class="more" id="more">Show ${Math.min(PAGE,list.length-shown)} more</button>`:"")
    :`<div class="list empty">No roles match these filters.</div>`;
  const m=$("more");if(m)m.onclick=()=>{shown+=PAGE;render()}}
function go(){localStorage.setItem(KEY,JSON.stringify(S));shown=PAGE;controls();render()}
$("q").value=S.q;$("loc").value=S.loc;
$("q").oninput=e=>{S.q=e.target.value;go()};$("loc").oninput=e=>{S.loc=e.target.value;go()};
$("age").onclick=e=>{const b=e.target.closest("button");if(b){S.age=+b.dataset.v;go()}};
$("fit").onclick=e=>{if(e.target.id=="fitb"){S.fit=!S.fit;go()}};
$("oldb").onclick=e=>{if(e.target.closest("#oldc")){S.old=!S.old;go()}};
$("reset").onclick=()=>{S=JSON.parse(JSON.stringify(def));$("q").value="";$("loc").value="";go()};
const gen=Date.parse(D.generated_at),nk=k=>D.companies.filter(c=>c.k==k).length;
const late=D.as_of&&!D.demo?(now-Date.parse(D.as_of))/day:0;
if(late>2){$("stale").hidden=false;$("stale").textContent=`Not up to date: these roles were last checked ${Math.floor(late)} days ago, so some may be gone.`}
$("sub").textContent=`${D.jobs.length.toLocaleString()} open roles at ${[[nk("funded"),"recently funded startup","s"],[nk("yc"),"Y Combinator compan","ies","y"],[nk("manual"),"compan","ies you added","y you added"]].filter(x=>x[0]).map(([n,a,many,one])=>n+" "+a+(n==1?one||"":many)).join(" + ")} · updated ${ago(gen)}${now-gen<day?" ("+new Date(gen).toLocaleTimeString([], {hour:"numeric",minute:"2-digit"})+")":""}${D.demo?" · sample data":""}`;
controls();render();
</script></body></html>
"""
