/* Dependency-free regression checks for browser event handlers. Not a rendering test. */
const assert=require("node:assert/strict");
const fs=require("node:fs");
const vm=require("node:vm");
const path=require("node:path");
const source=fs.readFileSync(path.join(__dirname,"assets/site.js"),"utf8");
const data=JSON.parse(fs.readFileSync(path.join(__dirname,"data/evidence.json"),"utf8"));
function run(inputs, payload){
  const nodes={};
  function el(name,value=""){
    const node={value,textContent:"",hidden:true,listeners:{},attrs:{},classList:{toggle(){},add(){},remove(){}},
      addEventListener(event,fn){this.listeners[event]=fn},
      setAttribute(k,v){this.attrs[k]=v},removeAttribute(k){delete this.attrs[k]}};
    nodes[name]=node;
    return node;
  }
  for(const [name,value] of Object.entries(inputs))el(name,value);
  el("page-data").textContent=JSON.stringify(payload);
  const document={querySelectorAll:()=>[],querySelector:()=>null,getElementById:name=>nodes[name]||null};
  vm.runInNewContext(source,{document,Intl,Math,Number});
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
