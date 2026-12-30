(function(){"use strict";const root=document.getElementById("kalendar");if(!root)return;
const rows=[...root.querySelectorAll("[data-calendar-event]")],kind=root.querySelector("#calendar-kind"),period=root.querySelector("#calendar-period"),month=root.querySelector("#calendar-month"),reset=root.querySelector("#calendar-reset"),empty=root.querySelector("#calendar-empty");
function today(){const parts=new Intl.DateTimeFormat("en-CA",{timeZone:"Europe/Bratislava",year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date());const d=Object.fromEntries(parts.map(p=>[p.type,p.value]));return d.year+"-"+d.month+"-"+d.day;}
function update(){const now=Date.parse(today()+"T00:00:00Z");let n=0;for(const r of rows){const days=(Date.parse(r.dataset.date+"T00:00:00Z")-now)/86400000;const visible=(!kind.value||r.dataset.kind===kind.value)&&(!month.value||r.dataset.date.startsWith(month.value))&&(period.value==="all"||(days>=0&&(period.value!=="30"||days<=30)));r.hidden=!visible;if(visible)n++;const s=r.querySelector("[data-calendar-days]");s.textContent=days<0?"Dátum uplynul":days===0?"Dnes":"O "+days+" dní";s.classList.toggle("calendar-soon",days>=0&&days<=14);}root.querySelector("#calendar-count").textContent=n+" z "+rows.length+" termínov";reset.disabled=!kind.value&&!month.value&&period.value==="all";empty.hidden=n!==0;}
root.querySelector("[data-calendar-controls]").hidden=false;root.addEventListener("change",update);reset.addEventListener("click",()=>{kind.value=month.value="";period.value="all";update();kind.focus();});
// An explicit link to an earlier dated record is not an assertion that it is
// upcoming or overdue. Reveal the stored event and keep the normal default for
// visits to the calendar itself.
function followEvent(){
  const target=rows.find(row=>location.hash==="#"+row.id);
  if(!target)return;
  if(target.hidden){kind.value="";period.value="all";month.value="";update();}
  requestAnimationFrame(()=>{if(location.hash==="#"+target.id)target.scrollIntoView({block:"start"});});
}
update();followEvent();window.addEventListener("hashchange",followEvent);})();
