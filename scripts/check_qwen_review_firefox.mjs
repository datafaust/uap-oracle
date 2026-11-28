// Firefox WebDriver BiDi smoke test; installed browser and Node built-ins only.
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {pathToFileURL} from 'node:url';
const [firefox,indexArg,auditArg]=process.argv.slice(2);
if(!auditArg)throw Error('Usage: node scripts/check_qwen_review_firefox.mjs FIREFOX INDEX_HTML NEW_AUDIT_DIR');
fs.mkdirSync(auditArg);
const profile=fs.mkdtempSync(path.join(path.resolve(auditArg),'profile-'));
fs.writeFileSync(path.join(profile,'user.js'),[
 'user_pref("network.offline", true);','user_pref("network.manage-offline-status", false);',
 'user_pref("app.update.auto", false);','user_pref("datareporting.healthreport.uploadEnabled", false);',
 'user_pref("browser.shell.checkDefaultBrowser", false);'
].join('\n'));
const proc=spawn(firefox,['--headless','--no-remote','--profile',profile,'--remote-debugging-port','0','about:blank'],{stdio:['ignore','pipe','pipe']});
let log='',ws;
proc.stdout.on('data',b=>log+=b);proc.stderr.on('data',b=>log+=b);
try{
 let endpoint;
 for(let i=0;i<150;i++){
  endpoint=log.match(/WebDriver BiDi listening on (ws:\/\/\S+)/)?.[1];if(endpoint)break;
  if(proc.exitCode!==null)throw Error(log);
  await new Promise(r=>setTimeout(r,100));
 }
 if(!endpoint)throw Error('Firefox BiDi endpoint unavailable: '+log);
 ws=new WebSocket(endpoint.endsWith('/session')?endpoint:endpoint+'/session');
 await new Promise((resolve,reject)=>{ws.addEventListener('open',resolve,{once:true});ws.addEventListener('error',reject,{once:true})});
 let id=0;const pending=new Map();
 ws.addEventListener('message',e=>{const m=JSON.parse(e.data);if(m.id){const p=pending.get(m.id);pending.delete(m.id);m.type==='error'?p.reject(Error(JSON.stringify(m))):p.resolve(m.result)}});
 const send=(method,params={})=>new Promise((resolve,reject)=>{const n=++id;pending.set(n,{resolve,reject});ws.send(JSON.stringify({id:n,method,params}))});
 await send('session.new',{capabilities:{alwaysMatch:{acceptInsecureCerts:false}}});
 const {context}=await send('browsingContext.create',{type:'tab'});
 const evaluate=async(expression)=>{const r=await send('script.evaluate',{expression,target:{context},awaitPromise:true});assert.equal(r.type,'success',JSON.stringify(r));return r.result.value};
 const navigate=()=>send('browsingContext.navigate',{context,url:pathToFileURL(path.resolve(indexArg)).href,wait:'complete'});
 await navigate();
 assert(await evaluate(`Object.keys(reviewState).length===0 && $('decision').value===''`));
 assert(await evaluate(`(async()=>{for(let i=0;i<pages.length;i++){show(i);await $('scan').decode();if($('transcript').textContent!==pages[i].transcript)return false;}return true})()`));
 const notes='Firefox, "quotes"\nUnicode café 日本語';
 await evaluate(`show(0);$('decision').value='Accept';$('reviewer').value='Firefox tester';$('reviewNotes').value=${JSON.stringify(notes)};$('saveReview').click();show(1);show(0);true`);
 assert(await evaluate(`$('decision').value==='Accept' && $('reviewNotes').value===${JSON.stringify(notes)}`));
 await navigate();
 assert(await evaluate(`show(0);$('decision').value==='Accept' && $('reviewer').value==='Firefox tester'`));
 // Import through the viewer File API handler in this browser, preserving notes.
 const csv=await evaluate(`ReviewDecisions.exportCSV(reviewState,pages,reviewSetId)`);
 await evaluate(`localStorage.removeItem(storageKey);true`);await navigate();
 await evaluate(`(()=>{const transfer=new DataTransfer();transfer.items.add(new File([${JSON.stringify(csv)}],'decisions.csv',{type:'text/csv'}));$('importDecisions').files=transfer.files;$('importDecisions').dispatchEvent(new Event('change'));return true})()`);
 assert(await evaluate(`new Promise(resolve=>{let n=0;const poll=()=>Object.keys(reviewState).length===1?resolve(true):++n>100?resolve(false):setTimeout(poll,20);poll()})`));
 assert(await evaluate(`show(0);$('reviewNotes').value===${JSON.stringify(notes)} && $('decision').value==='Accept'`));
 const result={browser:'Firefox',file_protocol:true,pages_loaded:await evaluate('pages.length'),
  explicit_save:true,navigation_reload_persistence:true,csv_file_import_roundtrip:true,notes_preserved:true};
 fs.writeFileSync(path.join(auditArg,'browser-validation.json'),JSON.stringify(result,null,2)+'\n');
 console.log('Firefox checks passed: file:// images, explicit save, navigation/reload, CSV import and notes.');
 await send('session.end');ws.close();
}finally{
 if(ws)ws.close();
 proc.kill();await new Promise(resolve=>{if(proc.exitCode!==null)resolve();else proc.once('exit',resolve)});
 fs.writeFileSync(path.join(auditArg,'firefox.log'),log);
 fs.rmSync(profile,{recursive:true,force:true});
}
