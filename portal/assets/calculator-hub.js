/* Hash navigation preserves deep links and input state; all tools remain visible without JS. */
(function(){
"use strict";
const catalog=document.getElementById("kalkulator-katalog");if(!catalog)return;
const panels=[...document.querySelectorAll("[data-calc-panel]")];
const links=[...catalog.querySelectorAll("[data-calc-link]")];
function show(id=location.hash.slice(1)){
 const selected=panels.find(p=>p.dataset.calcPanel===id||[...p.querySelectorAll("[id]")].some(el=>el.id===id));
 for(const panel of panels)panel.hidden=panel!==selected;
 for(const link of links){if(selected&&link.hash==="#"+selected.dataset.calcPanel)link.setAttribute("aria-current","true");else link.removeAttribute("aria-current");}
 return selected;
}
function follow(){
 const id=location.hash.slice(1);
 const selected=show(id);
 if(selected)requestAnimationFrame(()=>{if(location.hash.slice(1)===id){const target=document.getElementById(id);if(target)target.scrollIntoView({block:"start"});}});
}
document.addEventListener("click",event=>{
 const link=event.target.closest("[data-calc-link],.calc-back");
 if(!link||event.defaultPrevented||event.button!==0||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
 const id=link.hash.slice(1);
 const selected=show(id); // reveal the target before the browser follows the fragment
 const heading=(selected||catalog).querySelector("h2");
 if(heading){heading.setAttribute("tabindex","-1");heading.focus({preventScroll:true});}
});
window.addEventListener("hashchange",follow);follow();
})();
