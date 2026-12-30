/* Scoped automated accessibility and reflow regression; not a WCAG certification. */
const {chromium}=require("playwright");
const assert=require("node:assert/strict");
const path=require("node:path");
const {pathToFileURL}=require("node:url");
const base=pathToFileURL(path.resolve(__dirname,"public")+"/").href;
const rules=["wcag2a","wcag2aa","wcag21a","wcag21aa"];
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM || undefined,args:["--no-sandbox"]});
  try{
    for(const width of [320,390,1440]){
      const context=await browser.newContext({viewport:{width,height:844},offline:true});
      const page=await context.newPage();
      const reflow=async label=>{
        const dimensions=await page.evaluate(()=>({
          width:innerWidth, scroll:document.documentElement.scrollWidth,
          overflowing:[...document.querySelectorAll("body *")].filter(el=>el.getBoundingClientRect().right>innerWidth+1&&el.getBoundingClientRect().width>0).slice(0,8).map(el=>el.tagName+"."+String(el.className))
        }));
        assert.ok(dimensions.scroll<=dimensions.width,label+" horizontal overflow "+JSON.stringify(dimensions));
      };
      const audit=async label=>{
        const violations=await page.evaluate(async rules=>(await axe.run({runOnly:{type:"tag",values:rules}})).violations.map(v=>({
          id:v.id,nodes:v.nodes.map(n=>n.target.join(" "))
        })),rules);
        assert.deepEqual(violations,[],label+" automated accessibility violations");
      };
      for(const name of ["vyhladavanie.html","metodika.html#stav-udajov"]){
        await page.goto(base+name);
        const label=name+" @ "+width+"px";
        await page.addScriptTag({path:require.resolve("axe-core/axe.min.js")});
        await audit(label);
        await reflow(label);
        await page.addStyleTag({content:"html{font-size:200% !important}"});
        await reflow(label+" 200% root text size");
        if(name==="vyhladavanie.html"){
          await page.locator("#search-query").fill("rozpočet");
          await page.locator("#search-query").press("Enter");
          assert.ok(await page.locator("[data-search-result]:visible").count()>0);
          assert.equal(await page.locator("#search-results-title").evaluate(el=>document.activeElement===el),true);
          await reflow(label+" 200% search results");
          await audit(label+" 200% search results");
        }
      }
      await context.close();
    }
    console.log("PASS: axe WCAG A/AA automated checks and 200% text reflow for search and methodology at 320/390/1440px.");
  }finally{await browser.close();}
})().catch(err=>{console.error(err);process.exit(1)});
