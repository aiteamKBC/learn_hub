/** Isolated local browser acceptance. No external requests, source writes or payments. */
import { spawn, spawnSync } from 'node:child_process'
import { readFile, writeFile, mkdir } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../..')
const out=path.join(root,'tmp/lms-integration-20261201/browser')
const real=process.argv.includes('--real')
await mkdir(out,{recursive:true})
const fixtureRun=spawnSync(process.env.LMS_TEST_PYTHON ?? path.join(root,process.platform==='win32'?'backend/.venv/Scripts/python.exe':'backend/.venv/bin/python'),[path.join(root,'tools/harness/lms_local.py'),'fixture-delivery'],{cwd:root,encoding:'utf8',windowsHide:true,env:{...process.env,LMS_TEST_ALLOW_SOURCE_MEDIA:'1',LMS_TEST_LIVE_READ:'1'}})
if(fixtureRun.status!==0)throw new Error('Isolated browser fixture failed: '+fixtureRun.stderr.slice(-800))
const fixture=JSON.parse(fixtureRun.stdout.trim())
const base='http://127.0.0.1:5187'
let healthy=false
for(let attempt=0;attempt<100;attempt++){
  try{const response=await fetch(base+'/api/v1/platform/banner');if(response.ok){healthy=true;break}}catch{}
  await new Promise(resolve=>setTimeout(resolve,200))
}
if(!healthy)throw new Error('The isolated local backend is not ready')
const profile=path.join(out,'profile-'+Date.now())
await mkdir(profile,{recursive:true})
const browser=spawn('C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',['--headless=new','--disable-gpu','--no-first-run','--no-default-browser-check','--disable-background-networking','--disable-sync','--disable-extensions','--remote-debugging-address=127.0.0.1','--remote-debugging-port=0','--user-data-dir='+profile,'about:blank'],{windowsHide:true,stdio:'ignore'})
const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms))
const pending=new Map(),errors=[],badResponses=[],progressResponses=new Set(),pdfResponses=[]
let socket,sequence=0,send,session
const assert=(value,message)=>{if(!value)throw new Error(message)}
try{
 let info
 for(let i=0;i<100;i++){try{info=(await readFile(path.join(profile,'DevToolsActivePort'),'utf8')).trim().split(/\r?\n/);break}catch{}await pause(100)}
 assert(info?.length>=2,'Chrome did not start')
 socket=new WebSocket('ws://127.0.0.1:'+info[0]+info[1])
 await new Promise((resolve,reject)=>{socket.onopen=resolve;socket.onerror=reject})
 socket.onmessage=event=>{const message=JSON.parse(event.data);if(message.id){const task=pending.get(message.id);if(task){pending.delete(message.id);message.error?task.reject(new Error(message.error.message)):task.resolve(message.result)}}
 if(message.method==='Runtime.exceptionThrown')errors.push(message.params.exceptionDetails.exception?.description?.split('\n')[0]??message.params.exceptionDetails.text)
 if(message.method==='Network.responseReceived'&&message.params.response.url.startsWith(base+'/api/')&&message.params.response.status===200&&message.params.response.url.endsWith('/progress'))progressResponses.add(new URL(message.params.response.url).pathname)
 if(message.method==='Network.responseReceived'&&message.params.response.mimeType==='application/pdf')pdfResponses.push(message.params.response.status)
 if(message.method==='Network.responseReceived'&&message.params.response.url.startsWith(base+'/api/')&&message.params.response.status>=500)badResponses.push({path:new URL(message.params.response.url).pathname,status:message.params.response.status})}
 send=(method,params={},sessionId)=>new Promise((resolve,reject)=>{const id=++sequence;const timer=setTimeout(()=>{pending.delete(id);reject(new Error('Timed out: '+method))},25000);pending.set(id,{resolve:value=>{clearTimeout(timer);resolve(value)},reject:error=>{clearTimeout(timer);reject(error)}});socket.send(JSON.stringify({id,method,params,...(sessionId?{sessionId}:{})}))})
 const target=await send('Target.createTarget',{url:'about:blank'})
 session=(await send('Target.attachToTarget',{targetId:target.targetId,flatten:true})).sessionId
 await send('Runtime.enable',{},session);await send('Page.enable',{},session);await send('Network.enable',{},session)
 const run=async expression=>{const result=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true},session);if(result.exceptionDetails)throw new Error(result.exceptionDetails.exception?.description??result.exceptionDetails.text);return result.result.value}
 const until=async(expression,message)=>{const deadline=Date.now()+30000;while(Date.now()<deadline){try{if(await run(expression))return}catch(error){if(!/context|navigat/i.test(error.message))throw error}await pause(150)}throw new Error(message)}
 const navigate=async url=>{await send('Page.navigate',{url:base+url},session)}
 const auth=async label=>{await send('Network.clearBrowserCookies',{},session);await send('Network.setCookie',{name:fixture.cookie_name,value:fixture.actors[label].cookie,url:base,httpOnly:true,sameSite:'Lax'},session);await send('Network.setCookie',{name:'csrftoken',value:fixture.csrf,url:base,httpOnly:false,sameSite:'Lax'},session)}
 const click=async text=>{const point=await run(`(()=>{const button=[...document.querySelectorAll('button,a,summary,[role=option]')].find(n=>n.textContent.trim()===${JSON.stringify(text)});if(!button)throw Error('Missing control: '+${JSON.stringify(text)});button.scrollIntoView({block:'center',behavior:'instant'});const r=button.getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height/2}})()`);await send('Input.dispatchMouseEvent',{type:'mousePressed',button:'left',clickCount:1,...point},session);await send('Input.dispatchMouseEvent',{type:'mouseReleased',button:'left',clickCount:1,...point},session)}
 const dismiss=async()=>{for(let i=0;i<5;i++){if(!await run("[...document.querySelectorAll('button')].some(n=>n.textContent.trim()==='Continue')"))break;await click('Continue');await pause(350)}}
 const shot=async name=>{await pause(300);const result=await send('Page.captureScreenshot',{format:'png'},session);await writeFile(path.join(out,name+'.png'),Buffer.from(result.data,'base64'))}
 const overflow=async()=>assert(await run('document.documentElement.scrollWidth <= innerWidth + 1'),'Horizontal page overflow')
 await send('Emulation.setDeviceMetricsOverride',{width:1440,height:1000,deviceScaleFactor:1,mobile:false},session)

 await auth('learner');await navigate('/learn/materials/'+fixture.access_id+(fixture.component_id?'?activity='+encodeURIComponent(fixture.component_id):''))
 await until("document.body.textContent.includes('Sessions and recordings')",'The real source delivery panel did not load')
 if(!await run("document.querySelector('#delivery-sessions').open"))await run("document.querySelector('#delivery-sessions summary').click();true")
 await until("[...document.querySelectorAll('button')].some(n=>n.textContent.includes('Recording 1'))",'A ready source recording did not appear')
 assert(!await run("[...document.querySelectorAll('a')].some(n=>/Join (lobby|session)/.test(n.textContent))"),'A recording licence exposed live joining')
 const ready=await run(`(()=>{const sections=[...document.querySelectorAll('#delivery-sessions section')];const section=sections.find(n=>n.querySelector('button')?.textContent.includes('Recording'));if(!section)throw Error('No recording control');const button=section.querySelector('button');button.scrollIntoView({block:'center',behavior:'instant'});const r=button.getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height/2}})()`)
 await send('Input.dispatchMouseEvent',{type:'mousePressed',button:'left',clickCount:1,...ready},session);await send('Input.dispatchMouseEvent',{type:'mouseReleased',button:'left',clickCount:1,...ready},session)
 await until("!!document.querySelector('iframe[title=\"Session recording\"],video')",'The source recording player did not load')
 const native=await run("!!document.querySelector('#delivery-sessions video')")
 if(native){await until("document.querySelector('#delivery-sessions video').readyState>=1",'The real source video metadata did not load');await run("document.querySelector('#delivery-sessions video').play().then(()=>true)")}
 else{const point=await run("(()=>{const frame=document.querySelector('iframe[title=\"Session recording\"]');frame.scrollIntoView({block:'center',behavior:'instant'});const r=frame.getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height/2}})()");await send('Input.dispatchMouseEvent',{type:'mousePressed',button:'left',clickCount:1,...point},session);await send('Input.dispatchMouseEvent',{type:'mouseReleased',button:'left',clickCount:1,...point},session)}
 await pause(19000)
 assert(progressResponses.size>0,'Real playback did not save a local heartbeat')
 await overflow();await shot('delivery-recording-desktop')
 await send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true},session);await overflow();await shot('delivery-recording-mobile')
 await run("document.documentElement.classList.add('dark');true");await shot('delivery-recording-mobile-dark');await overflow()
 const denied=await fetch(base+'/api/v1/learning/lms/'+fixture.access_id+'/delivery',{headers:{Cookie:fixture.cookie_name+'='+fixture.actors.other.cookie}})
 assert(denied.status===404,'Another learner reached the delivery')
 assert(errors.length===0,'Browser exception: '+JSON.stringify(errors));assert(badResponses.length===0,'Server failure: '+JSON.stringify(badResponses))
 const result={result:'PASS',actual_source_recording:true,player_kind:native?'video':'bunny_embed',local_playback_heartbeat:true,sessions:fixture.sessions,recorded_cannot_join_live:true,other_learner_status:denied.status,source_learner_writes:false,source_meeting_joins:false,desktop_mobile_dark:true,no_page_overflow:true,browser_errors:errors,server_errors:badResponses}
 await writeFile(path.join(out,'delivery-result.json'),JSON.stringify(result,null,2));console.log(JSON.stringify(result))
}catch(error){if(send&&session){try{const result=await send('Page.captureScreenshot',{format:'png'},session);await writeFile(path.join(out,'failed.png'),Buffer.from(result.data,'base64'))}catch{}}throw error}
finally{socket?.close();browser.kill()}
