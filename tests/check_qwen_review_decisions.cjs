// Pure CSV/state tests, using Node built-ins only.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const context = vm.createContext({});
vm.runInContext(fs.readFileSync('scripts/qwen_review_decisions.js','utf8'), context);
const r = vm.runInContext('ReviewDecisions', context);
const pages = [1,2].map(i=>({case_naid:'123',object_id:String(i),page_number:i,
 image_sha256:'a'.repeat(64),transcript_sha256:'b'.repeat(64),decision_options:'Accept / Needs correction / Unusable'}));
const set='fixture-set';
const decision=r.validate({...pages[0],review_decision:'Accept',reviewer:'Zoë, "Reader"',review_notes:'first\r\nsecond, "quoted"\n日本語'},pages,set);
const state={[r.key(decision)]:decision};
const csv=r.exportCSV(state,pages,set);
const round=r.importCSV('\uFEFF'+csv,{},pages,set);
assert.equal(JSON.stringify(round),JSON.stringify(state));
assert.equal(r.importCSV(csv,state,pages,set)[r.key(decision)].review_notes,decision.review_notes);
assert.equal(Object.keys(r.importCSV(r.exportCSV({},pages,set),state,pages,set)).length,1);
assert.equal(Object.keys(r.load(null,pages,set)).length,0);
assert.equal(Object.keys(r.importCSV(r.exportCSV({},pages,set),{},pages,set)).length,0);
const stored=JSON.stringify({version:1,review_set_id:set,decisions:[decision]});
assert.equal(r.load(stored,pages,set)[r.key(decision)].review_decision,'Accept');
for(const field of ['case_naid','object_id','image_sha256','transcript_sha256']) {
 const bad=csv.replace(decision[field],field.endsWith('sha256')?'c'.repeat(64):'999');
 assert.throws(()=>r.importCSV(bad,{},pages,set));
}
assert.throws(()=>r.importCSV(csv,{},pages,'other-set'),/Different review set/);
assert.throws(()=>r.load(stored,pages,'other-set'),/Invalid saved review set/);
assert.throws(()=>r.load(stored,[{...pages[0],transcript_sha256:'c'.repeat(64)},pages[1]],set),/Stale/);
assert.throws(()=>r.load('{',pages,set));
assert.throws(()=>r.importCSV(csv.replace('"Accept"','"Accepted"'),{},pages,set),/Invalid review decision/);
assert.equal(r.validate({...decision,reviewer:undefined},pages,set).reviewer,'');
assert.equal(r.validate({...decision,reviewer:''},pages,set).review_decision,'Accept');
const conflicts={[r.key(decision)]:{...decision,review_notes:'keep original'}};
assert.throws(()=>r.importCSV(csv,conflicts,pages,set),/Conflicting/);
assert.equal(conflicts[r.key(decision)].review_notes,'keep original');
const duplicate=r.exportCSV(state,[pages[0],pages[0]],set);
assert.throws(()=>r.importCSV(duplicate,{},pages,set),/Duplicate case/);
assert.throws(()=>r.importCSV('case_naid,case_naid\r\n1,1',{},pages,set),/Duplicate CSV headers/);
assert.throws(()=>r.importCSV('case_naid\r\n123',{},pages,set),/Missing CSV column/);
assert.throws(()=>r.importCSV(csv+'"open',{},pages,set),/Unclosed/);
assert.throws(()=>r.importCSV(csv.replace('"Accept"','"Accept"bad'),{},pages,set),/Malformed/);
// A pre-controls CSV has no set column; strong per-page bindings still apply.
const legacy=csv.split('\r\n')[0].split(',').slice(1).join(',')+'\r\n'+
 r.exportCSV(state,[pages[0]],set).slice(r.exportCSV(state,[pages[0]],set).indexOf('\r\n')+2).replace(/^"fixture-set",/,'');
assert.equal(r.importCSV(legacy,{},pages,set)[r.key(decision)].review_decision,'Accept');
const noReviewer=csv.replace('"reviewer"','"unused_legacy_column"');
assert.equal(r.importCSV(noReviewer,{},pages,set)[r.key(decision)].review_decision,'Accept');
assert.equal(r.importCSV(noReviewer,state,pages,set)[r.key(decision)].reviewer,decision.reviewer);
console.log('Review CSV/state checks passed');
