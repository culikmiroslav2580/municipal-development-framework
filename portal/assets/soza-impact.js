/* SOZA C.2.4.6–8 (2026) versus proposed C.2.2.6 (2027).
 * Factual extracts only; no municipal budget or attendance data is inferred.
 */
(function () {
  "use strict";
  const tariffs = Object.freeze({
    current: {year:2026, status:"platný", effective:"2026-01-01",
      source:"https://www.soza.sk/storage/Dokumenty%20-%20Pouzivatelia/Organizujem%20podujatie/Sadzobnik%20autorskych_odmien_podujatia_2026_compressed.pdf",
      rules:{
        festivalLive:{percent:12,city:135,village:90,unit:"deň"},
        festivalRecorded:{percent:14,city:135,village:90,unit:"deň"},
        concert:{percent:12,city:70,village:45,unit:"hodina"},
        recorded:{percent:14,city:50,village:33,unit:"hodina"}
      }},
    proposed: {year:2027, status:"návrh", proposedEffective:"2027-01-01",
      source:"https://www.soza.sk/storage/Sadzobniky/N%C3%A1vrh%20Sadzobn%C3%ADka%20podujatia%202027_web.pdf",
      smallLimit:4000, population:[{max:500,fee:45},{max:1500,fee:90},{max:5000,fee:135},{max:Infinity,fee:180}],
      cost:[{max:12000,bp:480,fixed:36},{max:50000,bp:420,fixed:108},{max:Infinity,bp:400,fixed:208}]}
  });
  const MAX_EUR=10000000;
  function integer(v,min,max) {
    return typeof v==="number" && Number.isSafeInteger(v) && v>=min && v<=max;
  }
  function cents(v) {
    if(typeof v!=="string" || !/^\d{1,8}(?:[.,]\d{1,2})?$/.test(v.trim())) return null;
    const [whole,fraction=""]=v.trim().replace(",",".").split(".");
    const result=Number(whole)*100+Number(fraction.padEnd(2,"0"));
    return integer(result,0,MAX_EUR*100)?result:null;
  }
  function count(v,min,max) {
    return typeof v==="string" && /^\d+$/.test(v.trim()) && integer(Number(v),min,max)?Number(v):null;
  }
  function estimate(row,municipality) {
    if(!integer(row.count,1,10000)) return {error:"Zadajte počet podujatí (1 až 10 000)."};
    if(row.kind==="manual") {
      if(!integer(row.manual2026,0,MAX_EUR*100)||!integer(row.manual2027,0,MAX_EUR*100)) return {error:"Zadajte obidve vlastné odmeny v EUR bez DPH."};
      return {net2026:row.manual2026,net2027:row.manual2027,method2026:"Vlastný vstup",method2027:"Vlastný vstup"};
    }
    const rules=tariffs.current.rules;
    if(!Object.prototype.hasOwnProperty.call(rules,row.kind)) return {error:"Vyberte podporovaný typ podujatia."};
    if(!["city","village"].includes(municipality.type)) return {error:"Vyberte mesto alebo obec."};
    if(!integer(row.creative,0,MAX_EUR)||!integer(row.sound,0,MAX_EUR)) return {error:"Zadajte kreatívne náklady aj ozvučenie v celých EUR bez DPH (aj nulu, ak je doložená)."};
    if(!integer(row.units,1,366)) return {error:"Zadajte počet celých tarifných dní/hodín (1 až 366)."};
    const r=rules[row.kind];
    const minimum=r[municipality.type]*row.units*100;
    const percentage=(row.creative+row.sound)*r.percent;
    const net2026=Math.max(minimum,percentage);
    const proposal=tariffs.proposed;
    let net2027,method2027;
    if(row.creative<=proposal.smallLimit){
      if(!integer(municipality.population,1,10000000)) return {error:"Pri nákladoch do 4 000 EUR zadajte počet obyvateľov."};
      const band=proposal.population.find(b=>municipality.population<=b.max);
      net2027=band.fee*100;
      method2027="Podľa počtu obyvateľov";
    } else {
      const band=proposal.cost.find(b=>row.creative<=b.max);
      net2027=Math.round(row.creative*band.bp/100)+band.fixed*100;
      method2027=(band.bp/100).toLocaleString("sk-SK")+" % + "+band.fixed+" €";
    }
    return {net2026,net2027,method2026:r.percent+" % alebo minimum "+r[municipality.type]+" €/"+
      r.unit+" (vyššia suma)",method2027};
  }
  function annual(rows,municipality) {
    if(!rows.length) return {error:"Pridajte aspoň jednu skupinu podujatí."};
    const details=rows.map(row=>estimate(row,municipality));
    if(details.some(r=>r.error)) return {details,error:"Doplňte všetky skupiny; neúplné údaje sa nepovažujú za nulu."};
    const net2026=details.reduce((s,r,i)=>s+r.net2026*rows[i].count,0);
    const net2027=details.reduce((s,r,i)=>s+r.net2027*rows[i].count,0);
    if(!Number.isSafeInteger(net2026)||!Number.isSafeInteger(net2027)) return {details,error:"Suma prekračuje rozsah výpočtu."};
    return {details,net2026,net2027,delta:net2027-net2026,percent:net2026?100*(net2027-net2026)/net2026:null};
  }
  const api={tariffs,cents,count,estimate,annual};
  if(typeof module!=="undefined"&&module.exports) module.exports=api;
  if(typeof document==="undefined") return;
  const root=document.getElementById("soza-impact");
  if(!root) return;
  const rows=root.querySelector("[data-soza-rows]");
  const template=root.querySelector("template");
  const money=new Intl.NumberFormat("sk-SK",{style:"currency",currency:"EUR"});
  const percent=new Intl.NumberFormat("sk-SK",{maximumFractionDigits:2});
  const field=(node,name)=>node.querySelector('[data-field="'+name+'"]');
  const val=(node,name)=>field(node,name).value;
  const show=(node,selector,visible)=>{
    node.querySelectorAll(selector).forEach(el=>{
      el.hidden=!visible;
      el.querySelectorAll("input,select").forEach(input=>input.disabled=!visible);
    });
  };
  function readRow(node){
    return {kind:val(node,"kind"),count:count(val(node,"count"),1,10000),
      creative:count(val(node,"creative"),0,MAX_EUR),sound:count(val(node,"sound"),0,MAX_EUR),
      units:count(val(node,"units"),1,366),manual2026:cents(val(node,"manual2026")),
      manual2027:cents(val(node,"manual2027"))};
  }
  function update(){
    const nodes=[...rows.querySelectorAll("fieldset")];
    const municipality={type:val(root,"type"),population:count(val(root,"population"),1,10000000)};
    const input=nodes.map(readRow);
    const result=annual(input,municipality);
    nodes.forEach((node,i)=>{
      const row=input[i],r=result.details&&result.details[i];
      node.querySelector("legend").textContent="Skupina podujatí "+(i+1);
      const manual=row.kind==="manual";
      show(node,"[data-auto]",!manual);show(node,"[data-manual]",manual);
      node.querySelector("[data-unit]").textContent=tariffs.current.rules[row.kind]?.unit==="hodina"?
        "Celé tarifné hodiny na podujatie (2026)":"Celé tarifné dni na podujatie (2026)";
      node.querySelector("[data-row-result]").textContent=!r||r.error?(r?.error||""):
        "Za jedno podujatie bez DPH: "+money.format(r.net2026/100)+" (2026; "+r.method2026+") → "+
        money.format(r.net2027/100)+" (2027; "+r.method2027+").";
    });
    const output=(name,value)=>root.querySelector('[data-total="'+name+'"]').textContent=value;
    output("2026",result.error?"—":money.format(result.net2026/100));
    output("2027",result.error?"—":money.format(result.net2027/100));
    output("delta",result.error?"—":money.format(result.delta/100));
    output("percent",result.error||result.percent===null?"—":percent.format(result.percent)+" %");
    root.querySelector("[data-soza-status]").textContent=result.error||
      "Podmienený ročný rozdiel, pred zľavami a bez DPH; nie faktúra ani rozpočet mesta.";
  }
  function add(){
    if(rows.children.length>=50) return;
    rows.append(template.content.cloneNode(true));update();
  }
  root.addEventListener("input",update);
  root.addEventListener("change",update);
  root.addEventListener("click",event=>{
    const button=event.target.closest("button");
    if(!button) return;
    if(button.hasAttribute("data-soza-add")) {add();rows.lastElementChild.querySelector("select").focus();}
    if(button.hasAttribute("data-soza-remove")){
      button.closest("fieldset").remove();update();root.querySelector("[data-soza-add]").focus();
    }
  });
  add();
  root.querySelector("[data-soza-controls]").hidden=false;
})();
