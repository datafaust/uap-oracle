// Local Chrome/CDP validation of the shared viewer. No npm dependencies or downloads.
import fs from 'node:fs';
import assert from 'node:assert/strict';
import os from 'node:os';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {spawn} from 'node:child_process';
const [chrome,indexArg,expectedArg]=process.argv.slice(2);
if(!chrome||!indexArg||!expectedArg)throw new Error('Usage: node scripts/check_qwen_review.mjs CHROME INDEX_HTML EXPECTED_COUNT');
const indexPath=path.resolve(indexArg),dir=path.dirname(indexPath)+path.sep;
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
const evaluate=async(expression)=>{const r=await send('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});assert(!r.exceptionDetails,JSON.stringify(r.exceptionDetails));return r.result.value};
await send('Runtime.enable');await send('Page.enable');await send('Network.enable');
await send('Network.emulateNetworkConditions',{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
await send('Network.setBlockedURLs',{urls:['http://*','https://*']});
await send('Emulation.setDeviceMetricsOverride',{width:1500,height:1100,deviceScaleFactor:1,mobile:false});
await send('Page.navigate',{url:pathToFileURL(indexPath).href});
await evaluate(`new Promise(resolve=>{const ready=()=>document.readyState==='complete'?resolve(true):setTimeout(ready,30);ready()})`);
const checks=await evaluate(`(async()=>{const results=[];for(let i=0;i<pages.length;i++){show(i);const scan=document.getElementById('scan');await new Promise((resolve,reject)=>{if(scan.complete&&scan.naturalWidth)return resolve();scan.onload=resolve;scan.onerror=()=>reject(new Error('Image load failed '+pages[i].object_id))});const text=document.getElementById('transcript').textContent;results.push({object_id:pages[i].object_id,image_loaded:scan.naturalWidth>0,transcript_exact:text===pages[i].transcript,proof_link_hidden:document.getElementById('proof').hidden,body_fits:document.documentElement.scrollWidth<=innerWidth})}show(0);document.getElementById('next').click();if(index!==1)throw new Error('next failed');document.getElementById('previous').click();if(index!==0)throw new Error('previous failed');document.getElementById('actual').click();if(parseFloat(document.getElementById('scan').style.width)!==document.getElementById('scan').naturalWidth)throw new Error('actual-pixel zoom failed');document.getElementById('fit').click();return results})()`);
assert.equal(checks.length,Number(expectedArg));
assert(checks.every(c=>c.image_loaded&&c.transcript_exact&&c.body_fits));
assert(await evaluate(`document.getElementById('pageKind').textContent.includes('Scan triage:')`));
await evaluate(`new Promise(resolve=>{const im=document.getElementById('scan');if(im.complete&&im.naturalWidth)resolve();else im.onload=resolve})`);
const before=await evaluate(`document.getElementById('scan').getBoundingClientRect().width`);
await evaluate(`document.getElementById('zoomIn').click()`);
assert(await evaluate(`document.getElementById('scan').getBoundingClientRect().width`)>before);
await evaluate(`document.getElementById('zoomOut').click()`);
assert(Math.abs(await evaluate(`document.getElementById('scan').getBoundingClientRect().width`)-before)<2);
const shot=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});
fs.writeFileSync(dir+'viewer-desktop.png',Buffer.from(shot.data,'base64'));
await send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
assert(await evaluate('document.documentElement.scrollWidth<=innerWidth'));
assert.equal(exceptions.length,0,JSON.stringify(exceptions));
fs.writeFileSync(dir+'browser-validation.json',JSON.stringify({pages:checks,controls_passed:true,
 mobile_width_passed:true,runtime_errors:exceptions,offline:true,external_requests_blocked:true},null,2)+'\n');
console.log(`Browser checks passed: ${checks.length} images and exact transcripts, navigation, zoom, desktop/mobile, offline.`);
await send('Browser.close');ws.close();
} finally {
 if(proc.exitCode===null)proc.kill();
 await new Promise(resolve=>{if(proc.exitCode!==null)resolve();else proc.once('exit',resolve)});
 fs.rmSync(profile,{recursive:true,force:true});
}
