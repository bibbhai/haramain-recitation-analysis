"""
Build a standalone index.html dashboard from dashboard_data.json.
Self-contained (own light/dark theme + embedded data); Chart.js loads from CDN.
Re-run after gen_dashboard_data.py to keep the site in sync.

  python gen_dashboard_data.py && python build_site.py
"""
import json, os, sys
ROOT = os.path.dirname(os.path.abspath(__file__))
data = open(os.path.join(ROOT, "dashboard_data.json"), encoding="utf-8").read()

TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Haramain Recitation — 20 years of analysis</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.js"></script>
<style>
:root{--bg:#faf9f5;--surface:#ffffff;--surface2:#f1efe8;--text:#2c2c2a;--muted:#5f5e5a;--faint:#8a8980;--border:rgba(0,0,0,.12);--accent:#534ab7}
@media (prefers-color-scheme:dark){:root{--bg:#1f1e1c;--surface:#2a2926;--surface2:#33312d;--text:#e8e6df;--muted:#a9a89f;--faint:#7d7c74;--border:rgba(255,255,255,.12);--accent:#afa9ec}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;line-height:1.6;-webkit-font-smoothing:antialiased}
.wrap{max-width:1040px;margin:0 auto;padding:40px 24px 64px}
h1{font-size:30px;font-weight:600;margin:0 0 6px;letter-spacing:-.01em}
.sub{color:var(--muted);font-size:16px;margin:0 0 28px;max-width:62ch}
.metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:0 0 28px}
.metric{background:var(--surface2);border-radius:10px;padding:14px 16px}
.metric .l{font-size:13px;color:var(--muted)}.metric .v{font-size:24px;font-weight:600;margin-top:2px}
.tabbar{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 22px;border-bottom:1px solid var(--border);padding-bottom:12px}
.tabbtn{font-size:14px;padding:8px 16px;border:1px solid var(--border);border-radius:8px;background:transparent;color:var(--muted);cursor:pointer;font-family:inherit}
.tabbtn.active{background:var(--surface);color:var(--text);border-color:var(--accent)}
.tabbtn:hover{color:var(--text)}
.panel{display:none}.panel.active{display:block}
.card{background:var(--surface);border:1px solid var(--border);border-radius:14px;padding:20px 22px;margin:0 0 18px}
h2{font-size:19px;font-weight:600;margin:0 0 4px}
.lgnd{display:flex;flex-wrap:wrap;gap:16px;margin:6px 0 12px;font-size:13px;color:var(--muted)}
.lgnd span{display:flex;align-items:center;gap:6px}.sw{width:11px;height:11px;border-radius:3px;display:inline-block}
.hbar{height:9px;border-radius:2px;display:inline-block}
.note{font-size:13px;color:var(--faint);line-height:1.6;margin:12px 0 0}
.ctrl{display:flex;align-items:center;gap:10px;margin:18px 0 8px;flex-wrap:wrap}
.ctrl label{font-size:14px;color:var(--muted)}
select{font-family:inherit;font-size:14px;padding:7px 10px;border-radius:8px;border:1px solid var(--border);background:var(--surface);color:var(--text);min-width:200px}
footer{margin-top:40px;padding-top:20px;border-top:1px solid var(--border);font-size:13px;color:var(--faint);line-height:1.7}
footer a{color:var(--accent);text-decoration:none}
.cw{position:relative;width:100%}
</style>
</head>
<body>
<div class="wrap">
  <h1>Haramain recitation analysis</h1>
  <p class="sub">Twenty years of Qur'an recitation in the audible daily prayers at Masjid al-Ḥarām (Makkah) and Masjid an-Nabawī (Madinah), 2006–2026. Taraweeh and silent prayers excluded.</p>

  <div class="metrics">
    <div class="metric"><div class="l">Prayer events</div><div class="v">48,751</div></div>
    <div class="metric"><div class="l">Span</div><div class="v">2006–2026</div></div>
    <div class="metric"><div class="l">Imams</div><div class="v">28</div></div>
    <div class="metric"><div class="l">Free-choice daily</div><div class="v">35,870</div></div>
  </div>

  <div class="tabbar" id="tabbar">
    <button class="tabbtn active" data-t="overview">Overview</button>
    <button class="tabbtn" data-t="imams">Imams</button>
    <button class="tabbtn" data-t="surahs">Surahs</button>
    <button class="tabbtn" data-t="makki">Makki / Madani</button>
    <button class="tabbtn" data-t="themes">Themes</button>
    <button class="tabbtn" data-t="special">Special prayers</button>
  </div>

  <div class="panel active" id="p-overview">
    <div class="card"><h2>Coverage by year</h2>
      <p class="note" style="margin:0 0 14px">Audible daily prayers (Fajr, Maghrib, ʿIshāʾ) across both mosques — steady at ~2,280 events/year, so year-to-year comparisons are fair. 2026 is partial.</p>
      <div class="cw" style="height:260px"><canvas id="cOverview" role="img" aria-label="Events recorded per year"></canvas></div>
    </div>
  </div>

  <div class="panel" id="p-imams">
    <div class="card"><h2>Appearances by imam &amp; mosque</h2>
      <div class="lgnd"><span><span class="sw" style="background:#1D9E75"></span>Makkah</span><span><span class="sw" style="background:#7F77DD"></span>Madinah</span></div>
      <div class="cw" style="height:720px"><canvas id="cImamBar" role="img" aria-label="Total appearances per imam split by mosque"></canvas></div>
      <div class="ctrl"><label>Appearances over time</label><select id="imamSel"></select></div>
      <div class="cw" style="height:260px"><canvas id="cImamLine" role="img" aria-label="Selected imam appearances per year"></canvas></div>
      <p class="note">A generational shift: the 2007–2016 core (Hudaify, Budair, Aal Talib) gives way to Baleela, Dosary and Buʿayjaan in the recent decade.</p>
    </div>
  </div>

  <div class="panel" id="p-surahs">
    <div class="card"><h2>Most-recited surahs</h2>
      <div class="lgnd"><span><span class="sw" style="background:#378ADD"></span>Makki</span><span><span class="sw" style="background:#D85A30"></span>Madani</span></div>
      <div class="cw" style="height:440px"><canvas id="cSurahAll" role="img" aria-label="15 most-recited surahs colored by revelation place"></canvas></div>
      <div class="ctrl"><label>An imam's signature surahs</label><select id="surahImamSel"></select></div>
      <div class="cw" style="height:320px"><canvas id="cSurahImam" role="img" aria-label="Selected imam most-recited surahs"></canvas></div>
    </div>
  </div>

  <div class="panel" id="p-makki">
    <div class="card"><h2>Makki vs Madani</h2>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:20px;align-items:center">
        <div class="cw" style="height:230px"><canvas id="cMakkiDonut" role="img" aria-label="Recited surahs by Makki versus Madani"></canvas></div>
        <div id="makkiStats" style="font-size:14px"></div>
      </div>
      <div class="lgnd" style="margin-top:18px"><span><span class="sw" style="background:#378ADD"></span>Makki</span><span><span class="sw" style="background:#D85A30"></span>Madani</span></div>
      <div class="cw" style="height:220px"><canvas id="cMakkiPrayer" role="img" aria-label="Makki versus Madani share by prayer"></canvas></div>
      <p class="note">Recitation almost mirrors the Qur'an's composition (≈74% Makki). Madani surahs are slightly over-recited — the long Madani surahs are favoured for the lengthy Fajr standing, while Maghrib leans most Makki (short surahs).</p>
    </div>
  </div>

  <div class="panel" id="p-themes">
    <div class="card"><h2>Most-recited themes</h2>
      <div class="ctrl" style="margin-top:0"><button class="tabbtn active" id="mWt" style="font-size:13px">Length-weighted</button><button class="tabbtn" id="mPr" style="font-size:13px">Dominant theme</button></div>
      <div class="cw" style="height:470px"><canvas id="cThemeBar" role="img" aria-label="Most-recited Quranic themes"></canvas></div>
      <p class="note">Eschatology dominates: Resurrection &amp; Judgment is the single most-recited theme. Faith/Taqwā is the great <em>secondary</em> motif — pervasive across passages but rarely the main subject.</p>
    </div>
    <div class="card"><h2>Theme mix per year</h2>
      <div id="stackLgnd" class="lgnd"></div>
      <div class="cw" style="height:320px"><canvas id="cThemeStack" role="img" aria-label="Theme share per year, stable across two decades"></canvas></div>
      <p class="note">Each bar is one year's mix of dominant themes. The bands barely move in 20 years — the thematic profile of Haramain recitation is strikingly stable, not driven by current events.</p>
    </div>
  </div>

  <div class="panel" id="p-special">
    <div class="card"><h2>Special prayers</h2>
      <p class="note" style="margin:0 0 16px">Rarer prayers where the choice of recitation is most expressive — and a check on the data: these match established sunnah practice exactly.</p>
      <div id="specialWrap" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px"></div>
    </div>
  </div>

  <footer>
    <p>Data: daily recitation logs from <a href="http://www.haramain.info/">haramain.info</a> (2006–2026). Surah metadata from <a href="https://alquran.cloud/">alquran.cloud</a>. Theme tagging from the <a href="https://qul.tarteel.ai/">Quranic Universal Library</a> (Ayah Theme + Topics), classified into 18 headline themes. Scope: audible (jahrī) prayers only — Fajr, Maghrib, ʿIshāʾ, plus Jumuʿah/Eid/eclipse; Taraweeh and sunnah-fixed recitations excluded from free-choice analysis. Theme classification is an automated, validated first pass.</p>
  </footer>
</div>

<script>
const DATA=__DATA_JSON__;
const dark=matchMedia('(prefers-color-scheme: dark)').matches;
const muted=dark?'#a9a89f':'#5f5e5a', grid=dark?'rgba(255,255,255,.08)':'rgba(0,0,0,.07)';
Chart.defaults.color=muted; Chart.defaults.font.family="inherit"; Chart.defaults.font.size=12;
const BLUE='#378ADD',CORAL='#D85A30',TEAL='#1D9E75',PURPLE='#7F77DD';
const THC={3:'#7F77DD',2:'#378ADD',5:'#1D9E75',8:'#BA7517',4:'#D4537E',15:'#D85A30',7:'#639922',17:'#E24B4A'};
const TH8=[3,2,5,8,4,15,7,17], TH8C=['#7F77DD','#378ADD','#1D9E75','#BA7517','#D4537E','#D85A30','#639922','#E24B4A'];
const TNAME={2:'Prophethood',3:'Resurrection',4:'Unseen',5:'Narratives',7:'Worship',8:'Faith',15:'Disbelief',17:'Signs'};
const yrs=DATA.meta.years; const $=id=>document.getElementById(id);
const built={}; let charts={};

function buildOverview(){
  new Chart($('cOverview'),{type:'bar',data:{labels:yrs,datasets:[{data:yrs.map(y=>DATA.meta.perYear[y]),backgroundColor:PURPLE,borderRadius:3}]},
    options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false}},scales:{x:{grid:{display:false},ticks:{color:muted,maxRotation:45,autoSkip:false,font:{size:10}}},y:{grid:{color:grid},ticks:{color:muted}}}}});
}
function buildImams(){
  const im=DATA.imams;
  new Chart($('cImamBar'),{type:'bar',data:{labels:im.map(x=>x.name),datasets:[
    {label:'Makkah',data:im.map(x=>x.makkah),backgroundColor:TEAL,borderRadius:2},
    {label:'Madinah',data:im.map(x=>x.madinah),backgroundColor:PURPLE,borderRadius:2}]},
    options:{indexAxis:'y',responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false}},scales:{x:{stacked:true,grid:{color:grid},ticks:{color:muted}},y:{stacked:true,grid:{display:false},ticks:{color:muted}}}}});
  const sel=$('imamSel'); im.forEach((x,i)=>{const o=document.createElement('option');o.value=i;o.textContent=x.name;sel.appendChild(o);});
  charts.line=new Chart($('cImamLine'),{type:'line',data:{labels:yrs,datasets:[{data:im[0].byYear,borderColor:PURPLE,backgroundColor:'rgba(127,119,221,.14)',fill:true,tension:.3,pointRadius:2}]},
    options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false}},scales:{x:{grid:{display:false},ticks:{color:muted,font:{size:10}}},y:{grid:{color:grid},ticks:{color:muted},beginAtZero:true}}}});
  sel.onchange=()=>{charts.line.data.datasets[0].data=im[sel.value].byYear;charts.line.update();};
}
function buildSurahs(){
  const o=DATA.surahs.overall;
  new Chart($('cSurahAll'),{type:'bar',data:{labels:o.map(s=>s.name),datasets:[{data:o.map(s=>s.count),backgroundColor:o.map(s=>s.type==='Makki'?BLUE:CORAL),borderRadius:2}]},
    options:{indexAxis:'y',responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false}},scales:{x:{grid:{color:grid},ticks:{color:muted}},y:{grid:{display:false},ticks:{color:muted}}}}});
  const names=Object.keys(DATA.surahs.byImam), sel=$('surahImamSel');
  names.forEach(n=>{const op=document.createElement('option');op.value=n;op.textContent=n;sel.appendChild(op);});
  charts.si=new Chart($('cSurahImam'),{type:'bar',data:{labels:[],datasets:[{data:[],backgroundColor:PURPLE,borderRadius:2}]},
    options:{indexAxis:'y',responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false}},scales:{x:{grid:{color:grid},ticks:{color:muted}},y:{grid:{display:false},ticks:{color:muted}}}}});
  const upd=()=>{const d=DATA.surahs.byImam[sel.value];charts.si.data.labels=d.map(s=>s.name);charts.si.data.datasets[0].data=d.map(s=>s.count);charts.si.update();};
  sel.onchange=upd; upd();
}
function buildMakki(){
  const r=DATA.makki.recited, tot=r.Makki+r.Madani, mk=Math.round(100*r.Makki/tot);
  new Chart($('cMakkiDonut'),{type:'doughnut',data:{labels:['Makki','Madani'],datasets:[{data:[r.Makki,r.Madani],backgroundColor:[BLUE,CORAL],borderWidth:0}]},
    options:{responsive:true,maintainAspectRatio:false,cutout:'62%',plugins:{legend:{display:false}}}});
  const at=DATA.makki.availAyat, atot=at.Makki+at.Madani;
  $('makkiStats').innerHTML='<div style="font-size:26px;font-weight:600">'+mk+'% Makki <span style="color:'+muted+';font-size:15px;font-weight:400">/ '+(100-mk)+'% Madani</span></div>'+
    '<div style="color:'+muted+';margin-top:10px">Available in the Qur\'an: <b>'+Math.round(100*at.Makki/atot)+'%</b> Makki by length</div>'+
    '<div style="color:'+muted+';margin-top:4px">Madani is <b style="color:'+CORAL+'">over-recited</b> ~1.04× vs its share</div>';
  const P=DATA.makki.byPrayer, ord=['Fajr','Maghrib','Isha'];
  new Chart($('cMakkiPrayer'),{type:'bar',data:{labels:ord,datasets:[
    {label:'Makki',data:ord.map(p=>Math.round(100*P[p].Makki/(P[p].Makki+P[p].Madani))),backgroundColor:BLUE,borderRadius:2},
    {label:'Madani',data:ord.map(p=>Math.round(100*P[p].Madani/(P[p].Makki+P[p].Madani))),backgroundColor:CORAL,borderRadius:2}]},
    options:{indexAxis:'y',responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false}},scales:{x:{stacked:true,max:100,grid:{color:grid},ticks:{color:muted,callback:v=>v+'%'}},y:{stacked:true,grid:{display:false},ticks:{color:muted}}}}});
}
let themeMetric='ayahWt';
function drawThemeBar(){
  const m=[...DATA.themes.mostMentioned].sort((a,b)=>b[themeMetric]-a[themeMetric]);
  if(charts.tb)charts.tb.destroy();
  charts.tb=new Chart($('cThemeBar'),{type:'bar',data:{labels:m.map(t=>t.name),datasets:[{data:m.map(t=>t[themeMetric]),backgroundColor:m.map(t=>THC[t.id]||'#888780'),borderRadius:2}]},
    options:{indexAxis:'y',responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false},tooltip:{callbacks:{label:c=>c.raw+'%'}}},scales:{x:{grid:{color:grid},ticks:{color:muted,callback:v=>v+'%'}},y:{grid:{display:false},ticks:{color:muted,font:{size:11}}}}}});
}
function buildThemes(){
  drawThemeBar();
  $('stackLgnd').innerHTML=TH8.map((id,i)=>'<span><span class="sw" style="background:'+TH8C[i]+'"></span>'+TNAME[id]+'</span>').join('')+'<span><span class="sw" style="background:#888780"></span>Other</span>';
  const ds=TH8.map((id,i)=>({label:TNAME[id],backgroundColor:TH8C[i],data:yrs.map(y=>{const yy=DATA.themes.byYear[y];const tot=Object.values(yy).reduce((a,b)=>a+b,0);return Math.round(1000*(yy[id]||0)/tot)/10;})}));
  ds.push({label:'Other',backgroundColor:'#888780',data:yrs.map(y=>{const yy=DATA.themes.byYear[y];const tot=Object.values(yy).reduce((a,b)=>a+b,0);const shown=TH8.reduce((a,id)=>a+(yy[id]||0),0);return Math.round(1000*(tot-shown)/tot)/10;})});
  new Chart($('cThemeStack'),{type:'bar',data:{labels:yrs,datasets:ds},
    options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false},tooltip:{callbacks:{label:c=>c.dataset.label+': '+c.raw+'%'}}},scales:{x:{stacked:true,grid:{display:false},ticks:{color:muted,maxRotation:45,autoSkip:false,font:{size:9}}},y:{stacked:true,max:100,grid:{color:grid},ticks:{color:muted,callback:v=>v+'%'}}}}});
}
function buildSpecial(){
  const blocks=[['Eid prayer',DATA.special.eid],['Eclipse (kusūf)',DATA.special.eclipse],['Jumuʿah',DATA.special.jumuah]];
  $('specialWrap').innerHTML=blocks.map(b=>{const t=b[0],arr=b[1],mx=Math.max.apply(null,arr.map(a=>a.count));
    return '<div style="background:var(--surface2);border-radius:10px;padding:14px 16px"><div style="font-size:14px;font-weight:600;margin-bottom:12px">'+t+'</div>'+
      arr.map(a=>'<div style="margin:7px 0"><div style="display:flex;justify-content:space-between;font-size:12px;color:'+muted+'"><span>'+a.name+'</span><span>'+a.count+'</span></div><span class="hbar" style="width:'+Math.round(100*a.count/mx)+'%;background:'+TEAL+'"></span></div>').join('')+'</div>';}).join('');
}
const builders={overview:buildOverview,imams:buildImams,surahs:buildSurahs,makki:buildMakki,themes:buildThemes,special:buildSpecial};
function activate(t){
  document.querySelectorAll('.tabbtn[data-t]').forEach(b=>b.classList.toggle('active',b.dataset.t===t));
  document.querySelectorAll('.panel').forEach(p=>p.classList.toggle('active',p.id==='p-'+t));
  if(!built[t]){built[t]=1;builders[t]();}
}
document.querySelectorAll('.tabbtn[data-t]').forEach(b=>b.onclick=()=>activate(b.dataset.t));
$('mWt').onclick=()=>{themeMetric='ayahWt';$('mWt').classList.add('active');$('mPr').classList.remove('active');drawThemeBar();};
$('mPr').onclick=()=>{themeMetric='primary';$('mPr').classList.add('active');$('mWt').classList.remove('active');drawThemeBar();};
buildOverview(); built.overview=1;
</script>
</body>
</html>
"""

html = TEMPLATE.replace("__DATA_JSON__", data)
out = os.path.join(ROOT, "index.html")
open(out, "w", encoding="utf-8").write(html)
print("wrote", out, "(", len(html), "bytes )")
