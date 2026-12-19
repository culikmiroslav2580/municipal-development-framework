/* Hash navigation keeps existing direct links; no JS means all tools remain visible. */
(function(){
"use strict";
const catalog=document.getElementById("kalkulator-katalog");if(!catalog)return;
const panels=[...document.querySelectorAll("[data-calc-panel]")];
const links=[...catalog.querySelectorAll("[data-calc-link]")];
function show(){
 const id=location.hash.slice(1);
 const selected=panels.find(p=>p.dataset.calcPanel===id||[...p.querySelectorAll("[id]")].some(el=>el.id===id));
 for(const panel of panels)panel.hidden=panel!==selected;
 for(const link of links){if(selected&&link.hash==="#"+selected.dataset.calcPanel)link.setAttribute("aria-current","true");else link.removeAttribute("aria-current");}
 if(selected)requestAnimationFrame(()=>{const target=document.getElementById(id);if(target)target.scrollIntoView({block:"start"});});
}
window.addEventListener("hashchange",show);show();
})();
