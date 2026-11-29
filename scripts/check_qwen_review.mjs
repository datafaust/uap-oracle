// Local Chrome/CDP validation of the shared viewer. No npm dependencies or downloads.
import fs from 'node:fs';
import assert from 'node:assert/strict';
import os from 'node:os';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {spawn} from 'node:child_process';
const [chrome,indexArg,expectedArg,reviewFlag,auditArg]=process.argv.slice(2);
if(!chrome||!indexArg||!expectedArg)throw new Error('Usage: node scripts/check_qwen_review.mjs CHROME INDEX_HTML EXPECTED_COUNT');
const indexPath=path.resolve(indexArg),dir=path.dirname(indexPath)+path.sep;
const classification=fs.readFileSync(indexPath,'utf8').includes("const binding = ['case_naid', 'object_id', 'image_sha256', 'classification_sha256']");
const artifactHash=classification?'classification_sha256':'transcript_sha256';
const resultDir=reviewFlag==='--decisions'?path.resolve(auditArg||path.join(dir,'review-controls-validation')):dir;
if(reviewFlag==='--decisions')fs.mkdirSync(resultDir);
const profile=fs.mkdtempSync(path.join(os.tmpdir(),'qwen-review-'));
const proc=spawn(chrome,['--headless=new','--no-sandbox','--disable-dev-shm-usage','--disable-gpu',
 '--disable-background-networking','--disable-default-apps','--disable-sync','--no-first-run',
 '--no-default-browser-check','--disable-component-update','--remote-debugging-port=0',
 '--user-data-dir='+profile,'about:blank'],{stdio:'ignore'});
