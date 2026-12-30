/* Headless acceptance checks: NODE_PATH=... node portal/check-browser.cjs */
const {chromium}=require("playwright");
const assert=require("node:assert/strict");
const path=require("node:path");
const fs=require("node:fs");
const {pathToFileURL}=require("node:url");
const base=pathToFileURL(path.resolve(__dirname,"public")+"/").href;
const pages=["index","analytika","demografia","financie","byvanie","uzemie","praca","strategia","legislativa","kalkulacky","metodika","vyhladavanie"];
const compact=s=>s.replace(/\s/g,"");
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM || undefined,args:["--no-sandbox"]});
  try{
    for(const width of [390,768,1440]){
      const context=await browser.newContext({viewport:{width,height:844},offline:true});
      const page=await context.newPage();
      const errors=[];const network=[];
      page.on("pageerror",e=>errors.push(String(e)));
      page.on("request",r=>{if(/^https?:/.test(r.url()))network.push(r.url())});
      for(const name of pages){
        await page.goto(base+name+".html");
        assert.equal(await page.locator("h1").count(),1);
        assert.equal(await page.locator("nav a[aria-current=page]").count(),1);
        assert.equal(await page.locator(".nav [data-primary]").count(),5);
        assert.equal(await page.locator(".nav .nav-active").count(),name==="vyhladavanie"?0:1);
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name+" overflow "+width);
        assert.ok(await page.evaluate(()=>[...document.querySelectorAll("nav a")].every(a=>a.getBoundingClientRect().right<=innerWidth)),name+" navigation overflow "+width);
        if(process.env.PORTAL_SCREENSHOTS){
          await page.screenshot({path:path.join(process.env.PORTAL_SCREENSHOTS,name+"-"+width+".png"),fullPage:false});
        }
        for(const wrapper of await page.locator(".table-scroll,.chart-scroll").all()){
          if(await wrapper.isVisible() && await wrapper.evaluate(el=>el.scrollWidth>el.clientWidth)){
            await wrapper.focus();await page.keyboard.press("ArrowRight");
            await page.waitForFunction(el=>el.scrollLeft>0,await wrapper.elementHandle());
          }
        }
        for(const href of await page.locator("a[href]").evaluateAll(as=>as.map(a=>a.getAttribute("href")))){
          if(!href.startsWith("http")&&!href.startsWith("#")){
            assert.ok(fs.existsSync(path.resolve(__dirname,"public",href.split("#")[0])),href);
          }
        }

      }
      // Search is local, works with Slovak natural terms, and opens an exact record.
      await page.goto(base+"index.html");
      await page.locator(".portal-search-nav a").click();
      assert.equal(new URL(page.url()).pathname.split("/").at(-1),"vyhladavanie.html");
      const searchQuery=page.locator("#search-query"), searchCategory=page.locator("#search-category");
      const find=async q=>{await searchQuery.fill(q);await searchQuery.press("Enter");};
      const results=page.locator("[data-search-result]:visible");
      const totalSearch=await page.locator("[data-search-result]").count();
      assert.ok(totalSearch>45);
      assert.equal(await results.count(),15);
      assert.equal(await page.locator("#search-more").isVisible(),true);
      await page.locator("#search-more").click();
      assert.equal(await results.count(),30);
      await find("Koľko ľudí bude žiť v Handlovej v roku 2040?");
      assert.equal(await results.first().locator("a").getAttribute("href"),"demografia.html#scenario-chart");
      assert.equal(await page.locator("#search-results-title").evaluate(el=>document.activeElement===el),true);
      await page.locator("#search-edit").click();
      assert.equal(await searchQuery.evaluate(el=>document.activeElement===el),true);
      assert.ok(new URL(page.url()).hash.startsWith("#q="));
      assert.equal(new URL(page.url()).search,"");
      await find("plavaren");
      assert.equal(await results.count(),1);
      await results.first().locator("a").click();
      assert.equal(await page.locator("#project-pool").evaluate(el=>el.open),true);
      await page.goBack();
      assert.equal(await searchQuery.inputValue(),"plavaren");
      assert.equal(await results.count(),1);
      await page.locator("#search-clear").click();
      await searchCategory.selectOption("dotacie");
      assert.ok(await results.count()>0);
      assert.ok(await results.evaluateAll(els=>els.every(el=>el.dataset.category==="dotacie")));
      await find("ITMS21");
      assert.ok(await results.count()>0);
      assert.ok(await results.evaluateAll(els=>els.every(el=>el.dataset.category==="dotacie")));
      await page.locator("#search-clear").click();
      await page.locator('[data-search-query="dotácie"]').click();
      assert.equal(await results.first().locator("a").getAttribute("href"),"strategia.html#dotacny-radar");
      await find("aktualizacia udajov");
      assert.equal(await results.first().locator("a").getAttribute("href"),"metodika.html#stav-udajov");
      await results.first().locator("a").click();
      assert.equal(await page.locator("#stav-udajov").isVisible(),true);
      assert.equal(await page.locator("#stav-udajov .health-record").count(),4);
      await page.goBack();
      await find("SOZA 2027");
      await results.first().locator("a").click();
      assert.equal(await page.locator("#radar-case-soza").evaluate(el=>el.open),true);
      await page.goto(base+"vyhladavanie.html#q=rozpoctovy+simulator&oblast=nastroje");
      assert.equal(await searchCategory.inputValue(),"nastroje");
      await results.first().locator("a").click();
      assert.equal(await page.locator("#budget-impact").isVisible(),true);
      await page.goto(base+"kalkulacky.html#loan-options");
      assert.equal(await page.locator("#loan-options").evaluate(el=>el.open),true);
      assert.equal(await page.locator("#loan-options").isVisible(),true);
      await page.goto(base+"vyhladavanie.html#q=neexistujuci-vyraz&oblast=invalid");
      assert.equal(await searchCategory.inputValue(),"");
      assert.equal(await results.count(),0);
      assert.equal(await page.locator("#search-empty").isVisible(),true);
      await find("<img src=x onerror=alert(1)>");
      assert.equal(await page.locator("#search-results img").count(),0);
      await page.locator("#search-clear").click();
      assert.equal(await page.locator("#search-query").evaluate(el=>document.activeElement===el),true);
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
      if(process.env.PORTAL_SCREENSHOTS){
        await page.screenshot({path:path.join(process.env.PORTAL_SCREENSHOTS,"search-results-"+width+".png")});
        await find("rozpocet");
        await page.screenshot({path:path.join(process.env.PORTAL_SCREENSHOTS,"search-query-"+width+".png")});
      }
      // A bookmarked past calendar record stays visible even though future dates are the default.
      const past=await context.newPage();
      await past.clock.setFixedTime(new Date("2035-01-01T12:00:00Z"));
      await past.goto(base+"legislativa.html#event-ef-close");
      assert.equal(await past.locator("#event-ef-close").isVisible(),true);
      assert.equal(await past.locator("#calendar-period").inputValue(),"all");
      assert.ok((await past.locator("#event-ef-close [data-calendar-days]").innerText()).includes("uplynul"));
      await past.close();
      // Navigate through the grouped shell and confirm the legacy routes remain reachable.
      await page.goto(base+"index.html");
      await page.locator(".dashboard-data-link a").click();
      assert.equal(await page.locator("#stav-udajov").isVisible(),true);
      if(process.env.PORTAL_SCREENSHOTS){
        await page.locator("#stav-udajov").scrollIntoViewIfNeeded();
        await page.screenshot({path:path.join(process.env.PORTAL_SCREENSHOTS,"data-health-"+width+".png")});
      }
      await page.goto(base+"index.html");
      assert.equal(await page.locator(".dashboard-kpis .metric").count(),4);
      assert.equal(await page.locator("#overview-chart").count(),1);
      assert.equal(await page.locator("#finance-chart").count(),1);
      assert.equal(await page.locator("header.civic-header").count(),1);
      const primaries=await page.locator(".nav [data-primary]").all();
      for(const link of primaries){
        assert.ok(await link.isVisible());
        const bounds=await link.boundingBox();
        assert.ok(bounds.height>=44 && bounds.width>=44,"primary link target "+width);
      }
      assert.equal(await page.locator(".resident-link").count(),9);
      assert.ok(await page.locator(".hero-photo img").evaluate(img=>img.complete && img.naturalWidth===1152));
      await page.locator(".hero-action").click();
      assert.equal(new URL(page.url()).hash,"#co-vas-zaujima");
      for(const shortcut of await page.locator(".resident-link").all()){
        const link=await shortcut.getAttribute("href");
        const bounds=await shortcut.boundingBox();
        assert.ok(bounds.height>=44 && bounds.width>=44);
        await page.goto(base+link);
        const fragment=new URL(page.url()).hash;
        if(fragment)assert.equal(await page.locator(fragment).count(),1,link);
        await page.goto(base+"index.html");
      }
      const textSize=page.locator(".text-size");
      const fontSize=await page.locator("html").evaluate(el=>parseFloat(getComputedStyle(el).fontSize));
      await textSize.click();
      assert.equal(await textSize.getAttribute("aria-pressed"),"true");
      assert.ok(await page.locator("html").evaluate(el=>parseFloat(getComputedStyle(el).fontSize))>fontSize);
      for(const name of pages){
        await page.goto(base+name+".html");
        assert.equal(await textSize.getAttribute("aria-pressed"),"true",name+" text size persistence");
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name+" larger text overflow "+width);
      }
      await textSize.click();
      assert.equal(await textSize.getAttribute("aria-pressed"),"false");
      await page.goto(base+"index.html");
      assert.equal(await textSize.getAttribute("aria-pressed"),"false");
      await page.keyboard.press("Tab");
      assert.equal(await page.evaluate(()=>document.activeElement.getAttribute("href")),"#obsah");
      await page.keyboard.press("Enter");
      assert.equal(await page.evaluate(()=>document.activeElement.id),"obsah");
      await page.locator('.nav a[href="analytika.html"]').click();
      assert.equal(await page.locator(".module-grid .topic-card").count(),5);
      await page.locator('.section-nav a[href="demografia.html"]').click();
      assert.equal(await page.locator('.section-nav a[aria-current="page"]').getAttribute("href"),"demografia.html");
      await page.locator('.nav a[href="strategia.html"]').click();
      const projects=page.locator("[data-project]");
      const projectTotal=await projects.count();
      assert.ok(projectTotal>=7);
      await page.locator("#project-signal").selectOption("priority");
      assert.equal(await page.locator("[data-project]:visible").count(),2);
      await page.locator("#project-query").fill("plavaren");
      assert.equal(await page.locator("[data-project]:visible").count(),1);
      await page.locator("#project-pool summary").click();
      assert.ok(await page.locator("#project-pool table").isVisible());
      assert.ok((await page.locator("#project-pool").innerText()).includes("Neoverený"));
      await page.locator("#project-query").fill("xyz-no-project");
      assert.equal(await page.locator("[data-project]:visible").count(),0);
      assert.ok(await page.locator("#project-empty").isVisible());
      await page.locator("#project-reset").click();
      assert.equal(await page.locator("[data-project]:visible").count(),projectTotal);
      assert.ok(await page.locator("#project-empty").isHidden());
      assert.ok(await page.locator("#project-reset").isDisabled());
      assert.equal(await page.evaluate(()=>document.activeElement.id),"project-query");
      await page.locator("#project-area").selectOption("Doprava");
      assert.equal(await page.locator("[data-project]:visible").count(),2);
      await page.locator("#project-area").selectOption("");
      assert.equal(await page.locator("[data-project]:visible").count(),projectTotal);
      const grants=page.locator("[data-grant]");
      const grantTotal=await grants.count();
      assert.ok(grantTotal>=6);
      await page.locator("#grant-query").fill("slnecna energia");
      assert.ok(await page.locator("#grant-solar-fst").isVisible());
      await page.locator("#grant-query").fill("unlikely-no-grant-1234");
      assert.equal(await page.locator("[data-grant]:visible").count(),0);
      assert.ok(await page.locator("#grant-empty").isVisible());
      await page.locator("#grant-reset").click();
      assert.equal(await page.locator("[data-grant]:visible").count(),grantTotal);
      assert.ok(await page.locator("#grant-empty").isHidden());
      assert.ok(await page.locator("#grant-reset").isDisabled());
      await page.locator("#grant-status").selectOption("planned");
      assert.ok(await page.locator("#grant-sport-2027").isVisible());
      assert.equal(await page.locator("#grant-solar-fst").isVisible(),false);
      await page.locator("#grant-topic").selectOption("Šport a voľný čas");
      assert.ok(await page.locator("#grant-sport-2027").isVisible());
      await page.locator("#grant-sport-2027 summary").click();
      assert.equal(await page.locator('#grant-sport-2027 a[href="#project-pool"]').count(),0);
      const grantSnapshot=JSON.parse(fs.readFileSync(path.join(__dirname,"data/grant-snapshot.json"),"utf8"));
      const reviewRegister=JSON.parse(fs.readFileSync(path.join(__dirname,"data/grant-reviewed.json"),"utf8"));
      const programme=grantSnapshot.sources.find(s=>s.id==="program");
      const apiRecord=grantSnapshot.calls.find(r=>r.api_id===3304);
      const review=reviewRegister.entries.find(r=>r.id==="itms-3304");
      const isFresh=programme.status!=="error" && programme.last_success &&
        Date.parse(grantSnapshot.checked_on)-Date.parse(programme.last_success)<=2*86400000;
      const matchingReview=isFresh && apiRecord && apiRecord.updated===review.review_version;
      assert.equal(await page.locator("#grant-itms-3304 a[href='#project-bus']").count(),Number(Boolean(matchingReview)));
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),"grant radar overflow "+width);
      await page.locator("#grant-status").selectOption("");
      await page.locator("#grant-topic").selectOption("");
      assert.equal(await page.locator("[data-grant]:visible").count(),grantTotal);
      await page.locator('.section-nav a[href="metodika.html"]').click();
      assert.equal(await page.locator("#zdroje").count(),1);
      await page.locator('.nav a[href="legislativa.html"]').click();
      assert.equal(await page.locator("#radar-rss").getAttribute("href"),"legislative-alerts.xml");
      assert.equal(await page.locator('link[type="application/rss+xml"]').getAttribute("href"),"legislative-alerts.xml");
      assert.ok(fs.readFileSync(path.resolve(__dirname,"public/legislative-alerts.xml"),"utf8").includes('<rss version="2.0">'));
      const calendar=page.locator("#kalendar");
      await calendar.locator("#calendar-period").selectOption("all");
      assert.equal(await calendar.locator("[data-calendar-event]:visible").count(),await calendar.locator("[data-calendar-event]").count());
      await calendar.locator("#calendar-kind").selectOption("Dotácie");
      assert.equal(await calendar.locator("[data-calendar-event]:visible").count(),await calendar.locator('[data-calendar-event][data-kind="Dotácie"]').count());
      assert.equal(await calendar.locator("#event-fpu-5-2027").count(),1);
      await calendar.locator("#calendar-month").fill("1900-01");
      assert.ok(await calendar.locator("#calendar-empty").isVisible());
      assert.equal(await calendar.locator("[data-calendar-event]:visible").count(),0);
      await calendar.locator("#calendar-reset").click();
      assert.equal(await calendar.locator("[data-calendar-event]:visible").count(),await calendar.locator("[data-calendar-event]").count());
      assert.ok(await calendar.locator("#calendar-empty").isHidden());
      assert.ok(await calendar.locator("#calendar-reset").isDisabled());
      assert.equal(await calendar.locator("#event-energy-360-buildings-initial").count(),1);
      assert.ok(fs.readFileSync(path.resolve(__dirname,"public/municipal-calendar.ics"),"utf8").includes("BEGIN:VALARM"));
      if(process.env.PORTAL_SCREENSHOTS)await calendar.screenshot({path:path.join(process.env.PORTAL_SCREENSHOTS,"kalendar-"+width+".png")});
      assert.notEqual(await page.locator("#radar-archive details").getAttribute("open"),null);
      const entries=page.locator("[data-radar-lead]");
      const total=await entries.count();
      await page.locator("#radar-query").fill("unlikely-no-result-123456");
      assert.equal(await page.locator("[data-radar-lead]:visible").count(),0);
      assert.ok(await page.locator("#radar-empty").isVisible());
      assert.ok(await page.locator("#radar-export").isDisabled());
      await page.locator("#radar-reset").click();
      assert.equal(await page.locator("[data-radar-lead]:visible").count(),total);
      assert.equal(await page.locator("#radar-empty").isVisible(),false);
      assert.ok(await page.locator("#radar-reset").isDisabled());
      assert.ok(await page.locator('#radar-cases .review-detail').count()>=7);
      for(const id of ["energy-360","heat-351","controller-uv31767","pay-uv35923"]){
        assert.equal(await page.locator("#radar-case-"+id).count(),1);
      }
      await page.selectOption("#radar-priority","high");
      assert.equal(await page.locator("[data-radar-lead]:visible").count(),await page.locator('[data-radar-lead][data-priority="high"]').count());
      const highCount=await page.locator("[data-radar-lead]:visible").count();
      if(highCount){
        const [download]=await Promise.all([page.waitForEvent("download"),page.locator("#radar-export").click()]);
        assert.equal(download.suggestedFilename(),"handlova-2040-legislativne-signaly.csv");
        const csv=fs.readFileSync(await download.path(),"utf8");
        assert.ok(csv.startsWith('\uFEFF"Názov";"Zdroj"'));
        assert.equal((csv.match(/;"Neoverený odkaz"\r\n/g)||[]).length,highCount);
        assert.equal((csv.match(/;"Prednostne preveriť";/g)||[]).length,highCount);
      }
      await page.locator("#radar-reset").click();
      assert.equal(await page.locator("[data-radar-lead]:visible").count(),total);
      await page.selectOption("#radar-topic","Kultúra");
      assert.equal(await page.locator("[data-radar-lead]:visible").count(),await page.locator('[data-topic*="Kultúra"]').count());
      await page.selectOption("#radar-source","soza");
      assert.equal(await page.locator("[data-radar-lead]:visible").count(),await page.locator('[data-topic*="Kultúra"][data-source="soza"]').count());
      await page.locator("#radar-reset").click();
      assert.equal(await page.locator("[data-radar-lead]:visible").count(),total);
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),"radar overflow "+width);
      if(process.env.PORTAL_SCREENSHOTS)await page.locator("#radar-archive .card").screenshot({path:path.join(process.env.PORTAL_SCREENSHOTS,"radar-pracovny-prehlad-"+width+".png")});
      // SOZA calculator: blank state, tariff scenario, multiple groups and missing inputs.
      await page.locator("#soza-impact a").click();
      assert.ok(page.url().endsWith("kalkulacky.html#soza-impact"));
      const calc=page.locator("#soza-impact");
      assert.equal(await calc.locator(".calc-reference").getAttribute("open"),null);
      await calc.locator(".calc-reference summary").click();
      assert.notEqual(await calc.locator(".calc-reference").getAttribute("open"),null);
      await calc.locator(".calc-reference summary").click();
      assert.equal(await calc.locator('[data-total="delta"]').innerText(),"—");
      await calc.locator('[data-field="type"]').selectOption("city");
      await calc.locator('[data-field="population"]').fill("15595");
      const first=calc.locator("fieldset").first();
      await first.locator('[data-field="kind"]').selectOption("festivalLive");
      await first.locator('[data-field="count"]').fill("2");
      await first.locator('[data-field="creative"]').fill("16000");
      await first.locator('[data-field="sound"]').fill("1000");
      await first.locator('[data-field="units"]').fill("1");
      assert.equal(compact(await calc.locator('[data-total="2026"]').innerText()),"4080,00€");
      assert.equal(compact(await calc.locator('[data-total="2027"]').innerText()),"1560,00€");
      assert.ok(compact(await calc.locator('[data-total="delta"]').innerText()).includes("2520,00€"));
      await calc.locator("[data-soza-add]").click();
      assert.equal(await calc.locator("fieldset").count(),2);
      assert.equal(await calc.locator('[data-total="delta"]').innerText(),"—");
      const second=calc.locator("fieldset").nth(1);
      await second.locator('[data-field="kind"]').selectOption("manual");
      await second.locator('[data-field="count"]').fill("3");
      await second.locator('[data-field="manual2026"]').fill("10");
      await second.locator('[data-field="manual2027"]').fill("15");
      assert.equal(compact(await calc.locator('[data-total="2027"]').innerText()),"1605,00€");
      await second.locator("[data-soza-remove]").click();
      assert.equal(compact(await calc.locator('[data-total="2027"]').innerText()),"1560,00€");
      if(process.env.PORTAL_SCREENSHOTS) await page.screenshot({path:path.join(process.env.PORTAL_SCREENSHOTS,"kalkulacky-filled-"+width+".png"),fullPage:true});
      await first.locator('[data-field="sound"]').fill("");
      assert.equal(await calc.locator('[data-total="delta"]').innerText(),"—");
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),"SOZA calculator overflow "+width);
      // PPO: verify the radar link, jump navigation and both calculators in the new workspace.
      await page.goto(base+"legislativa.html");
      await page.locator("#ppo-impact a").click();
      assert.ok(page.url().endsWith("kalkulacky.html#ppo-impact"));
      const ppo=page.locator("#ppo-impact");
      assert.equal(await ppo.locator(".calc-reference").getAttribute("open"),null);
      await ppo.locator(".calc-reference summary").click();
      assert.ok(await ppo.locator("table").isVisible());
      await ppo.locator(".calc-reference summary").click();
      assert.equal(await ppo.locator('[data-ppo-total="delta"]').innerText(),"—");
      for(const [k,v] of Object.entries({cost26:200000,fees26:20000,np26:70000,other26:10000,cost27:210000,other27:10000,state27:0})){
        await ppo.locator('[data-ppo-field="'+k+'"]').fill(String(v));
      }
      const group=ppo.locator("fieldset").first();
      await group.locator('[data-ppo-field="mode"]').selectOption("IV");
      for(const [k,v] of Object.entries({people:10,months:12,bill:1000,allocation:0,own:100})){
        await group.locator('[data-ppo-field="'+k+'"]').fill(String(v));
      }
      assert.equal(compact(await ppo.locator('[data-ppo-total="gap26"]').innerText()),"100000,00€");
      assert.equal(compact(await ppo.locator('[data-ppo-total="gap27"]').innerText()),"84980,00€");
      assert.equal(compact(await ppo.locator('[data-ppo-total="ppo"]').innerText()),"103020,00€");
      await ppo.locator('[data-ppo-field="state27"]').fill("4000");
      assert.equal(compact(await ppo.locator('[data-ppo-total="gap27"]').innerText()),"80980,00€");
      await ppo.locator('[data-ppo-field="state27"]').fill("0");
      assert.ok(compact(await ppo.locator('[data-ppo-total="delta"]').innerText()).includes("15020,00€"));
      if(process.env.PORTAL_SCREENSHOTS) await page.screenshot({path:path.join(process.env.PORTAL_SCREENSHOTS,"ppo-filled-"+width+".png"),fullPage:true});
      await ppo.locator("[data-ppo-add]").click();
      assert.equal(await ppo.locator("fieldset").count(),2);
      assert.equal(await ppo.locator('[data-ppo-total="delta"]').innerText(),"—");
      await ppo.locator("fieldset").nth(1).locator("[data-ppo-remove]").click();
      assert.equal(compact(await ppo.locator('[data-ppo-total="gap27"]').innerText()),"84980,00€");
      await group.locator('[data-ppo-field="own"]').fill("150");
      assert.equal(await ppo.locator('[data-ppo-total="delta"]').innerText(),"—");
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),"PPO calculator overflow "+width);
      // Calculator catalogue, deep links, preservation of entered values and budget simulator.
      await page.goto(base+"kalkulacky.html");
      assert.equal(await page.locator(".calculator-choice").count(),3);
      assert.equal(await page.locator("[data-calc-panel]:visible").count(),0);
      await page.locator('a[data-calc-link][href="#budget-impact"]').click();
      const budget=page.locator("#budget-impact");
      await budget.waitFor({state:"visible"});
      assert.equal(await page.locator("[data-calc-panel]:visible").count(),1);
      assert.equal(compact(await budget.locator('[data-budget-total="balance"]').innerText()),"-382853,04€");
      assert.ok(await budget.locator(".budget-quick").isVisible());
      await budget.locator('.budget-quick a[href="#budget-results"]').click();
      assert.equal(new URL(page.url()).hash,"#budget-results");
      assert.ok(await budget.isVisible(),"result shortcut must keep the calculator open");
      for(const scenario of ["optimistic","pessimistic","stress","reference"]){
        await budget.locator("[data-budget-preset]").selectOption(scenario);
        assert.equal(await budget.locator("[data-budget-years] tr").count(),15);
        assert.equal(await budget.locator("[data-budget-years] tr").nth(1).locator("td").nth(2).innerText().then(compact),"7121526,00€");
      }
      await budget.locator('[data-budget-field="year"]').selectOption("2027");
      assert.equal(await budget.locator("[data-budget-years] tr").count(),2);
      await budget.locator('[data-budget-field="costGrowth"]').fill("3");
      assert.notEqual(compact(await budget.locator('[data-budget-total="balance"]').innerText()),"-382853,04€");
      await budget.locator('[data-budget-field="costGrowth"]').fill("");
      assert.equal(await budget.locator('[data-budget-total="balance"]').innerText(),"—");
      await budget.locator("[data-budget-reset]").click();
      assert.equal(compact(await budget.locator('[data-budget-total="balance"]').innerText()),"-382853,04€");
      await budget.locator("summary").filter({hasText:"Voliteľné:"}).click();
      await budget.locator('[data-budget-field="investment"]').fill("100000");
      await budget.locator('[data-budget-field="grant"]').fill("0");
      await budget.locator("#loan-options summary").click();
      await budget.locator('[data-budget-field="loanAmount"]').fill("100000");
      await budget.locator('[data-budget-field="loanRate"]').fill("5");
      await budget.locator('[data-budget-field="loanTerm"]').fill("2");
      assert.equal(await budget.locator("[data-loan-years] tr").count(),2);
      assert.ok((await budget.locator("[data-legal-result]").innerText()).includes("Nevyhodnotené"));
      for(const [k,v] of Object.entries({prior:1000000,deductions:0,debt:500000,service:195000}))await budget.locator('[data-legal-field="'+k+'"]').fill(String(v));
      assert.ok((await budget.locator("[data-legal-result]").innerText()).includes("Oba číselné limity"));
      await budget.locator('[data-legal-field="debt"]').fill("500001");
      assert.ok((await budget.locator("[data-legal-result]").innerText()).includes("prekročený"));
      await budget.locator("[data-budget-reset]").click();
      assert.ok((await budget.locator("[data-legal-result]").innerText()).includes("Nevyhodnotené"));
      await page.locator('a[data-calc-link][href="#soza-impact"]').click();
      await page.locator("#soza-impact").waitFor({state:"visible"});
      assert.equal(await page.locator("[data-calc-panel]:visible").count(),1);
      await page.locator('#soza-impact [data-field="population"]').fill("1234");
      await page.locator('a[data-calc-link][href="#budget-impact"]').click();
      await budget.waitFor({state:"visible"});
      await page.locator('a[data-calc-link][href="#soza-impact"]').click();
      await page.locator("#soza-impact").waitFor({state:"visible"});
      assert.equal(await page.locator('#soza-impact [data-field="population"]').inputValue(),"1234");
      await page.locator('[data-calc-panel="soza-impact"] .calc-back').click();
      await page.locator("#soza-impact").waitFor({state:"hidden"});
      assert.equal(await page.locator("[data-calc-panel]:visible").count(),0);
      await page.locator('a[data-calc-link][href="#budget-impact"]').click();
      await budget.waitFor({state:"visible"});
      if(process.env.PORTAL_SCREENSHOTS)await page.screenshot({path:path.join(process.env.PORTAL_SCREENSHOTS,"budget-filled-"+width+".png"),fullPage:true});
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),"budget overflow "+width);
      await page.goto(base+"demografia.html");
      await page.selectOption("#scenario","3");
      assert.equal(compact(await page.locator("#projection-result").innerText()),"12837");
      await page.locator("#year").focus();await page.keyboard.press("Home");
      assert.equal(compact(await page.locator("#projection-result").innerText()),"15595");
      await page.goto(base+"byvanie.html");
      await page.selectOption("#occupancy","3");
      assert.equal(compact(await page.locator("#housing-result").innerText()),"4429");
      await page.goto(base+"financie.html");
      await page.selectOption("#finance-year","2024");
      assert.ok(compact(await page.locator("#fin-current").innerText()).includes("10921,90"));
      await page.goto(base+"praca.html");
      await page.selectOption("#labour-month","1");
      assert.equal(await page.locator("#labour-count").innerText(),"663");
      assert.equal(compact(await page.locator("#labour-city").innerText()),"5,58%");
      await page.goto(base+"uzemie.html");
      const map=page.locator("#boundary-map");
      assert.ok((await map.boundingBox()).height>=300);
      assert.equal(await map.getAttribute("viewBox"),"0 0 600 600");
      // A normal page scroll over the map must not zoom it without focus.
      await map.scrollIntoViewIfNeeded();
      const before=await map.boundingBox();
      await page.mouse.move(before.x+before.width/2,before.y+before.height/2);
      await page.mouse.wheel(0,120);
      await page.waitForTimeout(140);
      assert.equal(await map.getAttribute("viewBox"),"0 0 600 600");
      await page.locator("#map-plus").click();
      assert.notEqual(await map.getAttribute("viewBox"),"0 0 600 600");
      await page.locator("#map-reset").click();
      assert.equal(await map.getAttribute("viewBox"),"0 0 600 600");
      await map.focus();await page.keyboard.press("ArrowRight");
      assert.notEqual(await map.getAttribute("viewBox"),"0 0 600 600");
      await page.locator("#boundary-toggle").uncheck();assert.equal(await page.locator("#boundary-path").isVisible(),false);
      await page.locator("#map-query").fill("513997");await page.locator("#map-search button").click();
      assert.equal(await page.locator("#boundary-path").isVisible(),true);
      assert.equal(await map.getAttribute("viewBox"),"0 0 600 600");
      await map.scrollIntoViewIfNeeded();
      const r=await map.boundingBox();
      await page.mouse.move(r.x+r.width*.6,r.y+r.height*.5);await page.mouse.wheel(0,-150);
      await page.waitForFunction(()=>document.querySelector("#boundary-map").getAttribute("viewBox")!=="0 0 600 600");
      assert.deepEqual(errors,[]);assert.deepEqual(network,[]);
      await context.close();
    }
    const narrow=await browser.newContext({viewport:{width:320,height:800},offline:true});
    const narrowPage=await narrow.newPage();
    await narrowPage.goto(base+"index.html");
    await narrowPage.locator(".text-size").click();
    for(const name of pages){
      await narrowPage.goto(base+name+".html");
      assert.ok(await narrowPage.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name+" 320px enlarged text overflow");
      assert.equal(await narrowPage.locator(".nav [data-primary]:visible").count(),5);
    }
    // Honor larger browser/OS text preferences, not just our optional 125% switch.
    await narrowPage.emulateMedia({forcedColors:"active"});
    for(const name of pages){
      await narrowPage.goto(base+name+".html");
      await narrowPage.evaluate(()=>document.documentElement.style.fontSize="200%");
      const widthCheck=await narrowPage.evaluate(()=>{
        const width=document.documentElement.scrollWidth;
        const overflow=[...document.querySelectorAll("body *")].filter(el=>el.getClientRects().length&&!el.closest(".chart-scroll,.table-scroll,svg,[hidden]")&&(el.getBoundingClientRect().right>innerWidth+1||el.scrollWidth>el.clientWidth+4)).slice(0,8).map(el=>[el.tagName,el.className,Math.round(el.scrollWidth)]);
        return {width,viewport:innerWidth,overflow};
      });
      assert.ok(widthCheck.width<=widthCheck.viewport,name+" 320px 200% text/forced-colors overflow "+JSON.stringify(widthCheck));
      assert.equal(await narrowPage.locator(".nav [data-primary]:visible").count(),5);
    }
    for(const id of ["soza-impact","ppo-impact","budget-impact"]){
      await narrowPage.goto(base+"kalkulacky.html#"+id);
      await narrowPage.locator("#"+id).waitFor({state:"visible"});
      await narrowPage.evaluate(()=>document.documentElement.style.fontSize="200%");
      assert.ok(await narrowPage.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),id+" 320px 200% text overflow");
    }
    await narrow.close();
    const nojs=await browser.newContext({javaScriptEnabled:false,offline:true,viewport:{width:390,height:844}});
    const page=await nojs.newPage();
    for(const name of pages){
      await page.goto(base+name+".html");
      assert.equal(await page.locator("h1").count(),1);
      if(!["metodika","index","analytika","vyhladavanie"].includes(name))assert.ok(await page.locator("table").count()>0);
      assert.equal(await page.locator("[data-enhance]:visible").count(),0);
      assert.equal(await page.locator(".nav [data-primary]:visible").count(),5);
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name+" no-JS overflow");
      if(name==="index")assert.equal(await page.locator(".resident-link:visible").count(),9);
    }
    await page.goto(base+"vyhladavanie.html");
    assert.equal(await page.locator("#portal-search").isVisible(),false);
    assert.ok(await page.locator("[data-search-result]:visible").count()>45);
    await page.locator('a[href="strategia.html#project-pool"]').click();
    assert.equal(await page.locator("#project-pool").isVisible(),true);
    await page.goto(base+"kalkulacky.html");
    assert.equal(await page.locator("#soza-impact [data-soza-controls]").isVisible(),false);
    assert.ok(await page.locator("#soza-impact table").isVisible());
    assert.equal(await page.locator("#ppo-impact [data-ppo-controls]").isVisible(),false);
    await page.locator("#ppo-impact .calc-reference summary").click();
    assert.ok(await page.locator("#ppo-impact table").isVisible());
    await page.goto(base+"uzemie.html");
    assert.equal(await page.locator("#boundary-path").isVisible(),true);
    await nojs.close();
    const print=await browser.newContext({javaScriptEnabled:false,offline:true,viewport:{width:1440,height:844}});
    const printable=await print.newPage();
    await printable.goto(base+"financie.html");
    await printable.emulateMedia({media:"print"});
    assert.equal(await printable.locator(".nav").isVisible(),false);
    assert.ok(await printable.locator("table").first().isVisible());
    const pdf=await printable.pdf({format:"A4",printBackground:false});
    assert.ok(pdf.length>1000);
    if(process.env.PORTAL_SCREENSHOTS)fs.writeFileSync(path.join(process.env.PORTAL_SCREENSHOTS,"financie-print.pdf"),pdf);
    await print.close();
    const touch=await browser.newContext({hasTouch:true,isMobile:true,viewport:{width:390,height:844},offline:true});
    const mobile=await touch.newPage();
    await mobile.goto(base+"uzemie.html");
    await mobile.locator("#boundary-map").evaluate(el=>el.scrollIntoView({block:"center",behavior:"instant"}));
    const box=await mobile.locator("#boundary-map").boundingBox();
    const cdp=await touch.newCDPSession(mobile);
    const x=box.x+box.width/2,y=box.y+box.height/2;
    await cdp.send("Input.dispatchTouchEvent",{type:"touchStart",touchPoints:[{x:x-30,y,id:1},{x:x+30,y,id:2}]});
    await cdp.send("Input.dispatchTouchEvent",{type:"touchMove",touchPoints:[{x:x-60,y,id:1},{x:x+60,y,id:2}]});
    await cdp.send("Input.dispatchTouchEvent",{type:"touchEnd",touchPoints:[]});
    assert.notEqual(await mobile.locator("#boundary-map").getAttribute("viewBox"),"0 0 600 600");
    // A one-finger vertical swipe across the map scrolls the page, without
    // shifting the map itself before the UA cancels the pointer gesture.
    await mobile.locator("#map-reset").click();
    const touchMap=mobile.locator("#boundary-map");
    await touchMap.evaluate(el=>el.scrollIntoView({block:"center",behavior:"instant"}));
    const verticalBox=await touchMap.boundingBox();
    const vx=verticalBox.x+verticalBox.width/2,vy=verticalBox.y+verticalBox.height*.7;
    const beforeScroll=await mobile.evaluate(()=>scrollY);
    await cdp.send("Input.dispatchTouchEvent",{type:"touchStart",touchPoints:[{x:vx,y:vy,id:3}]});
    for(let i=1;i<=8;i++){
      await cdp.send("Input.dispatchTouchEvent",{type:"touchMove",touchPoints:[{x:vx,y:vy-i*18,id:3}]});
      await mobile.waitForTimeout(25);
    }
    await cdp.send("Input.dispatchTouchEvent",{type:"touchEnd",touchPoints:[]});
    await mobile.waitForFunction(before=>scrollY>before+40,beforeScroll);
    assert.equal(await touchMap.getAttribute("viewBox"),"0 0 600 600");
    await touch.close();
    console.log("PASS: 36 responsive page renders, five-section navigation, search, dashboard and calculator interactions at 3 widths, mouse/keyboard/touch map, 12 offline no-JS pages, local links and no network/page errors.");
  }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
