/* Dependency-free regression checks for browser event handlers. Not a rendering test. */
const assert=require("node:assert/strict");
const fs=require("node:fs");
const vm=require("node:vm");
const path=require("node:path");
const source=fs.readFileSync(path.join(__dirname,"assets/site.js"),"utf8");
const data=JSON.parse(fs.readFileSync(path.join(__dirname,"data/evidence.json"),"utf8"));
function run(inputs, payload, radarEntries=[], extras={}){
  const nodes={};
  function el(name,value=""){
    const node={value,textContent:"",hidden:true,listeners:{},attrs:{},classList:{toggle(){},add(){},remove(){}},
      addEventListener(event,fn){this.listeners[event]=fn},focus(){this.focused=true},
      setAttribute(k,v){this.attrs[k]=v},removeAttribute(k){delete this.attrs[k]}};
    nodes[name]=node;
    return node;
  }
  for(const [name,value] of Object.entries(inputs))el(name,value);
  el("page-data").textContent=JSON.stringify(payload);
  const document={querySelectorAll:selector=>selector==="[data-radar-lead]"?radarEntries:[],querySelector:()=>null,getElementById:name=>nodes[name]||null};
  Object.assign(document,extras.document);
  vm.runInNewContext(source,{Intl,Math,Number,...extras,document});
  return nodes;
}
let n=run({scenario:"2",year:"2040",occupancy:"2.5","year-value":"","projection-result":"","projection-delta":"","housing-result":""},{projection:data.projection});
const compact=x=>x.replace(/\s/g,"");
assert.equal(compact(n["projection-result"].textContent),"13285");
assert.equal(compact(n["housing-result"].textContent),"5314");
n.scenario.value="3";n.scenario.listeners.input();
assert.equal(compact(n["projection-result"].textContent),"12837");
n.year.value="2026";n.year.listeners.input();
assert.equal(compact(n["projection-result"].textContent),"15595");
n=run({"finance-year":"2025","fin-income":"","fin-expense":"","fin-balance":"","fin-current":""},{finance:data.finance});
n["finance-year"].value="2024";n["finance-year"].listeners.input();
assert.ok(compact(n["fin-current"].textContent).includes("10921,90"));
n=run({"labour-month":"12","labour-count":"","labour-city":"","labour-district":"","labour-gap":""},{labour:data.labour});
assert.equal(n["labour-count"].textContent,"727");
n["labour-month"].value="1";n["labour-month"].listeners.input();
assert.equal(compact(n["labour-city"].textContent),"5,58%");
console.log("PASS: scenario, year, occupancy, finance and labour event logic");

const radarEntries=[
  {dataset:{topic:"Kultúra",source:"soza",priority:"high"},textContent:"Autorské odmeny SOZA"},
  {dataset:{topic:"Sociálne služby",source:"mpsvr",priority:"review"},textContent:"Príspevok na pomoc"},
];
n=run({"radar-query":"","radar-topic":"","radar-source":"","radar-priority":"","radar-count":""},{},radarEntries);
assert.equal(n["radar-count"].textContent,"2 z 2 záznamov");
n["radar-query"].value="autorske";n["radar-query"].listeners.input();
assert.equal(radarEntries[0].hidden,false);assert.equal(radarEntries[1].hidden,true);
n["radar-source"].value="mpsvr";n["radar-source"].listeners.change();
assert.equal(n["radar-count"].textContent,"0 z 2 záznamov");
n["radar-query"].value="";n["radar-query"].listeners.input();
assert.equal(n["radar-count"].textContent,"1 z 2 záznamov");
console.log("PASS: radar text, category and source filter logic");

n["radar-source"].value="";n["radar-source"].listeners.change();
n["radar-priority"].value="high";n["radar-priority"].listeners.change();
assert.equal(radarEntries[0].hidden,false);assert.equal(radarEntries[1].hidden,true);
n["radar-priority"].value="review";n["radar-priority"].listeners.change();
assert.equal(radarEntries[0].hidden,true);assert.equal(radarEntries[1].hidden,false);
console.log("PASS: priority filter");

const exported=[];
const link=url=>({getAttribute:()=>url});
const exportRows=[
  {dataset:{topic:"Kultúra|Financie",source:"soza",priority:"high",
     title:' =HYPERLINK("malicious";"test")',sourceName:"SOZA",
     firstSeen:"2026-12-19T00:00:00Z",lastSeen:"2026-12-20T00:00:00Z"},
   textContent:"Návrh odmeny pre obce",querySelector:()=>link("https://example.org/a")},
  {dataset:{topic:"Sociálne služby",source:"mpsvr",priority:"review",
     title:'Príspevok; na "pomoc"',sourceName:"MPSVR",
     firstSeen:"2026-12-19T00:00:00Z",lastSeen:"2026-12-21T00:00:00Z"},
   textContent:"Príspevok na pomoc",querySelector:()=>link("https://example.org/b")},
];
let clicked=0, revoked=0;
n=run({"radar-query":"","radar-topic":"","radar-source":"","radar-priority":"",
  "radar-count":"","radar-reset":"","radar-export":"","radar-empty":""},{},exportRows,{
    Blob:class {constructor(parts){exported.push(parts.join(""));}},
    URL:{createObjectURL:()=>"blob:test",revokeObjectURL:()=>revoked++},
    setTimeout:fn=>fn(),
    document:{createElement:()=>({click(){clicked++},remove(){}}),body:{appendChild(){}}}
});
assert.equal(n["radar-reset"].disabled,true);
assert.equal(n["radar-export"].disabled,false);
n["radar-query"].value="obce   navrh";n["radar-query"].listeners.input();
assert.equal(n["radar-count"].textContent,"1 z 2 záznamov");
n["radar-topic"].value="Financie";n["radar-topic"].listeners.change();
assert.equal(n["radar-count"].textContent,"1 z 2 záznamov");
n["radar-export"].listeners.click();
assert.equal(clicked,1);assert.equal(revoked,1);
assert.ok(exported[0].startsWith('\uFEFF"Názov";"Zdroj"'));
assert.ok(exported[0].includes('"\' =HYPERLINK(""malicious"";""test"")"'));
assert.ok(exported[0].includes('"https://example.org/a";"Neoverený odkaz"'));
assert.ok(!exported[0].includes("https://example.org/b"));
n["radar-source"].value="mpsvr";n["radar-source"].listeners.change();
assert.equal(n["radar-empty"].hidden,false);
assert.equal(n["radar-export"].disabled,true);
n["radar-export"].listeners.click();assert.equal(clicked,1);
n["radar-reset"].listeners.click();
assert.equal(n["radar-count"].textContent,"2 z 2 záznamov");
assert.equal(n["radar-empty"].hidden,true);
assert.equal(n["radar-query"].focused,true);
assert.equal(n["radar-reset"].disabled,true);
n["radar-export"].listeners.click();
assert.ok(exported[1].includes('"Príspevok; na ""pomoc"""'));
assert.ok(exported[1].includes('"Sociálne služby"'));
console.log("PASS: multi-term search, combined filters, reset, empty state and spreadsheet-safe filtered CSV");
