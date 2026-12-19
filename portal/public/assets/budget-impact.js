/* Historical figures: phase 4 audit, 2025 current budget including RO.
 * All future inputs are explicitly user assumptions; no statutory DPFO/debt calculation. */
(function(){
"use strict";
const BASE=Object.freeze({"year":2025,"revenue":1756233007,"expense":1690296447,"dpfo":624295233,"debt":54270089,"population":15595});
const POP=[[2026,15595,15595,15595],[2027,15443,15430,15398],[2028,15291,15265,15201],[2029,15139,15100,15004],[2030,14987,14935,14807],[2031,14835,14770,14610],[2032,14683,14605,14413],[2033,14531,14440,14216],[2034,14379,14275,14019],[2035,14227,14110,13822],[2036,14075,13945,13625],[2037,13923,13780,13428],[2038,13771,13615,13231],[2039,13619,13450,13034],[2040,13467,13285,12837]];
const DEFAULT=Object.freeze({year:2040,population:2,dpfoGrowth:0,otherGrowth:0,costGrowth:0,variableShare:0,wageShare:0,wageGrowth:0,energyShare:0,energyGrowth:0,dpfoShare:0,investment:0,grant:0,principal:0,interest:0});
const rates=["dpfoGrowth","otherGrowth","costGrowth","wageGrowth","energyGrowth"];
const shares=["variableShare","wageShare","energyShare","dpfoShare"];
const moneyFields=["investment","grant","principal","interest"];
function parse(s){if(typeof s!=="string"||!/^[-+]?\d+(?:[.,]\d{1,2})?$/.test(s.trim()))return null;const n=Number(s.trim().replace(",","."));return Number.isFinite(n)?n:null;}
function valid(p){
 if(![2027,2030,2035,2040].includes(p.year)||![1,2,3].includes(p.population))return "Vyberte rok a populačný scenár.";
 if(rates.some(k=>!Number.isFinite(p[k])||p[k]<-20||p[k]>30))return "Zadajte všetky ročné zmeny od −20 do +30 %.";
 if(shares.some(k=>!Number.isFinite(p[k])||p[k]<0||p[k]>100)||p.wageShare+p.energyShare>100)return "Podiely musia byť 0 až 100 %; mzdy a energie spolu najviac 100 %.";
 if(moneyFields.some(k=>!Number.isFinite(p[k])||p[k]<0||p[k]>1e9))return "Zadajte všetky sumy od 0 do 1 miliardy EUR.";
 return null;
}
function simulate(p){
 const error=valid(p);if(error)return {error};
 const annual=[];let debt=BASE.debt,gap=0;
 const grow=(rate,n)=>Math.pow(1+rate/100,n);
 const scaled=(share,ratio)=>1-share/100+share/100*ratio;
 for(const pop of POP){
  const year=pop[0];if(year>p.year)break;
  const n=year-BASE.year,people=pop[p.population],ratio=people/BASE.population;
  const dpfo=Math.round(BASE.dpfo*grow(p.dpfoGrowth,n)*scaled(p.dpfoShare,ratio));
  const other=Math.round((BASE.revenue-BASE.dpfo)*grow(p.otherGrowth,n));
  const costFactor=scaled(p.variableShare,ratio);
  const wage=Math.round(BASE.expense*p.wageShare/100*grow(p.wageGrowth,n)*costFactor);
  const energy=Math.round(BASE.expense*p.energyShare/100*grow(p.energyGrowth,n)*costFactor);
  const rest=Math.round(BASE.expense*(1-(p.wageShare+p.energyShare)/100)*grow(p.costGrowth,n)*costFactor);
  const revenue=dpfo+other,expense=wage+energy+rest+Math.round(p.interest*100);
  const balance=revenue-expense,principal=Math.min(debt,Math.round(p.principal*100));
  debt-=principal;
  const cash=balance+Math.round(p.grant*100)-Math.round(p.investment*100)-principal;
  gap+=Math.max(0,-cash);
  if(![revenue,expense,balance,cash,gap,debt].every(Number.isSafeInteger))return {error:"Scenár prekračuje rozsah výpočtu."};
  annual.push({year,people,revenue,expense,balance,cash,gap,debt,principal});
 }
 return {annual,last:annual[annual.length-1]};
}
const api={BASE,POP,DEFAULT,parse,valid,simulate};
if(typeof module!=="undefined"&&module.exports)module.exports=api;
if(typeof document==="undefined")return;
const root=document.getElementById("budget-impact");if(!root)return;
const inputs=[...root.querySelectorAll("[data-budget-field]")];
const money=new Intl.NumberFormat("sk-SK",{style:"currency",currency:"EUR"});
const num=new Intl.NumberFormat("sk-SK");
function table(target,rows){
 const body=root.querySelector(target);body.replaceChildren();
 for(const row of rows){const tr=document.createElement("tr");for(const v of row){const td=document.createElement("td");td.textContent=v;tr.append(td);}body.append(tr);}
}
function update(){
 const p=Object.fromEntries(inputs.map(input=>[input.dataset.budgetField,parse(input.value)]));
 const r=simulate(p),status=root.querySelector("[data-budget-status]");
 for(const el of root.querySelectorAll("[data-budget-total]"))el.textContent=r.error?"—":money.format(r.last[el.dataset.budgetTotal]/100);
 if(r.error){status.textContent=r.error;table("[data-budget-compare]",[]);table("[data-budget-years]",[]);return;}
 status.textContent="Scenár pre rok "+p.year+" · "+(r.last.cash<0?"Ročný nedostatok financovania":"Ročné saldo po investíciách nie je záporné")+". Nie je to rozpočtové rozhodnutie.";
 table("[data-budget-compare]",["Nižší úbytok","Referenčný","Vyšší úbytok"].map((name,i)=>{const a=simulate({...p,population:i+1}).last;return [name,num.format(a.people),money.format(a.balance/100),money.format(a.cash/100)];}));
 table("[data-budget-years]",r.annual.map(a=>[a.year,num.format(a.people),...["revenue","expense","balance","cash"].map(k=>money.format(a[k]/100))]));
}
root.addEventListener("input",update);root.addEventListener("change",update);
root.querySelector("[data-budget-reset]").addEventListener("click",()=>{for(const input of inputs)input.value=String(DEFAULT[input.dataset.budgetField]);update();});
root.querySelector("[data-budget-controls]").hidden=false;update();
})();
