/* Offline tariff engine regression cases. All event inputs are synthetic. */
const assert=require("node:assert/strict");
const {estimate,annual,cents,count,tariffs}=require("./assets/soza-impact.js");
const city={type:"city",population:15595},village={type:"village",population:500};
const row={kind:"festivalLive",count:1,creative:1000,sound:500,units:1};
const get=(changes={},municipality=city)=>estimate({...row,...changes},municipality);
assert.equal(tariffs.current.status,"platný");
assert.equal(tariffs.proposed.status,"návrh");
assert.equal(get().net2026,18000);
assert.equal(get().net2027,18000);
assert.equal(get({creative:0,sound:0,units:2}).net2026,27000);
assert.equal(get({kind:"festivalRecorded"}).net2026,21000);
assert.equal(get({kind:"concert",creative:0,sound:0,units:2}).net2026,14000);
assert.equal(get({kind:"recorded",creative:0,sound:0,units:2},village).net2026,6600);
assert.equal(get({creative:0,sound:0},village).net2026,9000);
for(const [population,fee] of [[1,45],[500,45],[501,90],[1500,90],[1501,135],[5000,135],[5001,180]]){
  assert.equal(get({creative:4000,sound:99999},{type:"village",population}).net2027,fee*100);
}
for(const [creative,expected] of [[4001,22805],[12000,61200],[12001,61204],[16000,78000],[50000,220800],[50001,220804],[54000,236800]]){
  assert.equal(get({creative,sound:2000},{type:"city",population:null}).net2027,expected);
}
assert.equal(get({creative:4000},{type:"city",population:null}).error!==undefined,true);
for(const changes of [{creative:null},{sound:null},{units:0},{count:0},{count:1.5},{kind:"unknown"},{creative:-1}]){
  assert.ok(get(changes).error);
}
assert.equal(cents("12,34"),1234);assert.equal(cents("0"),0);
for(const input of ["","1.234","-1","1e3","NaN","10000001"])assert.equal(cents(input),null);
assert.equal(count("1.2",1,100),null);
const manual={kind:"manual",count:3,manual2026:1000,manual2027:1500};
let r=annual([{...row,count:2},manual],city);
assert.deepEqual([r.net2026,r.net2027,r.delta],[39000,40500,1500]);
assert.equal(annual([manual],{}).delta,1500);
assert.equal(annual([{...manual,manual2026:0}],{}).percent,null);
assert.ok(annual([{...row,sound:null},manual],city).error);
assert.ok(annual([],city).error);
assert.ok(annual([{...manual,manual2027:null}],{}).error);
assert.equal(annual([{...row,creative:16000,sound:1000,count:2}],city).delta,-252000);
console.log("PASS: SOZA source status, four current categories, all population and cost thresholds, source examples, annual totals, manual inputs and fail-closed validation.");