try {
for(let i=0;!fs.existsSync(profile+'/DevToolsActivePort');i++){
 if(i>100||proc.exitCode!==null)throw new Error('Chrome debugger not ready');
 await new Promise(r=>setTimeout(r,100));
}
const [port]=fs.readFileSync(profile+'/DevToolsActivePort','utf8').trim().split('\n');
const targets=await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
const ws=new WebSocket(targets.find(t=>t.type==='page').webSocketDebuggerUrl);
await new Promise(resolve=>ws.addEventListener('open',resolve,{once:true}));
let id=0; const pending=new Map(); const exceptions=[];
ws.addEventListener('message',event=>{const m=JSON.parse(event.data);if(m.method==='Runtime.exceptionThrown')exceptions.push(m.params);if(m.id){const p=pending.get(m.id);pending.delete(m.id);m.error?p.reject(m.error):p.resolve(m.result)}});
const send=(method,params={})=>new Promise((resolve,reject)=>{const n=++id;pending.set(n,{resolve,reject});ws.send(JSON.stringify({id:n,method,params}))});
const evaluate=async(expression)=>{let r;try{r=await send('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true})}catch(error){throw Error(JSON.stringify(error)+' evaluating '+expression.slice(0,180))};assert(!r.exceptionDetails,JSON.stringify(r.exceptionDetails));return r.result.value};
await send('Runtime.enable');await send('Page.enable');await send('Network.enable');
await send('Network.emulateNetworkConditions',{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
await send('Network.setBlockedURLs',{urls:['http://*','https://*']});
await send('Emulation.setDeviceMetricsOverride',{width:1500,height:1100,deviceScaleFactor:1,mobile:false});
await send('Page.navigate',{url:pathToFileURL(indexPath).href});
await evaluate(`new Promise(resolve=>{const ready=()=>document.readyState==='complete'?resolve(true):setTimeout(ready,30);ready()})`);
const checks=await evaluate(`(async()=>{const results=[];for(let i=0;i<pages.length;i++){show(i);const scan=document.getElementById('scan');await new Promise((resolve,reject)=>{if(scan.complete&&scan.naturalWidth)return resolve();scan.onload=resolve;scan.onerror=()=>reject(new Error('Image load failed '+pages[i].object_id))});const text=document.getElementById('transcript').textContent;results.push({object_id:pages[i].object_id,image_loaded:scan.naturalWidth>0,transcript_exact:text===pages[i].transcript,proof_link_hidden:document.getElementById('proof').hidden,body_fits:document.documentElement.scrollWidth<=innerWidth})}show(0);document.getElementById('next').click();if(index!==1)throw new Error('next failed');document.getElementById('previous').click();if(index!==0)throw new Error('previous failed');document.getElementById('actual').click();if(parseFloat(document.getElementById('scan').style.width)!==document.getElementById('scan').naturalWidth)throw new Error('actual-pixel zoom failed');document.getElementById('fit').click();return results})()`);
assert.equal(checks.length,Number(expectedArg));
assert(checks.every(c=>c.image_loaded&&c.transcript_exact&&c.body_fits));
assert(await evaluate(`document.getElementById('pageKind').textContent.includes('${classification?'Classification status:':'Scan triage:'}')`));
await evaluate(`new Promise(resolve=>{const im=document.getElementById('scan');if(im.complete&&im.naturalWidth)resolve();else im.onload=resolve})`);
const before=await evaluate(`document.getElementById('scan').getBoundingClientRect().width`);
await evaluate(`document.getElementById('zoomIn').click()`);
assert(await evaluate(`document.getElementById('scan').getBoundingClientRect().width`)>before);
await evaluate(`document.getElementById('zoomOut').click()`);
assert(Math.abs(await evaluate(`document.getElementById('scan').getBoundingClientRect().width`)-before)<2);
let reviewChecks=null;
if(reviewFlag==='--decisions'){
 const ready=()=>evaluate(`new Promise(resolve=>{const check=()=>document.readyState==='complete'&&typeof reviewState!=='undefined'?resolve(true):setTimeout(check,20);check()})`);
 assert(await evaluate(`document.getElementById('reviewer')===null`));
 const pristine=await evaluate(`Object.keys(reviewState).length===0 && $('currentDecision').textContent.endsWith('Unreviewed')`);
 assert(pristine,'Fresh profile must start unreviewed');
 // Viewing every page above must not create any approval or storage entry.
 assert(await evaluate(`localStorage.getItem(storageKey)===null`));
 await evaluate(`$('decision').value='';$('reviewNotes').value='Draft only';$('saveReview').click()`);
 assert(await evaluate(`$('currentDecision').textContent.endsWith('Unreviewed') && $('saveStatus').textContent.includes('Saved: Unreviewed')`));
 await evaluate(`reviewState={};localStorage.removeItem(storageKey);renderReview()`);
 const notes='Test, "quoted"\nUnicode: café 日本語';
 await evaluate(`show(0);$('decision').value='Accept';$('reviewNotes').value=${JSON.stringify(notes)};$('saveReview').scrollIntoView({block:'center'})`);
 const savePoint=await evaluate(`(()=>{const box=$('saveReview').getBoundingClientRect();return {x:box.x+box.width/2,y:box.y+box.height/2}})()`);
 await send('Input.dispatchMouseEvent',{type:'mousePressed',button:'left',clickCount:1,...savePoint});
 await send('Input.dispatchMouseEvent',{type:'mouseReleased',button:'left',clickCount:1,...savePoint});
 assert(await evaluate(`$('currentDecision').textContent.endsWith('Accept') && $('saveStatus').textContent.includes('Saved: Accept in browser storage.')`));
 await evaluate(`$('decision').value='Needs correction';$('decision').dispatchEvent(new Event('change'))`);
 assert(await evaluate(`$('saveStatus').textContent.includes('Unsaved changes') && $('currentDecision').textContent.endsWith('Accept')`));
 await evaluate(`show(1);show(0)`);
 assert(await evaluate(`$('decision').value==='Accept' && $('reviewNotes').value===${JSON.stringify(notes)}`));
 await send('Page.reload');await ready();
 assert(await evaluate(`$('decision').value==='Accept' && $('reviewNotes').value===${JSON.stringify(notes)}`));
 await evaluate(`show(1);$('decision').value='Needs correction';$('saveReview').click();show(2);$('decision').value='Unusable';$('saveReview').click()`);
 assert(await evaluate(`$('progress').textContent.includes('Accepted: 1') && $('progress').textContent.includes('Needs correction: 1') && $('progress').textContent.includes('Unusable: 1') && $('progress').textContent.includes('Unreviewed: '+(pages.length-3))`));
 assert(await evaluate(`pages.length>=3`));
 await evaluate(`for(let i=3;i<pages.length;i++){show(i);$('decision').value=['Accept','Needs correction','Unusable'][i%3];$('reviewNotes').value='Notes for '+pages[i].object_id;$('saveReview').click()}`);
 assert(await evaluate(`Object.keys(reviewState).length===pages.length && $('progress').textContent.endsWith('Unreviewed: 0')`));
 const downloads=fs.mkdtempSync(path.join(profile,'downloads-'));
 await send('Browser.setDownloadBehavior',{behavior:'allow',downloadPath:downloads});
 await evaluate(`$('exportDecisions').click()`);
 for(let i=0;!fs.existsSync(path.join(downloads,'decisions.csv'));i++){
  if(i>100)throw Error('CSV download did not complete');await new Promise(r=>setTimeout(r,50));
 }
 const csv=fs.readFileSync(path.join(downloads,'decisions.csv'),'utf8');
 const originalState=await evaluate(`JSON.stringify(reviewState)`);
 await evaluate(`localStorage.removeItem(storageKey)`);await send('Page.reload');await ready();
 assert(await evaluate(`Object.keys(reviewState).length===0 && $('decision').value===''`));
 // Drive actual file input and change handler via CDP, not the pure importer.
 const doc=await send('DOM.getDocument');const input=await send('DOM.querySelector',{nodeId:doc.root.nodeId,selector:'#importDecisions'});
 await send('DOM.setFileInputFiles',{nodeId:input.nodeId,files:[path.join(downloads,'decisions.csv')]});
 assert(await evaluate(`new Promise(resolve=>{let tries=0;const check=()=>Object.keys(reviewState).length===pages.length?resolve(true):++tries>100?resolve(false):setTimeout(check,20);check()})`));
 assert.equal(await evaluate(`JSON.stringify(reviewState)`),originalState);
 const reject=async(text)=>{
  const file=path.join(downloads,'mismatch.csv');fs.writeFileSync(file,text);
  await evaluate(`$('reviewMessage').textContent=''`);
  await send('DOM.setFileInputFiles',{nodeId:input.nodeId,files:[file]});
  assert(await evaluate(`new Promise(resolve=>{let tries=0;const check=()=>$('reviewMessage').textContent.includes('Import rejected')?resolve(true):++tries>100?resolve(false):setTimeout(check,20);check()})`));
  assert.equal(await evaluate(`JSON.stringify(reviewState)`),originalState);
 };
 const hashes=await evaluate(`({image:pages[0].image_sha256,text:pages[0][${JSON.stringify(artifactHash)}],set:reviewSetId})`);
 await reject(csv.replaceAll(hashes.image,'0'.repeat(64)));
 await reject(csv.replaceAll(hashes.text,'0'.repeat(64)));
 await reject(csv.replaceAll(hashes.set,'other-set'));
 // A stale approval in storage is rejected on reload, without overwriting it.
 const stale=await evaluate(`(()=>{const saved=JSON.parse(localStorage.getItem(storageKey));saved.decisions[0][${JSON.stringify(artifactHash)}]='0'.repeat(64);const raw=JSON.stringify(saved);localStorage.setItem(storageKey,raw);return raw})()`);
 await send('Page.reload');await ready();
 assert(await evaluate(`Object.keys(reviewState).length===0 && $('decision').value==='' && $('reviewMessage').textContent.includes('Stale or mismatched')`));
 assert.equal(await evaluate(`localStorage.getItem(storageKey)`),stale);
 // Different set namespace in the same storage area must not restore approvals.
 await evaluate(`localStorage.removeItem(storageKey);localStorage.setItem('${classification?'qwen-visual-classification-review':'qwen-ocr-review'}:v1:other-set',${JSON.stringify(stale)})`);
 await send('Page.reload');await ready();
 assert(await evaluate(`Object.keys(reviewState).length===0 && localStorage.getItem(storageKey)===null`));
 // Simulate file:// privacy settings that disable localStorage: no approval,
 // explicit warning, in-memory save and export still work.
 // State loader itself is covered by pure tests; real unavailable storage is
 // exercised using an injected getter before reloading the viewer.
 const injected=await send('Page.addScriptToEvaluateOnNewDocument',{source:`Object.defineProperty(window,'localStorage',{configurable:true,get(){throw Error('storage disabled for test')}})`});
 await send('Page.reload');await ready();
 assert(await evaluate(`Object.keys(reviewState).length===0 && $('reviewMessage').textContent.includes('storage disabled for test')`));
 await evaluate(`$('decision').value='Accept';$('saveReview').click()`);
 assert(await evaluate(`$('currentDecision').textContent.endsWith('Accept') && $('saveStatus').textContent.includes('this tab only')`));
 await send('Page.removeScriptToEvaluateOnNewDocument',{identifier:injected.identifier});
 await send('Page.reload');await ready();
 reviewChecks={trusted_mouse_save:true,inline_save_feedback:true,navigation_reload:true,all_pages_reviewed:true,csv_download_import_roundtrip:true,hash_mismatch_rejected:true,
  stale_storage_rejected:true,set_namespace_isolated:true,no_implicit_approval:true,storage_unavailable:true};
}
const shot=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});
fs.writeFileSync(path.join(resultDir,'viewer-desktop.png'),Buffer.from(shot.data,'base64'));
await send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
assert(await evaluate('document.documentElement.scrollWidth<=innerWidth'));
assert.equal(exceptions.length,0,JSON.stringify(exceptions));
fs.writeFileSync(path.join(resultDir,'browser-validation.json'),JSON.stringify({pages:checks,controls_passed:true,
 mobile_width_passed:true,review_controls:reviewChecks,runtime_errors:exceptions,offline:true,external_requests_blocked:true},null,2)+'\n');
console.log(`Browser checks passed: ${checks.length} images and exact saved panels, navigation, zoom, desktop/mobile, offline. Review controls: ${Boolean(reviewChecks)}.`);
await send('Browser.close');ws.close();
} finally {
 if(proc.exitCode===null)proc.kill();
 await new Promise(resolve=>{if(proc.exitCode!==null)resolve();else proc.once('exit',resolve)});
 fs.rmSync(profile,{recursive:true,force:true});
}
