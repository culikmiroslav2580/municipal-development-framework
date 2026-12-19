/* Historical figures: phase 4 audit, 2025 current budget including RO.
 * All future inputs are explicitly user assumptions; loan model and conditional statutory screen. */
(function(){
"use strict";
const BASE=Object.freeze({"year":2025,"revenue":1756233007,"expense":1690296447,"dpfo":624295233,"debt":54270089,"population":15595});
const POP=[[2026,15595,15595,15595],[2027,15443,15430,15398],[2028,15291,15265,15201],[2029,15139,15100,15004],[2030,14987,14935,14807],[2031,14835,14770,14610],[2032,14683,14605,14413],[2033,14531,14440,14216],[2034,14379,14275,14019],[2035,14227,14110,13822],[2036,14075,13945,13625],[2037,13923,13780,13428],[2038,13771,13615,13231],[2039,13619,13450,13034],[2040,13467,13285,12837]];
// City current grants are an identified subset of consolidated current receipts.
const CURRENT_GRANTS = 841274310;
const BASE_INTEREST = 4666473;
// MF SR, municipality 513997. Both releases include prior-year settlement.
const MF_DPFO = Object.freeze({2026: 687023100, 2027: 712152600});
const DEFAULT = Object.freeze({
 year: 2040, population: 2, dpfoGrowth: 2, otherGrowth: 2, grantGrowth: 2,
 costGrowth: 2, variableShare: 10, wageShare: 45, wageGrowth: 3,
 energyShare: 8, energyGrowth: 2, dpfoShare: 66.9,
 investment: 253444.40, grant: 93529.31, principal: 0, interest: 0,
 loanAmount: 0, loanYear: 2027, loanRate: 0, loanTerm: 10
});
// Illustrative nominal assumptions, deliberately editable. No probabilities.
const PRESETS = Object.freeze({
 optimistic: {...DEFAULT, population: 1, dpfoGrowth: 3, otherGrowth: 3, grantGrowth: 3},
 reference: DEFAULT,
 pessimistic: {...DEFAULT, population: 3, dpfoGrowth: 1, otherGrowth: 1,
               grantGrowth: 1, wageGrowth: 4, energyGrowth: 4, costGrowth: 3},
 stress: {...DEFAULT, population: 3, dpfoGrowth: 0, otherGrowth: 0, grantGrowth: 0,
          wageGrowth: 5, energyGrowth: 7, costGrowth: 4, grant: 0}
});
const rates=["dpfoGrowth","otherGrowth","grantGrowth","costGrowth","wageGrowth","energyGrowth"];
const shares=["variableShare","wageShare","energyShare","dpfoShare"];
const moneyFields=["investment","grant","principal","interest","loanAmount"];
function parse(s){if(typeof s!=="string"||!/^[-+]?\d+(?:[.,]\d{1,2})?$/.test(s.trim()))return null;const n=Number(s.trim().replace(",","."));return Number.isFinite(n)?n:null;}
function valid(p){
 if(![2027,2030,2035,2040].includes(p.year)||![1,2,3].includes(p.population))return "Vyberte rok a populačný scenár.";
 if(rates.some(k=>!Number.isFinite(p[k])||p[k]<-20||p[k]>30))return "Zadajte všetky ročné zmeny od −20 do +30 %.";
 if(shares.some(k=>!Number.isFinite(p[k])||p[k]<0||p[k]>100)||p.wageShare+p.energyShare>100)return "Podiely musia byť 0 až 100 %; mzdy a energie spolu najviac 100 %.";
 if(moneyFields.some(k=>!Number.isFinite(p[k])||p[k]<0||p[k]>1e9))return "Zadajte všetky sumy od 0 do 1 miliardy EUR.";
 if(!Number.isInteger(p.loanYear)||p.loanYear<2026||p.loanYear>2040||!Number.isInteger(p.loanTerm)||p.loanTerm<1||p.loanTerm>40||!Number.isFinite(p.loanRate)||p.loanRate<0||p.loanRate>30)return "Úver: rok 2026–2040, splatnosť 1–40 rokov, úrok 0–30 %.";
 if(p.loanAmount>0&&(p.loanYear>p.year||p.loanAmount>Math.max(0,p.investment-p.grant)))return "Úver čerpajte do vybraného roka a najviac do nepokrytej investície v roku čerpania.";
 return null;
}
function loanSchedule(amount,year,rate,term){
 const rows=[];let remaining=Math.round(amount*100);const initial=remaining;
 for(let i=0;i<term&&remaining>0;i++){const principal=i===term-1?remaining:Math.min(remaining,Math.floor(initial/term));const interest=Math.round(remaining*rate/100);remaining-=principal;rows.push({year:year+i,draw:i===0?initial:0,principal,interest,remaining});}
 return rows;
}
function legalScreen(p,loan){
 const keys=["prior","deductions","debt","service"];
 if(keys.some(k=>!Number.isFinite(p[k])||p[k]<0||p[k]>1e9)||p.prior<=0||p.prior<=p.deductions)return null;
 const prior=Math.round(p.prior*100),deductions=Math.round(p.deductions*100),debt=Math.round(p.debt*100)+loan.draw,service=Math.round(p.service*100)+loan.principal+loan.interest,adjusted=prior-deductions;
 if(adjusted<=0)return null;
 return {debtPct:100*debt/prior,servicePct:100*service/adjusted,debtRoom:Math.floor(prior*60/100)-debt,serviceRoom:Math.floor(adjusted*25/100)-service,within:debt*100<=prior*60&&service*100<=adjusted*25,band:debt*100>=prior*60?"60 % a viac":debt*100>=prior*58?"58 až menej než 60 %":debt*100>=prior*50?"50 až menej než 58 %":"Pod 50 %"};
}
function simulate(inputs){
 // Callers using the old input schema applied otherGrowth to current grants.
 const p = {grantGrowth: inputs.otherGrowth, ...inputs};
 const error=valid(p);if(error)return {error};
 const annual=[];let debt=BASE.debt,gap=0;
 const schedule=loanSchedule(p.loanAmount,p.loanYear,p.loanRate,p.loanTerm);let newDebt=0;
 const grow=(rate,n)=>Math.pow(1+rate/100,n);
 const scaled=(share,ratio)=>1+(ratio-1)*share/100;
 const operatingBase = BASE.expense - BASE_INTEREST;
 const wageBase = Math.round(operatingBase * p.wageShare / 100);
 const energyBase = Math.min(operatingBase - wageBase, Math.round(operatingBase * p.energyShare / 100));
 const otherBase = BASE.revenue - BASE.dpfo - CURRENT_GRANTS;
 for(const [index, pop] of POP.entries()){
  const year=pop[0];if(year>p.year)break;
  const n=year-BASE.year,people=pop[p.population];
  // MF anchor already incorporates the legal distribution. Scale only its future path.
  const priorPeople = POP[Math.max(index-1, 0)][p.population];
  const dpfo = MF_DPFO[year] ?? Math.round(MF_DPFO[2027] * grow(p.dpfoGrowth, year-2027)
      * scaled(p.dpfoShare, priorPeople/BASE.population));
  const other = Math.round(otherBase * grow(p.otherGrowth,n));
  const currentGrants = Math.round(CURRENT_GRANTS * grow(p.grantGrowth,n));
  const costFactor=scaled(p.variableShare,people/BASE.population);
  const wage=Math.round(wageBase * grow(p.wageGrowth,n)*costFactor);
  const energy=Math.round(energyBase * grow(p.energyGrowth,n)*costFactor);
  const rest=Math.round((operatingBase-wageBase-energyBase)*grow(p.costGrowth,n)*costFactor);
  const loan=schedule.find(x=>x.year===year)||{draw:0,principal:0,interest:0,remaining:newDebt};newDebt=loan.remaining;
  // Explicit sensitivity proxy on opening original debt, independent of price growth.
  const oldInterest = Math.round(BASE_INTEREST * debt / BASE.debt) + Math.round(p.interest*100);
  const revenue=dpfo+other+currentGrants,expense=wage+energy+rest+oldInterest+loan.interest;
  const balance=revenue-expense,principal=Math.min(debt,Math.round(p.principal*100));
  debt-=principal;
  const cash=balance+Math.round(p.grant*100)-Math.round(p.investment*100)-principal+loan.draw-loan.principal;
  gap+=Math.max(0,-cash);
  if(![revenue,expense,balance,cash,gap,debt,newDebt].every(Number.isSafeInteger))return {error:"Scenár prekračuje rozsah výpočtu."};
  annual.push({year,people,dpfo,other,currentGrants,wage,energy,rest,oldInterest,revenue,expense,balance,cash,gap,debt,principal,newDebt,totalDebt:debt+newDebt,loanDraw:loan.draw,loanPrincipal:loan.principal,loanInterest:loan.interest});
 }
 return {annual,last:annual[annual.length-1],schedule};
}
const api={BASE,POP,DEFAULT,PRESETS,MF_DPFO,parse,valid,simulate,loanSchedule,legalScreen};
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
 const legalInputs=Object.fromEntries([...root.querySelectorAll("[data-legal-field]")].map(x=>[x.dataset.legalField,parse(x.value)]));
 const legal=root.querySelector("[data-legal-result]");
 const loan=r.error?null:r.schedule[0]||{draw:0,principal:0,interest:0};
 const check=(!loan||![2026,2027].includes(p.loanYear))?null:legalScreen(legalInputs,loan);
 legal.textContent=check?(check.within?"Oba číselné limity vychádzajú v rozsahu.":"Aspoň jeden číselný limit je prekročený.")+" Dlh "+check.debtPct.toFixed(2)+" %, splátky "+check.servicePct.toFixed(2)+" %. Pásmo: "+check.band+". Rezerva k 60 %: "+money.format(check.debtRoom/100)+"; k 25 %: "+money.format(check.serviceRoom/100)+". Výsledok nie je súhlas s úverom.":"Nevyhodnotené: vyplňte doložené základne a záväzky pre rok čerpania 2026 alebo 2027; budúce právne znenie nepredpokladáme.";
 table("[data-loan-years]",r.error?[]:r.schedule.map(a=>[a.year,...["draw","principal","interest","remaining"].map(k=>money.format(a[k]/100))]));
 for(const el of root.querySelectorAll("[data-budget-total]"))el.textContent=r.error?"—":money.format(r.last[el.dataset.budgetTotal]/100);
 if(r.error){status.textContent=r.error;table("[data-budget-compare]",[]);table("[data-budget-years]",[]);return;}
 status.textContent="Scenár pre rok "+p.year+" · "+(r.last.cash<0?"Ročný nedostatok financovania":"Ročné saldo po investíciách nie je záporné")+". Nie je to rozpočtové rozhodnutie.";
 table("[data-budget-compare]",["Nižší úbytok","Referenčný","Vyšší úbytok"].map((name,i)=>{const a=simulate({...p,population:i+1}).last;return [name,num.format(a.people),money.format(a.dpfo/100),money.format(a.expense/100),money.format(a.balance/100),money.format(a.cash/100)];}));
 table("[data-budget-years]",r.annual.map(a=>[a.year,num.format(a.people),...["dpfo","currentGrants","other","revenue","expense","balance","cash"].map(k=>money.format(a[k]/100))]));
}
const preset = root.querySelector("[data-budget-preset]");
function applyPreset(name){
 const values = PRESETS[name];
 for(const input of inputs)input.value=String(values[input.dataset.budgetField]);
 preset.value=name;
 update();
}
root.addEventListener("input",event=>{
 if(event.target.matches("[data-budget-field]"))preset.value="custom";
 update();
});
root.addEventListener("change",event=>{
 if(event.target===preset && PRESETS[preset.value])applyPreset(preset.value);
 else update();
});
root.querySelector("[data-budget-reset]").addEventListener("click",()=>{
 for(const input of root.querySelectorAll("[data-legal-field]"))input.value="";
 applyPreset("reference");
});
root.querySelector("[data-budget-controls]").hidden=false;
applyPreset("reference");
})();
