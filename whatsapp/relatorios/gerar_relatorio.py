#!/usr/bin/env python3
"""Gera um relatório visual (HTML único) a partir de um JSON de especificação.

Uso: python3 gerar_relatorio.py spec.json saida.html

Blocos suportados (campo "type"): kpis, answers, funnel, donut, hbars, columns, compare,
semaforo, plano, table, details. Cada bloco aceita eyebrow/title/lead (uma linha de leitura).
Status: good | warn | crit | info.
"""
import json, sys
from pathlib import Path

CSS = r"""
:root{
  --bg:#f4f6f7; --surface:#fff; --ink:#18282b; --ink2:#46595c; --muted:#6f8386; --line:#dce4e5;
  --accent:__ACCENT__; --accent-soft:color-mix(in srgb,var(--accent) 14%,var(--surface));
  --band:color-mix(in srgb,var(--accent) 82%,#000);
  --r1:var(--accent); --r2:color-mix(in srgb,var(--accent) 76%,var(--surface)); --r3:color-mix(in srgb,var(--accent) 56%,var(--surface));
  --r4:color-mix(in srgb,var(--accent) 38%,var(--surface)); --r5:color-mix(in srgb,var(--accent) 22%,var(--surface));
  --good:#2f7d4f; --good-soft:#e2f2e7; --warn:#b26a00; --warn-soft:#fbf0dc; --crit:#c0392b; --crit-soft:#fbe7e5; --info:var(--accent); --info-soft:var(--accent-soft);
}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){color-scheme:dark;
  --bg:#0f1516; --surface:#172021; --ink:#e6eff0; --ink2:#b5c6c8; --muted:#8ba2a5; --line:#2a3a3c; --accent:__ACCENT_DARK__;
  --good:#7cc99a; --good-soft:#18301f; --warn:#e7b056; --warn-soft:#352a14; --crit:#f2877c; --crit-soft:#3a1c19;}}
:root[data-theme="dark"]{color-scheme:dark;
  --bg:#0f1516; --surface:#172021; --ink:#e6eff0; --ink2:#b5c6c8; --muted:#8ba2a5; --line:#2a3a3c; --accent:__ACCENT_DARK__;
  --good:#7cc99a; --good-soft:#18301f; --warn:#e7b056; --warn-soft:#352a14; --crit:#f2877c; --crit-soft:#3a1c19;}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-family:"Instrument Sans",system-ui,-apple-system,"Segoe UI",sans-serif;font-size:15px;line-height:1.5}
.mono{font-family:"IBM Plex Mono",ui-monospace,monospace;font-variant-numeric:tabular-nums}
h1,h2,h3{margin:0;line-height:1.2;text-wrap:balance}
.band{background:var(--band);color:#fff;padding:30px 16px 64px}
.band .in{max-width:1040px;margin:0 auto;display:flex;flex-direction:column;gap:10px}
.band .eb{font-size:12px;letter-spacing:.1em;text-transform:uppercase;opacity:.8;font-weight:600}
.band h1{font-size:clamp(26px,4.2vw,38px);font-weight:700}
.band .sub{opacity:.9;font-size:16px;max-width:60ch}
.band .meta{display:flex;flex-wrap:wrap;gap:8px;margin-top:6px}
.band .meta span{font-size:12.5px;background:rgba(255,255,255,.14);padding:4px 10px;border-radius:99px}
.main{max-width:1040px;margin:0 auto;padding:0 16px 64px;display:flex;flex-direction:column;gap:34px}
.sec{display:flex;flex-direction:column;gap:12px}
.sec>.eb{font-size:12px;letter-spacing:.09em;text-transform:uppercase;color:var(--muted);font-weight:600}
.sec>h2{font-size:21px;font-weight:650}
.sec>.lead{color:var(--ink2);font-size:14.5px;max-width:72ch}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}
.main>.sec:first-child .kpis{margin-top:-44px}
.kpi{background:var(--surface);border:1px solid var(--line);border-top:4px solid var(--c);border-radius:12px;padding:12px 14px;display:grid;grid-template-columns:1fr auto;gap:2px 8px;align-content:start}
.kpi .lbl{font-size:12px;color:var(--muted);font-weight:600;letter-spacing:.02em;grid-column:1/-1}
.kpi .val{font-family:"IBM Plex Mono",monospace;font-size:26px;font-weight:500;font-variant-numeric:tabular-nums;line-height:1.15}
.kpi .sub{font-size:12.5px;color:var(--ink2);grid-column:1}
.kpi .ring{grid-row:2/4;grid-column:2;align-self:center}
.kpi .bd{grid-column:1/-1;margin-top:4px;justify-self:start}
.st-good{--c:var(--good);--cs:var(--good-soft)}.st-warn{--c:var(--warn);--cs:var(--warn-soft)}.st-crit{--c:var(--crit);--cs:var(--crit-soft)}.st-info{--c:var(--info);--cs:var(--info-soft)}
.bd{display:inline-flex;align-items:center;gap:5px;font-size:11px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--c);background:var(--cs);padding:2px 8px 2px 6px;border-radius:99px;white-space:nowrap}
.bd i{display:inline-grid;place-items:center;width:14px;height:14px;border-radius:50%;background:var(--c);color:var(--surface);font-style:normal;font-size:10px;line-height:1}
.panel{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:14px 16px;display:flex;flex-direction:column;gap:10px;position:relative}
.panel h3{font-size:15px;font-weight:650}
.grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px}
.note{font-size:13px;color:var(--ink2)}
.answers{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px}
.ans{background:var(--surface);border:1px solid var(--line);border-left:5px solid var(--c);border-radius:12px;padding:12px 14px;display:flex;flex-direction:column;gap:2px}
.ans .q{font-size:12.5px;color:var(--muted);font-weight:600}
.ans .a{font-size:22px;font-weight:700;color:var(--c)}
.ans .d{font-size:13px;color:var(--ink2)}
.fun{display:flex;flex-direction:column;gap:2px}
.frow{display:grid;grid-template-columns:minmax(120px,230px) 1fr 92px;gap:10px;align-items:center;font-size:13.5px}
.frow .bar{height:22px;background:var(--accent-soft);border-radius:5px;overflow:hidden}
.frow .bar b{display:block;height:100%;background:var(--accent);border-radius:0 5px 5px 0}
.frow .v{text-align:right;font-family:"IBM Plex Mono",monospace;font-variant-numeric:tabular-nums}
.frow .v small{color:var(--muted);font-size:11.5px}
.drop{display:grid;grid-template-columns:minmax(120px,230px) 1fr;gap:10px;margin:0 0 2px}
.drop span{grid-column:2;font-size:11.5px;font-weight:700;color:var(--ink2);padding-left:6px}
.drop span.big{color:var(--crit)}
.dn{display:flex;gap:16px;align-items:center;flex-wrap:wrap}
.dn svg{flex:0 0 auto}
.lg{display:flex;flex-direction:column;gap:5px;font-size:13px;flex:1;min-width:150px}
.lg div{display:grid;grid-template-columns:12px 1fr auto;gap:8px;align-items:center}
.lg i{width:12px;height:12px;border-radius:3px;display:block}
.lg b{font-family:"IBM Plex Mono",monospace;font-weight:500}
.lg small{color:var(--muted)}
.hb{display:flex;flex-direction:column;gap:8px}
.hrow{display:grid;grid-template-columns:minmax(110px,44%) 1fr 62px;gap:10px;align-items:center;font-size:13px}
.hrow .tr{height:14px;background:var(--accent-soft);border-radius:4px;overflow:hidden}
.hrow .tr b{display:block;height:100%;background:var(--c);border-radius:0 4px 4px 0}
.hrow .v{text-align:right;font-family:"IBM Plex Mono",monospace;font-size:12.5px}
.cmp{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px}
.cmp .c{border:1px solid var(--line);border-top:4px solid var(--c);background:var(--surface);border-radius:12px;padding:14px 16px;display:flex;flex-direction:column;gap:4px}
.cmp .c .l{font-size:12.5px;color:var(--muted);font-weight:600}
.cmp .c .n{font-family:"IBM Plex Mono",monospace;font-size:34px;color:var(--c);font-weight:500}
.cmp .c .s{font-size:13px;color:var(--ink2)}
.sem{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px}
.sem .col{background:var(--surface);border:1px solid var(--line);border-top:4px solid var(--c);border-radius:12px;padding:12px 14px;display:flex;flex-direction:column;gap:8px}
.sem ul{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:8px}
.sem li{display:grid;grid-template-columns:1fr auto;gap:2px 8px;font-size:13.5px}
.sem li b{font-weight:600}
.sem li em{font-style:normal;font-family:"IBM Plex Mono",monospace;font-size:12.5px;color:var(--c);font-weight:600;background:var(--cs);padding:0 7px;border-radius:99px;align-self:start;white-space:nowrap}
.sem li span{grid-column:1/-1;color:var(--ink2);font-size:12.5px}
.pl{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px}
.pl .col{background:var(--surface);border:1px solid var(--line);border-top:4px solid var(--c);border-radius:12px;padding:12px 14px;display:flex;flex-direction:column;gap:8px}
.pl ol{margin:0;padding:0;list-style:none;display:flex;flex-direction:column;gap:9px;counter-reset:p}
.pl li{counter-increment:p;display:grid;grid-template-columns:24px 1fr;gap:8px;font-size:13.5px}
.pl li::before{content:counter(p);font-family:"IBM Plex Mono",monospace;color:var(--c);font-weight:600}
.pl li span{display:block;color:var(--ink2);font-size:12.5px}
.tbl{overflow-x:auto;background:var(--surface);border:1px solid var(--line);border-radius:12px}
table{border-collapse:collapse;width:100%;font-size:13.5px;min-width:480px}
th,td{text-align:left;padding:9px 12px;border-bottom:1px solid var(--line)}
th{font-size:11.5px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);font-weight:600}
tr:last-child td{border-bottom:0} td.n,th.n{text-align:right;white-space:nowrap;font-family:"IBM Plex Mono",monospace}
details{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:10px 16px}
details summary{cursor:pointer;font-weight:600;font-size:14px}
details .dt{padding-top:8px;display:flex;flex-direction:column;gap:8px;font-size:13.5px;color:var(--ink2)}
details ul{margin:0;padding-left:20px;display:flex;flex-direction:column;gap:5px}
.lgd{display:flex;flex-wrap:wrap;gap:6px 14px;font-size:12.5px;color:var(--ink2)}
.lgd i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px}
svg text{fill:var(--muted);font-family:"IBM Plex Mono",monospace;font-size:13px}
svg .grid{stroke:var(--line);stroke-width:1}
.tip{position:absolute;pointer-events:none;background:var(--ink);color:var(--bg);font-size:12px;padding:4px 8px;border-radius:6px;white-space:nowrap;z-index:5}
@media (max-width:560px){.frow{grid-template-columns:1fr 80px}.frow>span:first-child{grid-column:1/-1}.drop{grid-template-columns:1fr}.drop span{grid-column:1}.hrow{grid-template-columns:1fr 58px}.hrow>span:first-child{grid-column:1/-1}}
"""

