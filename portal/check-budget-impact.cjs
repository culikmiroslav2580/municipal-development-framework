const assert = require("node:assert/strict");
const {BASE, DEFAULT, POP, PRESETS, MF_DPFO, parse, simulate, loanSchedule, legalScreen} =
  require("./assets/budget-impact.js");
const evidence = require("./data/evidence.json");
assert.deepEqual(POP, evidence.projection);
assert.equal(BASE.revenue - BASE.expense, evidence.finance.at(-1)[4]);
assert.equal(BASE.dpfo, evidence.finance_checks.dpfo_actual_cents);
assert.equal(BASE.debt, evidence.finance_checks.debt_reported_cents);
assert.equal(parse("1,25"), 1.25);
for (const text of ["", "1e3", "NaN", "1.234"]) assert.equal(parse(text), null);
const run = changes => simulate({...DEFAULT, ...changes});
const baseline = run({});
assert.equal(baseline.annual.length, 15);
assert.equal(baseline.last.people, 13285);
assert.equal(baseline.last.balance, -38285304);
assert.equal(run({year:2027}).annual.length, 2);
for (const p of Object.values(PRESETS)) {
  const {annual} = simulate(p);
  assert.equal(annual[0].dpfo, MF_DPFO[2026]);
  assert.equal(annual[1].dpfo, MF_DPFO[2027]);
  for (const a of annual) {
    assert.equal(a.revenue, a.dpfo + a.other + a.currentGrants);
    assert.equal(a.expense, a.rest + a.energy + a.wage + a.oldInterest + a.loanInterest);
    assert.equal(a.balance, a.revenue - a.expense);
    assert.equal(a.cash, a.balance + Math.round(p.grant*100) - Math.round(p.investment*100)
      - a.principal + a.loanDraw - a.loanPrincipal);
  }
}
const low = run({population:1}).last;
const high = run({population:3}).last;
assert.ok(high.dpfo < low.dpfo && high.expense < low.expense && high.balance < low.balance);
assert.equal(run({dpfoShare:0,population:1}).last.dpfo, run({dpfoShare:0,population:3}).last.dpfo);
assert.equal(run({variableShare:0,population:1}).last.expense, run({variableShare:0,population:3}).last.expense);
assert.equal(run({dpfoGrowth:10,year:2027}).last.dpfo, MF_DPFO[2027]);
assert.equal(run({otherGrowth:30}).last.currentGrants, baseline.last.currentGrants);
assert.equal(run({grantGrowth:30}).last.other, baseline.last.other);
assert.equal(run({costGrowth:30}).last.wage, baseline.last.wage);
assert.equal(run({wageGrowth:30}).last.energy, baseline.last.energy);
assert.equal(run({principal:1000000}).annual[0].principal, BASE.debt);
assert.equal(run({principal:1000000}).annual[1].oldInterest, 0);
assert.equal(run({interest:10000}).last.expense, baseline.last.expense+1000000);
assert.equal(run({grant:0}).last.balance, baseline.last.balance);
assert.equal(run({grant:0}).last.cash, baseline.last.cash-Math.round(DEFAULT.grant*100));
for (const p of [{costGrowth:null},{dpfoGrowth:31},{energyShare:60,wageShare:60},
  {investment:-1},{year:2028},{population:0},{dpfoShare:101},{grantGrowth:Infinity}])
  assert.ok(run(p).error);
assert.ok(!run({wageShare:50, energyShare:50, costGrowth:-20, dpfoShare:100}).error);
console.log("PASS: historical reconciliation, MF anchors, sensitivity, separated flows and bounds.");
const schedule=loanSchedule(100000,2027,5,2);assert.deepEqual(schedule,[{year:2027,draw:10000000,principal:5000000,interest:500000,remaining:5000000},{year:2028,draw:0,principal:5000000,interest:250000,remaining:0}]);
const financed=simulate({...DEFAULT,year:2030,grant:0,investment:100000,loanAmount:100000,loanYear:2027,loanRate:5,loanTerm:2});assert.equal(financed.annual[1].loanDraw,10000000);assert.equal(financed.annual[1].loanInterest,500000);assert.equal(financed.annual[1].cash,financed.annual[1].balance-5000000);assert.equal(financed.annual[2].loanPrincipal,5000000);assert.equal(financed.annual[2].newDebt,0);assert.ok(simulate({...DEFAULT,investment:0,grant:0,loanAmount:1}).error);assert.equal(legalScreen({prior:1000000,deductions:0,debt:500000,service:195000},schedule[0]).within,true);assert.equal(legalScreen({prior:1000000,deductions:0,debt:500001,service:195000},schedule[0]).within,false);assert.equal(legalScreen({prior:1000000,deductions:0,debt:500000,service:195001},schedule[0]).within,false);assert.equal(legalScreen({prior:null,deductions:0,debt:0,service:0},schedule[0]),null);assert.equal(legalScreen({prior:1000,deductions:1000,debt:0,service:0},schedule[0]),null);console.log("PASS: new loan schedule, financing flows, 60/25 boundaries and missing legal bases.");
