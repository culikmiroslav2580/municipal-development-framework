/* Municipal home-care provider budget model; statutory monthly ceilings only.
 * Sources: Act 406/2025, time version 2027-01-01, and MPSVR PPO amount page.
 * No individual entitlement calculation, no personal data. All money in cents.
 */
(function () {
  "use strict";
  const caps=Object.freeze({I:23650,II:47300,III:61700,IV:85850,V:103850,mixedIV:9000,mixedV:27000});
  const LIMIT=10000000000; // EUR 100 million per annual input
  const monthlyLimit=10000000; // EUR 100 thousand per person/month
  const valid=(n,min,max)=>Number.isSafeInteger(n)&&n>=min&&n<=max;
  function moneyInput(v,max=LIMIT){
    if(typeof v!=="string"||!/^\d{1,9}(?:[.,]\d{1,2})?$/.test(v.trim()))return null;
    const [whole,fraction=""]=v.trim().replace(",",".").split(".");
    const n=Number(whole)*100+Number(fraction.padEnd(2,"0"));
    return valid(n,0,max)?n:null;
  }
  function count(v,min,max){
    return typeof v==="string"&&/^\d+$/.test(v.trim())&&valid(Number(v),min,max)?Number(v):null;
  }
  function cohort(r){
    if(!valid(r.people,1,10000)||!valid(r.months,1,12))return {error:"Zadajte počet osôb a mesiacov (1–12)."};
    if(!valid(r.bill,0,monthlyLimit)||!valid(r.allocation,0,monthlyLimit)||!valid(r.own,0,monthlyLimit))return {error:"Doplňte všetky mesačné sumy vrátane nuly, ak je doložená."};
    let ppo,cap=null;
    if(r.mode==="manual"){
      if(r.allocation>r.bill)return {error:"Ručne zadaná úhrada z PPO nesmie prekročiť účtovanú úhradu."};
      ppo=r.allocation;
    }else if(Object.prototype.hasOwnProperty.call(caps,r.mode)){
      cap=caps[r.mode];
      if(r.allocation>cap)return {error:"Nedostupná časť PPO presahuje mesačný limit."};
      ppo=Math.min(r.bill,cap-r.allocation);
    }else return {error:"Vyberte režim starostlivosti."};
    if(r.own>r.bill-ppo)return {error:"Vlastná úhrada prijímateľa nesmie presiahnuť zvyšok po PPO."};
    const personMonths=r.people*r.months;
    return {cap,ppoMonthly:ppo,personMonths,ppo:ppo*personMonths,own:r.own*personMonths,
      unpaid:(r.bill-ppo-r.own)*personMonths,billed:r.bill*personMonths};
  }
  function annual(b,rows){
    const keys=["cost26","fees26","np26","other26","cost27","other27","state27"];
    if(!keys.every(k=>valid(b[k],0,LIMIT)))return {error:"Doplňte všetky ročné rozpočtové vstupy; chýbajúca suma nie je nula."};
    if(!Array.isArray(rows)||rows.length>50)return {error:"Maximálne 50 skupín."};
    const details=rows.map(cohort);
    if(details.some(r=>r.error))return {details,error:"Doplňte alebo opravte všetky skupiny."};
    const sum=k=>details.reduce((s,r)=>s+r[k],0);
    const ppo=sum("ppo"),own=sum("own"),unpaid=sum("unpaid"),billed=sum("billed"),personMonths=sum("personMonths");
    const revenue26=b.fees26+b.np26+b.other26,revenue27=ppo+own+b.other27+b.state27;
    const gap26=b.cost26-revenue26,gap27=b.cost27-revenue27,delta=gap27-gap26;
    if(![ppo,own,unpaid,billed,revenue26,revenue27,gap26,gap27,delta].every(Number.isSafeInteger))return {details,error:"Prekročený bezpečný rozsah výpočtu."};
    return {details,ppo,own,unpaid,billed,personMonths,revenue26,revenue27,gap26,gap27,delta,state27:b.state27};
  }
  const api={caps,moneyInput,cohort,annual};
  if(typeof module!=="undefined"&&module.exports)module.exports=api;
  if(typeof document==="undefined")return;
  const root=document.getElementById("ppo-impact");
  if(!root)return;
  const rows=root.querySelector("[data-ppo-rows]"),template=root.querySelector("template");
  const format=new Intl.NumberFormat("sk-SK",{style:"currency",currency:"EUR"});
  const euro=n=>format.format(n/100);
  const field=(node,name)=>node.querySelector('[data-ppo-field="'+name+'"]');
  const val=(node,name)=>field(node,name).value;
  function update(){
    const nodes=[...rows.querySelectorAll("fieldset")];
    const budget=Object.fromEntries(["cost26","fees26","np26","other26","cost27","other27","state27"].map(k=>[k,moneyInput(val(root,k))]));
    const inputs=nodes.map(n=>({mode:val(n,"mode"),people:count(val(n,"people"),1,10000),months:count(val(n,"months"),1,12),
      bill:moneyInput(val(n,"bill"),monthlyLimit),allocation:moneyInput(val(n,"allocation"),monthlyLimit),own:moneyInput(val(n,"own"),monthlyLimit)}));
    const result=annual(budget,inputs);
    nodes.forEach((node,i)=>{
      const r=inputs[i],d=cohort(r);
      node.querySelector("legend").textContent="Skupina prijímateľov "+(i+1);
      node.querySelector("[data-ppo-allocation-label]").textContent=r.mode==="manual"?"Očakávaná úhrada z PPO u obce (€/os./mes.)":"Nedostupná časť limitu PPO (€/os./mes.)";
      node.querySelector("[data-ppo-row-result]").textContent=d.error||("Modelová úhrada z PPO: "+euro(d.ppoMonthly)+" / os. / mes.; ročne "+euro(d.ppo)+".");
    });
    for(const k of ["gap26","gap27","delta","ppo","own","unpaid","revenue26","revenue27","state27"]){
      root.querySelector('[data-ppo-total="'+k+'"]').textContent=result.error?"—":euro(result[k]);
    }
    root.querySelector("[data-ppo-person-months]").textContent=result.error?"—":String(result.personMonths);
    root.querySelector("[data-ppo-status]").textContent=result.error||"Kladný rozdiel znamená vyššiu potrebu krytia z rozpočtu obce, záporný nižšiu. Výsledok nie je rozhodnutie o nároku.";
    root.querySelector("[data-ppo-add]").disabled=nodes.length>=50;
  }
  function add(){if(rows.children.length<50){rows.append(template.content.cloneNode(true));update();}}
  root.addEventListener("input",update);
  root.addEventListener("change",update);
  root.addEventListener("click",event=>{
    const button=event.target.closest("button");
    if(!button)return;
    if(button.hasAttribute("data-ppo-add")){add();rows.lastElementChild.querySelector("select").focus();}
    if(button.hasAttribute("data-ppo-remove")){button.closest("fieldset").remove();update();root.querySelector("[data-ppo-add]").focus();}
  });
  add();root.querySelector("[data-ppo-controls]").hidden=false;
})();
