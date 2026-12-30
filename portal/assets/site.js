"use strict";
document.querySelectorAll("[data-enhance]").forEach(el => { el.hidden = false; });
// Optional text enlargement. The site still supports native browser zoom and
// remains readable when storage is disabled or JavaScript is unavailable.
const textSizeButton = document.querySelector(".text-size");
if (textSizeButton) {
  const sizeKey = "handlova-text-size";
  let large = false;
  try { large = localStorage.getItem(sizeKey) === "large"; } catch (_) { /* file/offline/private context */ }
  function applyTextSize() {
    document.documentElement.dataset.textSize = large ? "large" : "normal";
    textSizeButton.setAttribute("aria-pressed", String(large));
  }
  applyTextSize();
  textSizeButton.addEventListener("click", () => {
    large = !large;
    applyTextSize();
    try { localStorage.setItem(sizeKey, large ? "large" : "normal"); } catch (_) { /* keep current page preference */ }
  });
}

const dataElement = document.getElementById("page-data");
const data = dataElement ? JSON.parse(dataElement.textContent) : null;
const fmt = new Intl.NumberFormat("sk-SK");
const euro = new Intl.NumberFormat("sk-SK", {style:"currency",currency:"EUR"});
const pct = n => new Intl.NumberFormat("sk-SK",{minimumFractionDigits:2,maximumFractionDigits:2}).format(n/100)+" %";
const set = (id, value) => {const e=document.getElementById(id);if(e)e.textContent=value;};
function marker(chart, index, length) {
  const node=document.querySelector("#"+chart+" .marker");
  if(node){const x=54+index/(length-1)*626;node.setAttribute("x1",x);node.setAttribute("x2",x);node.removeAttribute("hidden");}
}
if(data && data.projection){
  const scenario=document.getElementById("scenario");
  const year=document.getElementById("year");
  const occupancy=document.getElementById("occupancy");
  function update(){
    const row=data.projection[Number(year.value)-2026], idx=Number(scenario.value);
    set("year-value",year.value);set("projection-result",fmt.format(row[idx]));
    set("projection-delta",fmt.format(row[idx]-data.projection[0][idx])+" osôb od 1. 1. 2026");
    if(occupancy)set("housing-result",fmt.format(Math.ceil(row[idx]/Number(occupancy.value))));
    document.querySelectorAll("#scenario-chart polyline[data-series]").forEach(el=>{
      el.classList.toggle("selected",Number(el.dataset.series)===idx);
      el.classList.toggle("dim",Number(el.dataset.series)!==idx);
    });
    marker("scenario-chart",Number(year.value)-2026,data.projection.length);
  }
  if(scenario&&year){[scenario,year,occupancy].filter(Boolean).forEach(el=>el.addEventListener("input",update));update();}
}
if(data && data.finance){
  const year=document.getElementById("finance-year");
  const update=()=>{const r=data.finance.find(r=>r[0]===Number(year.value));
    set("fin-income",euro.format(r[1]/100));set("fin-expense",euro.format(r[2]/100));
    set("fin-balance",euro.format(r[3]/100));set("fin-current",euro.format(r[4]/100));
    marker("finance-chart",data.finance.indexOf(r),data.finance.length);};
  if(year){year.addEventListener("input",update);update();}
}
if(data && data.labour){
  const month=document.getElementById("labour-month");
  const update=()=>{const r=data.labour[Number(month.value)-1];
    set("labour-count",fmt.format(r[1]));set("labour-city",pct(r[2]));set("labour-district",pct(r[3]));
    set("labour-gap",new Intl.NumberFormat("sk-SK",{maximumFractionDigits:2}).format((r[2]-r[3])/100)+" p. b.");
    marker("labour-chart",Number(month.value)-1,data.labour.length);};
  if(month){month.addEventListener("input",update);update();}
}
const map=document.getElementById("boundary-map");
if(map){
  let view=[0,0,600,600], start=null, pointers=new Map(), pinch=null;
  const path=document.getElementById("boundary-path"), toggle=document.getElementById("boundary-toggle");
  function draw(){map.setAttribute("viewBox",view.join(" "));}
  function pointAt(clientX,clientY){let p=map.createSVGPoint();p.x=clientX;p.y=clientY;return p.matrixTransform(map.getScreenCTM().inverse());}
  function zoom(factor,x=view[0]+view[2]/2,y=view[1]+view[3]/2){
    const w=Math.min(900,Math.max(80,view[2]*factor));factor=w/view[2];
    view=[x+(view[0]-x)*factor,y+(view[1]-y)*factor,w,w];draw();
  }
  function reset(){view=[0,0,600,600];draw();}
  function select(){if(!toggle.checked){toggle.checked=true;path.removeAttribute("hidden");}
    path.classList.add("active");set("map-result","Handlová · obec 513997");}
  document.getElementById("map-plus").addEventListener("click",()=>zoom(1/1.18));
  document.getElementById("map-minus").addEventListener("click",()=>zoom(1.18));
  document.getElementById("map-reset").addEventListener("click",reset);
  toggle.addEventListener("change",()=>{path.toggleAttribute("hidden",!toggle.checked);set("map-result",toggle.checked?"Handlová · obec 513997":"Hranica je skrytá");});
  document.getElementById("map-search").addEventListener("submit",e=>{
    e.preventDefault();const q=document.getElementById("map-query").value.trim().toLocaleLowerCase("sk");
    if(["handlová","handlova","513997","handlová – obec"].includes(q)){reset();select();map.focus();}
    else set("map-result","Bez výsledku. Index obsahuje iba hranicu obce Handlová.");
  });
  let wheel=null, raf=0;
  map.addEventListener("wheel",e=>{if(document.activeElement!==map)return;e.preventDefault();const delta=e.deltaY*(e.deltaMode===1?16:e.deltaMode===2?map.clientHeight:1);
    wheel={delta:(wheel?wheel.delta:0)+delta,x:e.clientX,y:e.clientY};
    if(!raf)raf=requestAnimationFrame(()=>{const w=wheel;wheel=null;raf=0;const p=pointAt(w.x,w.y);zoom(Math.exp(Math.max(-.35,Math.min(.35,w.delta*.002))),p.x,p.y);});
  },{passive:false});
  map.addEventListener("dblclick",e=>{const p=pointAt(e.clientX,e.clientY);zoom(1/1.18,p.x,p.y);});
  map.addEventListener("keydown",e=>{if(e.key==="+"||e.key==="="){e.preventDefault();zoom(1/1.18);}
    else if(e.key==="-"){e.preventDefault();zoom(1.18);}
    else if(e.key==="Enter"){e.preventDefault();select();}
    else if(["ArrowLeft","ArrowRight","ArrowUp","ArrowDown"].includes(e.key)){e.preventDefault();
      view[0]+=({ArrowLeft:-1,ArrowRight:1}[e.key]||0)*view[2]*.08;
      view[1]+=({ArrowUp:-1,ArrowDown:1}[e.key]||0)*view[3]*.08;draw();}});
  map.addEventListener("pointerdown",e=>{
    if(e.pointerType==="mouse")map.focus({preventScroll:true});
    pointers.set(e.pointerId,{x:e.clientX,y:e.clientY});
    map.setPointerCapture(e.pointerId);if(pointers.size===1){start={x:e.clientX,y:e.clientY,moved:false};map.classList.add("dragging");}
    if(pointers.size===2){start=null;const [a,b]=[...pointers.values()];pinch={d:Math.hypot(a.x-b.x,a.y-b.y)};}
  });
  map.addEventListener("pointermove",e=>{
    if(!pointers.has(e.pointerId))return;pointers.set(e.pointerId,{x:e.clientX,y:e.clientY});
    if(pointers.size===2&&pinch){const [a,b]=[...pointers.values()];const d=Math.hypot(a.x-b.x,a.y-b.y);const p=pointAt((a.x+b.x)/2,(a.y+b.y)/2);
      if(d>0&&pinch.d>0)zoom(pinch.d/d,p.x,p.y);pinch.d=d;return;}
    if(start){const dx=e.clientX-start.x,dy=e.clientY-start.y;
      // Preserve ordinary page scrolling over the map on touchscreens. A
      // deliberate horizontal drag activates map panning; pinch remains separate.
      if(e.pointerType==="touch"&&!start.touchPan){
        if(Math.abs(dx)<8||Math.abs(dx)<=Math.abs(dy))return;
        start.touchPan=true;
      }
      const rect=map.getBoundingClientRect();
      if(Math.abs(dx)+Math.abs(dy)>1)start.moved=true;
      const scale=view[2]/Math.min(rect.width,rect.height);view[0]-=dx*scale;view[1]-=dy*scale;draw();start.x=e.clientX;start.y=e.clientY;}
  });
  function stop(e){pointers.delete(e.pointerId);if(e.type==="pointerup"&&start&&!start.moved&&e.target===path)select();start=null;pinch=null;map.classList.remove("dragging");}
  map.addEventListener("pointerup",stop);map.addEventListener("pointercancel",stop);
  path.addEventListener("click",()=>{if(toggle.checked)select();});
}

