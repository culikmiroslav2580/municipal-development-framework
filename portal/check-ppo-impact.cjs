/* Offline tests: legal caps, ministerial example and synthetic budget identities. */
const assert=require("node:assert/strict");
const {caps,moneyInput,cohort,annual}=require("./assets/ppo-impact.js");
const row={mode:"IV",people:10,months:12,bill:100000,allocation:0,own:10000};
const b={cost26:20000000,fees26:2000000,np26:7000000,other26:1000000,cost27:21000000,other27:1000000,state27:0};
assert.deepEqual(caps,{I:23650,II:47300,III:61700,IV:85850,V:103850,mixedIV:9000,mixedV:27000});
for(const [mode,cap] of Object.entries(caps)){
  assert.equal(cohort({...row,mode,bill:200000,own:0}).ppoMonthly,cap);
  assert.equal(cohort({...row,mode,bill:1000,own:0}).ppoMonthly,1000);
  assert.equal(cohort({...row,mode,bill:200000,allocation:cap,own:0}).ppoMonthly,0);
  assert.ok(cohort({...row,mode,allocation:cap+1,own:0}).error);
}
// MPSVR FAQ 17 Dec example: billed 1575, PPO IV 858.50; residual is not necessarily collectible.
assert.deepEqual(cohort({mode:"IV",people:1,months:1,bill:157500,allocation:0,own:0}),
  {cap:85850,ppoMonthly:85850,personMonths:1,ppo:85850,own:0,unpaid:71650,billed:157500});
assert.equal(cohort({...row,allocation:35850}).ppoMonthly,50000);
assert.equal(cohort({...row,mode:"manual",allocation:0}).ppoMonthly,0);
assert.equal(cohort({...row,mode:"manual",allocation:95000,own:5000}).ppoMonthly,95000);
assert.ok(cohort({...row,mode:"manual",allocation:100001}).error);
assert.ok(cohort({...row,own:14151}).error);
for(const changes of [{people:0},{months:13},{bill:null},{own:null},{mode:"constructor"},{allocation:-1}])assert.ok(cohort({...row,...changes}).error);
const r=annual(b,[row]);
assert.deepEqual([r.ppo,r.own,r.unpaid,r.revenue26,r.revenue27,r.gap26,r.gap27,r.delta],
  [10302000,1200000,498000,10000000,12502000,10000000,8498000,-1502000]);
assert.equal(annual({...b,state27:400000},[row]).gap27,r.gap27-400000);
assert.ok(annual({...b,state27:null},[row]).error);
assert.equal(r.billed,r.ppo+r.own+r.unpaid);
assert.equal(annual(b,[]).ppo,0);
assert.equal(annual({...b,cost27:0},[]).gap27,-1000000);
assert.ok(annual({...b,np26:null},[row]).error);
assert.ok(annual(b,[row,{...row,own:null}]).error);
assert.ok(annual(b,Array(51).fill(row)).error);
assert.equal(moneyInput("858,50"),85850);
assert.equal(moneyInput("0"),0);
for(const s of ["","-2","1.234","1e3","100000001","abc"])assert.equal(moneyInput(s),null);
console.log("PASS: PPO monthly ceilings, ministry example, mixed/manual cases, no double counting, annual budget identities and incomplete-input gating.");
