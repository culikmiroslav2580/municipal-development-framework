/* Dependency-free tests of the exact implementation that runs in the browser. */
const assert = require('node:assert/strict');
const search = require('./assets/portal-search.js');
const records = [
  {id:'population', title:'Obyvatelia a budúcnosť Handlovej', category:'udaje',
    keywords:'demografia počet ľudí 2040 pokles', description:'Podmienené scenáre do roku 2040',meta:'Mesto v číslach'},
  {id:'budget',title:'Rozpočtový simulátor do roku 2040',category:'nastroje',
    keywords:'rozpočet dotácie',description:'Finančný scenár',meta:'Kalkulačky'},
  {id:'grant',title:'Dotačný radar a výzvy',category:'dotacie',
    keywords:'grant eurofondy ITMS21+',description:'Tematická zhoda nepotvrdzuje oprávnenosť',meta:'Dotácie'},
  {id:'grant-code',title:'Zateplenie verejných budov',category:'dotacie',
    keywords:'PSK-SIEA-001-2023-DV-EFRR',description:'Oprávnenosť sa preveruje',meta:'Dotácie · Neoverená'},
  {id:'project',title:'Plaváreň a kúpalisko',category:'projekty',
    keywords:'šport',description:'Dátovaný signál',meta:'Plány a projekty'},
  {id:'plan',title:'Lokality návrhu ZaD 4',category:'udaje',
    keywords:'9-1-66 stavebné pozemky',description:'Návrh, účinnosť nepotvrdená',meta:'Mesto v číslach'},
].map(search.prepare);
const ids = (q,c) => search.rank(records,q,c).map(r=>r.id);
assert.equal(search.fold('ŽĽŤÔÚČä'), 'zltouca');
assert.deepEqual(search.significant('Koľko ľudí bude žiť v Handlovej v roku 2040?'), ['ludi','2040']);
assert.deepEqual(ids('koľko ľudí bude žiť v Handlovej v roku 2040'), ['population']);
assert.deepEqual(ids('rozpoctovy simulator'), ['budget']);
assert.equal(ids('dotácie')[0], 'grant');
assert.deepEqual(ids('plavaren'), ['project']);
assert.deepEqual(ids('stavebný pozemok'), ['plan']);
assert.deepEqual(ids('9-1-66'), ['plan']);
assert.deepEqual(ids('PSK-SIEA-001-2023-DV-EFRR'), ['grant-code']);
assert.deepEqual(ids('PSK-SIEA-001-2024-DV-EFRR'), []);
assert.deepEqual(ids('plavaren dotacia'), []); // all significant terms must match
assert.deepEqual(ids('plavaren','dotacie'), []);
assert.deepEqual(ids('','dotacie'), ['grant','grant-code']);
assert.deepEqual(ids('!!!'), []);
assert.deepEqual(ids('ako sa to dá'), []);
assert.deepEqual(ids('nicnezodpoveda'), []);
assert.equal(ids('').length, records.length);
assert.deepEqual(ids('rozpočtový rozpočtový simulátor'), ['budget']);
assert.deepEqual(ids('úplne neznámy dotaz'), []);
assert.deepEqual(search.readHash(search.writeHash('  ľudia & domy  ','udaje'),['udaje']),
  {query:'ľudia & domy',category:'udaje'});
assert.deepEqual(search.readHash('#q=%E0%A4%A&oblast=invalid',['udaje']).category,'');
assert.equal(search.readHash('#q='+'x'.repeat(1000),[]).query.length,160);
assert.equal(search.writeHash('',''),'');
// A query is plain data with no ability to change links or execute a payload.
assert.deepEqual(ids('<script>alert(1)</script>'),[]);
assert.equal(search.tokenStrength('12','123'),0);
console.log('PASS: Slovak search, all-term ranking, category filtering, identifiers, URL state and input edge cases');