const radarQuery = document.getElementById("radar-query");
if (radarQuery) {
  const topic = document.getElementById("radar-topic");
  const source = document.getElementById("radar-source");
  const priority = document.getElementById("radar-priority");
  const reset = document.getElementById("radar-reset");
  const exportButton = document.getElementById("radar-export");
  const empty = document.getElementById("radar-empty");
  const filters = [radarQuery, topic, source, priority].filter(Boolean);
  const entries = [...document.querySelectorAll("[data-radar-lead]")];
  const normalize = value => value.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLocaleLowerCase("sk");
  const indexed = entries.map(entry => ({entry, text: normalize(entry.textContent)}));
  const update = () => {
    const terms = normalize(radarQuery.value.trim()).split(/\s+/).filter(Boolean);
    let count = 0;
    for (const {entry, text} of indexed) {
      const match = (!topic.value || entry.dataset.topic.split("|").includes(topic.value)) &&
        (!source.value || entry.dataset.source === source.value) &&
        (!priority || !priority.value || entry.dataset.priority === priority.value) &&
        terms.every(term => text.includes(term));
      entry.hidden = !match;
      if (match) count++;
    }
    set("radar-count", count + " z " + entries.length + " záznamov");
    if (reset) reset.disabled = !filters.some(filter => filter.value);
    if (exportButton) exportButton.disabled = count === 0;
    if (empty) empty.hidden = count !== 0;
  };
  radarQuery.addEventListener("input", update);
  topic.addEventListener("change", update);
  source.addEventListener("change", update);
  if (priority) priority.addEventListener("change", update);
  if (reset) reset.addEventListener("click", () => {
    filters.forEach(filter => { filter.value = ""; });
    update();
    radarQuery.focus();
  });
  // Spreadsheet-safe, UTF-8 CSV using the currently visible, unreviewed signals.
  // Quote delimiters/newlines and neutralize formula-like external text.
  function csvCell(value) {
    let text = String(value ?? "");
    if (/^[\s\uFEFF]*[=+@-]|^[\t\r\n]/u.test(text)) text = "'" + text;
    return '"' + text.replace(/"/g, '""') + '"';
  }
  if (exportButton) exportButton.addEventListener("click", () => {
    const rows = entries.filter(entry => !entry.hidden);
    if (!rows.length) return;
    const records = [["Názov", "Zdroj", "Oblasti", "Priorita", "Prvý záchyt (UTC)",
      "Posledný záchyt (UTC)", "Číslo predpisu", "Vyhlásené", "Sledované vzťahy", "Ďalšie citácie", "Odkaz", "Stav"]];
    for (const entry of rows) {
      const d = entry.dataset;
      const link = entry.querySelector("strong a[href]");
      records.push([d.title, d.sourceName, d.topic.split("|").join(", "),
        d.priority === "high" ? "Prednostne preveriť" : "Na preverenie",
        d.firstSeen, d.lastSeen, d.actId, d.publicationDate, d.lawRelations, d.lawMentions, link ? link.getAttribute("href") : "", "Neoverený odkaz"]);
    }
    const csv = "\uFEFF" + records.map(row => row.map(csvCell).join(";")).join("\r\n") + "\r\n";
    const url = URL.createObjectURL(new Blob([csv], {type:"text/csv;charset=utf-8"}));
    const a = document.createElement("a");
    a.href = url;
    a.download = "handlova-2040-legislativne-signaly.csv";
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });
  update();
}

// Search results, bookmarks and existing dashboard links may target a closed
// evidence record. Reveal the record before scrolling; don't change its status.
function revealEvidenceFragment() {
  const target = document.getElementById(location.hash.slice(1));
  if (!target || !target.matches('details[data-project],details[data-grant],details.review-detail,details#loan-options')) return;
  target.open = true;
  requestAnimationFrame(() => {
    if (location.hash.slice(1) === target.id) target.scrollIntoView({block: 'start'});
  });
}
if (typeof window !== 'undefined') {
  window.addEventListener('hashchange', revealEvidenceFragment);
  revealEvidenceFragment();
}
