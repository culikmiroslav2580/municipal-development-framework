"use strict";
const assert = require("node:assert/strict");
const {spawn} = require("node:child_process");
const path = require("node:path");
const {chromium} = require("playwright");
const root = path.resolve(__dirname, "..");
const server = spawn("python3", ["tools/serve_banik.py","--port","0"], {cwd:root, env:{...process.env,BANIK_OPENAI_ENABLED:"0"}, stdio:["ignore","pipe","inherit"]});
async function start() {
  const url = await new Promise((resolve,reject) => {
    let output=""; const timeout=setTimeout(()=>reject(Error("server startup timeout")),10000);
    server.stdout.on("data",chunk => {output+=chunk;const m=output.match(/http:\/\/127\.0\.0\.1:\d+\/banik\.html/);if(m){clearTimeout(timeout);resolve(m[0]);}});
    server.on("exit",()=>{clearTimeout(timeout);reject(Error("server exited"));});
  });
  const browser = await chromium.launch({executablePath:process.env.CHROMIUM_PATH||undefined,args:["--no-sandbox"]});
  try {
    for (const width of [390,768,1440]) {
      const page = await browser.newPage({viewport:{width,height:900}});
      const errors=[];page.on("pageerror", e=>errors.push(e.message));
      await page.goto(url); await page.waitForFunction(()=>!document.querySelector("#send").disabled);
      await page.getByRole("button",{name:"Kde je mestský úrad?"}).click();
      await page.locator("#send").click();
      await page.waitForFunction(()=>document.querySelector("#thread").innerText.includes("Námestí baníkov 7"));
      await page.locator("#question").fill("Dokedy je otvorený Kaufland 24.12.2026?");
      await page.locator("#send").click();
      await page.waitForFunction(()=>document.querySelector("#thread").innerText.includes("07:00 – 11:00"));
      await page.locator("#question").fill("A 25.12.2026?");
      await page.locator("#send").click();
      await page.waitForFunction(()=>document.querySelector("#thread").innerText.includes("Podľa rozpisu zatvorené"));
      await page.locator("#question").fill("Kedy ide vlak z Handlovej do Prievidze 14.1.2027 o 8:00?");
      await page.locator("#send").click();
      await page.waitForFunction(()=>document.querySelector("#thread").innerText.includes("09:59"));
      await page.locator("#question").fill("Kde sa najem?");
      await page.locator("#send").click();
      await page.waitForFunction(()=>document.querySelector("#thread").innerText.includes("Doner Kebab Handlová"));
      await page.getByRole("button",{name:"A čo kebab?",exact:true}).click();
      assert.equal(await page.locator("#question").inputValue(),"A čo kebab?");
      await page.locator("#send").click();
      await page.waitForFunction(()=>document.querySelectorAll("#thread .message.assistant").length>=7);
      assert.ok(await page.locator("#thread a[href^='https://']").count()>0);
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),"horizontal overflow "+width);
      assert.equal(errors.length,0);
      if(process.env.PORTAL_SCREENSHOTS) await page.screenshot({path:path.join(process.env.PORTAL_SCREENSHOTS,`banik-${width}.png`),fullPage:true});
      await page.locator("#reset").click(); assert.equal(await page.locator("#thread .message").count(),1);
      await page.close();
    }
    const nojs=await browser.newPage({javaScriptEnabled:false,viewport:{width:390,height:844}});
    await nojs.goto(url); assert.ok(await nojs.getByRole("link",{name:"Mesto Handlová ↗"}).isVisible());assert.ok(await nojs.locator("#send").isDisabled());
    await nojs.close();
    const offline=await browser.newPage();await offline.route("**/api/banik",r=>r.abort());await offline.goto(url);
    await offline.waitForFunction(()=>document.querySelector("#connection").innerText.includes("bez pripojeného"));
    assert.ok(await offline.locator("#send").isDisabled());
    await offline.close();
    console.log("BANIK browser: 390 / 768 / 1440, chat, follow-up, train, sources, reset, no-JS, offline PASS");
  } finally { await browser.close(); }
}
start().catch(e=>{console.error(e);process.exitCode=1;}).finally(()=>server.kill());
