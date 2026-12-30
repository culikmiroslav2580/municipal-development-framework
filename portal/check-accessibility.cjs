/* Automated accessibility smoke test, not a WCAG certification.
   axe-core is a dev-only dependency; nothing is loaded from the network. */
const {chromium}=require("playwright");
const assert=require("node:assert/strict");
const path=require("node:path");
const {pathToFileURL}=require("node:url");
const axe=require.resolve("axe-core/axe.min.js");
const base=pathToFileURL(path.resolve(__dirname,"public")+"/").href;
const pages=["index","analytika","demografia","financie","byvanie","uzemie","praca","strategia","legislativa","kalkulacky","metodika","vyhladavanie"];
const tags=["wcag2a","wcag2aa","wcag21a","wcag21aa"];
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM||undefined,args:["--no-sandbox"]});
  let checked=0, incomplete=0;
  try{
    for(const width of [390,1440]){
      const context=await browser.newContext({viewport:{width,height:844},offline:true});
      const page=await context.newPage();
      async function audit(label){
        await page.addScriptTag({path:axe});
        const result=await page.evaluate(tags=>axe.run({runOnly:{type:"tag",values:tags}}),tags);
        const violations=result.violations.map(v=>({
          rule:v.id, nodes:v.nodes.map(n=>({target:n.target,summary:n.failureSummary})),
        }));
        assert.deepEqual(violations,[],label+" at "+width+"px");
        incomplete+=result.incomplete.reduce((n,r)=>n+r.nodes.length,0);
        checked++;
      }
      for(const name of pages){
        await page.goto(base+name+".html");
        await audit(name);
      }
      for(const id of ["soza-impact","ppo-impact","budget-impact"]){
        await page.goto(base+"kalkulacky.html#"+id);
        await page.locator("#"+id).waitFor({state:"visible"});
        await audit(id);
      }
      await page.goto(base+"index.html");
      await page.locator(".text-size").click();
      await audit("index enlarged");
      await context.close();
    }
    console.log("PASS: "+checked+" axe-core WCAG 2.1 A/AA smoke checks; "+incomplete+" nodes require manual review (not a compliance certification).");
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});
