/* Offline progressive enhancement; source data is never modified. */
(function(){
  "use strict";
  const root=document.getElementById("monitor-projektov");
  if(!root)return;
  const query=root.querySelector("#project-query"), signal=root.querySelector("#project-signal"), area=root.querySelector("#project-area");
  const rows=[...root.querySelectorAll("[data-project]")];
  const reset=root.querySelector("#project-reset"), empty=root.querySelector("#project-empty");
  const normalize=s=>s.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().trim();
  function update(){
    let count=0;
    for(const row of rows){
      const visible=(!signal.value||row.dataset.signal===signal.value)&&(!area.value||row.dataset.area===area.value)&&normalize(row.textContent).includes(normalize(query.value));
      row.hidden=!visible;
      if(visible)count++;
    }
    root.querySelector("#project-count").textContent=count+" z "+rows.length+" záznamov";
    reset.disabled=!query.value&&!signal.value&&!area.value;
    empty.hidden=count!==0;
  }
  query.addEventListener("input",update);
  signal.addEventListener("change",update);
  area.addEventListener("change",update);
  reset.addEventListener("click",()=>{
    query.value=signal.value=area.value="";
    update();
    query.focus();
  });
  update();
})();