JS = r"""
const S=JSON.parse(document.getElementById('spec').textContent);
const $=(t,a,...k)=>{const e=document.createElement(t);for(const[n,v]of Object.entries(a||{})){if(n==='html')e.innerHTML=v;else if(n==='class')e.className=v;else e.setAttribute(n,v)}k.flat().forEach(x=>x!=null&&e.append(x.nodeType?x:document.createTextNode(x)));return e};
const NS='http://www.w3.org/2000/svg';
const sv=(t,a,...k)=>{const e=document.createElementNS(NS,t);for(const[n,v]of Object.entries(a||{}))e.setAttribute(n,v);k.flat().forEach(x=>x!=null&&e.append(x.nodeType?x:document.createTextNode(x)));return e};
const BD={good:['✓','Positivo'],warn:['!','Atenção'],crit:['✕','Crítico'],info:['•','Ponto de partida']};
const COL={good:'var(--good)',warn:'var(--warn)',crit:'var(--crit)',info:'var(--info)'};
const RAMP=['var(--r1)','var(--r2)','var(--r3)','var(--r4)','var(--r5)'];
const fmt=n=>n.toLocaleString('pt-BR');
function badge(s,t){const b=BD[s]||BD.info;return $('span',{class:'bd st-'+s},$('i',{},b[0]),t||b[1])}
function ring(p,s){const r=20,C=2*Math.PI*r;return sv('svg',{class:'ring',width:54,height:54,viewBox:'0 0 54 54','aria-hidden':'true'},
 sv('circle',{cx:27,cy:27,r,fill:'none',stroke:'var(--line)','stroke-width':6}),
 sv('circle',{cx:27,cy:27,r,fill:'none',stroke:COL[s]||COL.info,'stroke-width':6,'stroke-linecap':'round','stroke-dasharray':`${C*Math.max(0.02,Math.min(1,p/100))} ${C}`,transform:'rotate(-90 27 27)'}))}
function head(b){return [b.eyebrow&&$('div',{class:'eb'},b.eyebrow),b.title&&$('h2',{},b.title),b.lead&&$('p',{class:'lead'},b.lead)]}
const R={};
R.kpis=b=>$('div',{class:'kpis'},b.items.map(k=>$('div',{class:'kpi st-'+(k.status||'info')},$('div',{class:'lbl'},k.label),$('div',{class:'val'},k.value),$('div',{class:'sub'},k.sub||''),k.ring!=null?ring(k.ring,k.status||'info'):null,k.badge===false?null:badge(k.status||'info',k.badgeText))));
R.answers=b=>$('div',{class:'answers'},b.items.map(a=>$('div',{class:'ans st-'+a.status},$('div',{class:'q'},a.q),$('div',{class:'a'},a.a),$('div',{class:'d'},a.d))));
R.funnel=b=>{const max=b.stages[0].value;let big=-1,bv=-1;b.stages.forEach((s,i)=>{if(i){const d=1-s.value/b.stages[i-1].value;if(d>bv){bv=d;big=i}}});
 const box=$('div',{class:'panel fun'});b.stages.forEach((s,i)=>{if(i){const d=Math.round((1-s.value/b.stages[i-1].value)*100);box.append($('div',{class:'drop'},$('span',{class:i===big?'big':''},'▼ −'+d+'% '+(i===big?'(maior perda)':''))))}
 box.append($('div',{class:'frow'},$('span',{},s.label),$('div',{class:'bar'},$('b',{style:`width:${Math.max(0.8,s.value/max*100)}%`})),$('span',{class:'v'},fmt(s.value),' ',$('small',{},Math.round(s.value/max*100)+'%'))))});
 if(b.note)box.append($('div',{class:'note'},b.note));return box};
R.donut=b=>{const p=$('div',{class:'panel'},b.name&&$('h3',{},b.name));const tot=b.segments.reduce((a,s)=>a+s.value,0);const r=54,C=2*Math.PI*r;let acc=0;
 const svg=sv('svg',{width:150,height:150,viewBox:'0 0 150 150',role:'img','aria-label':b.name||'Gráfico'},sv('circle',{cx:75,cy:75,r,fill:'none',stroke:'var(--line)','stroke-width':22}));
 b.segments.forEach((s,i)=>{const len=C*s.value/tot;svg.append(sv('circle',{cx:75,cy:75,r,fill:'none',stroke:s.status?COL[s.status]:RAMP[Math.min(i,4)],'stroke-width':22,'stroke-dasharray':`${Math.max(0,len-1.5)} ${C-Math.max(0,len-1.5)}`,'stroke-dashoffset':-acc,transform:'rotate(-90 75 75)'}));acc+=len});
 const cv=b.center?b.center.value:fmt(tot),cl=b.center?b.center.label:'total';svg.append(sv('text',{x:75,y:cv.length>4?74:73,'text-anchor':'middle',style:`font-size:${cv.length>4?17:24}px;fill:var(--ink)`},cv),sv('text',{x:75,y:90,'text-anchor':'middle',style:'font-size:9px'},cl.length>16?cl.slice(0,15)+'…':cl));
 const lg=$('div',{class:'lg'},b.segments.map((s,i)=>$('div',{},$('i',{style:`background:${s.status?COL[s.status]:RAMP[Math.min(i,4)]}`}),$('span',{},s.label),$('span',{},$('b',{},fmt(s.value)),' ',$('small',{},Math.round(s.value/tot*100)+'%')))));
 p.append($('div',{class:'dn'},svg,lg));if(b.note)p.append($('div',{class:'note'},b.note));return p};
R.hbars=b=>{const p=$('div',{class:'panel'},b.name&&$('h3',{},b.name));const hb=$('div',{class:'hb'});
 b.items.forEach(i=>{hb.append($('div',{class:'hrow st-'+(i.status||'info')},$('span',{},i.label),$('div',{class:'tr'},$('b',{style:`width:${Math.max(1,Math.min(100,i.pct))}%`})),$('span',{class:'v'},i.text||(i.pct+'%'))))});
 p.append(hb);if(b.legend)p.append($('div',{class:'lgd'},b.legend.map(l=>$('span',{},$('i',{style:`background:${COL[l[0]]}`}),l[1]))));if(b.note)p.append($('div',{class:'note'},b.note));return p};
R.columns=b=>{const p=$('div',{class:'panel'},b.name&&$('h3',{},b.name));const W=640,H=210,L=36,Rr=8,T=10,B=26;const all=b.series.flatMap(s=>s.values);const mx=Math.max(...all);
 const step=[1,2,5,10,20,50,100,200,500,1000].find(x=>mx/x<=4)||1000;const top=Math.ceil(mx/step)*step;const y=v=>T+(H-T-B)*(1-v/top);
 const svg=sv('svg',{viewBox:`0 0 ${W} ${H}`,role:'img','aria-label':b.name||'Gráfico'});for(let v=0;v<=top;v+=step){svg.append(sv('line',{class:'grid',x1:L,x2:W-Rr,y1:y(v),y2:y(v)}),sv('text',{x:L-6,y:y(v)+3,'text-anchor':'end'},fmt(v)))}
 const n=b.labels.length,gw=(W-L-Rr)/n,ns=b.series.length,bw=Math.min(34,gw*0.7/ns);const tip=$('div',{class:'tip',hidden:''});p.append(svg);
 b.labels.forEach((lb,i)=>{const gx=L+i*gw+(gw-bw*ns-3*(ns-1))/2;b.series.forEach((s,j)=>{const v=s.values[i];const x=gx+j*(bw+3);const t=y(v),base=H-B,r=Math.min(4,bw/2,Math.max(0,base-t)/2);
  if(v>0)svg.append(sv('path',{d:`M${x},${base} V${t+r} Q${x},${t} ${x+r},${t} H${x+bw-r} Q${x+bw},${t} ${x+bw},${t+r} V${base} Z`,fill:s.tone==='soft'?'var(--r4)':'var(--r1)'}));
  if(b.labelValues&&v>0)svg.append(sv('text',{x:x+bw/2,y:t-3,'text-anchor':'middle',style:'fill:var(--ink)'},fmt(v)))});
  svg.append(sv('text',{x:L+i*gw+gw/2,y:H-8,'text-anchor':'middle'},lb));
  const hit=sv('rect',{x:L+i*gw,y:T,width:gw,height:H-T-B,fill:'transparent'});hit.addEventListener('mousemove',e=>{const r=p.getBoundingClientRect();tip.hidden=false;tip.textContent=lb+' · '+b.series.map(s=>s.name+' '+fmt(s.values[i])).join(' · ');tip.style.left=Math.min(e.clientX-r.left+10,r.width-210)+'px';tip.style.top=(e.clientY-r.top-30)+'px'});hit.addEventListener('mouseleave',()=>tip.hidden=true);svg.append(hit)});
 p.append(tip);if(b.series.length>1)p.append($('div',{class:'lgd'},b.series.map(s=>$('span',{},$('i',{style:`background:${s.tone==='soft'?'var(--r4)':'var(--r1)'}`}),s.name))));if(b.note)p.append($('div',{class:'note'},b.note));return p};
R.compare=b=>$('div',{class:'cmp'},b.items.map(c=>$('div',{class:'c st-'+c.status},$('div',{class:'l'},c.label),$('div',{class:'n'},c.value),$('div',{class:'s'},c.sub||''))));
R.semaforo=b=>$('div',{class:'sem'},[['good','O que funciona'],['warn','Pontos de atenção'],['crit','Críticos']].filter(c=>(b[c[0]]||[]).length).map(c=>$('div',{class:'col st-'+c[0]},badge(c[0],c[1]),$('ul',{},b[c[0]].map(i=>$('li',{},$('b',{},i.t),i.n?$('em',{},i.n):$('span',{}),i.d?$('span',{},i.d):null))))));
R.plano=b=>$('div',{class:'pl'},b.cols.map(c=>$('div',{class:'col st-'+c.status},badge(c.status,c.title),$('ol',{},c.items.map(i=>$('li',{},$('div',{},$('b',{},i.t),i.d?$('span',{},i.d):null)))))));
R.table=b=>$('div',{class:'tbl'},$('table',{},$('thead',{},$('tr',{},b.head.map((h,i)=>$('th',{class:i?'n':''},h)))),$('tbody',{},b.rows.map(r=>$('tr',{},r.map((c,i)=>$('td',{class:i?'n':''},c)))))));
R.details=b=>$('details',{},$('summary',{},b.summary),$('div',{class:'dt',html:b.html}));
R.row=b=>$('div',{class:'grid2'},b.blocks.map(x=>R[x.type](x)));
const app=document.getElementById('app');
S.blocks.forEach(b=>{const s=$('section',{class:'sec'},head(b),R[b.type](b));app.append(s)});
"""

def tint(hexc):
    return hexc

def main(spec_path, out_path):
    spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    th = spec.get("theme", {})
    css = CSS.replace("__ACCENT__", th.get("accent", "#1f6f78")).replace("__ACCENT_DARK__", th.get("accent_dark", "#6fcad3"))
    meta = "".join(f"<span>{m}</span>" for m in spec.get("meta", []))
    data = json.dumps(spec, ensure_ascii=False).replace("</", "<\\/")
    html = f"""<title>{spec['title_tab']}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap">
<style>{css}</style>
<div class="band"><div class="in"><div class="eb">{spec['eyebrow']}</div><h1>{spec['title']}</h1><div class="sub">{spec.get('subtitle','')}</div><div class="meta">{meta}</div></div></div>
<div class="main" id="app"></div>
<script id="spec" type="application/json">{data}</script>
<script>{JS}</script>
"""
    Path(out_path).write_text(html, encoding="utf-8")
    print("ok", len(html))

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
