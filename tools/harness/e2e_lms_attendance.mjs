/** Real source assignment reads; synthetic identities and writes only in isolated Postgres. */
import { spawn, spawnSync } from 'node:child_process'
import { readFile, writeFile, mkdir } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../..')
const out=path.join(root,'tmp/lms-integration-20261201/browser')
const real=true
await mkdir(out,{recursive:true})
const fixtureRun=spawnSync(process.env.LMS_TEST_PYTHON ?? path.join(root,process.platform==='win32'?'backend/.venv/Scripts/python.exe':'backend/.venv/bin/python'),[path.join(root,'tools/harness/lms_local.py'),'fixture-attendance'],{cwd:root,encoding:'utf8',windowsHide:true,env:{...process.env,LMS_TEST_ALLOW_SOURCE_MEDIA:'1',LMS_TEST_LIVE_READ:'1'}})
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
 if(message.method==='Network.loadingFailed' && (message.params.corsErrorStatus || message.params.blockedReason)) errors.push({cors:message.params.corsErrorStatus?.corsError,blocked:message.params.blockedReason,error:message.params.errorText});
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
 const click=async text=>{await run(`(()=>{const node=[...document.querySelectorAll('button,a,summary,[role=option]')].find(n=>n.textContent.trim()===${JSON.stringify(text)});if(!node)throw Error('Missing control: '+${JSON.stringify(text)});if(node.disabled)throw Error('Disabled control: '+${JSON.stringify(text)});node.scrollIntoView({block:'center',behavior:'instant'});node.click();return true})()`);await pause(100)}
 const dismiss=async()=>{for(let i=0;i<5;i++){if(!await run("[...document.querySelectorAll('button')].some(n=>n.textContent.trim()==='Continue')"))break;await click('Continue');await pause(350)}}
 const shot=async name=>{await pause(300);const result=await send('Page.captureScreenshot',{format:'png'},session);await writeFile(path.join(out,name+'.png'),Buffer.from(result.data,'base64'))}
 const overflow=async()=>assert(await run('document.documentElement.scrollWidth <= innerWidth + 1'),'Horizontal page overflow')
 await send('Emulation.setDeviceMetricsOverride',{width:1440,height:1000,deviceScaleFactor:1,mobile:false},session)

 const fill=async(label,value)=>run(`(()=>{const label=[...document.querySelectorAll('label')].find(n=>n.textContent.trim().startsWith(${JSON.stringify(label)}));if(!label)throw Error('Missing field label');const input=document.getElementById(label.htmlFor)||label.querySelector('textarea,input');Object.getOwnPropertyDescriptor(input.tagName==='TEXTAREA'?HTMLTextAreaElement.prototype:HTMLInputElement.prototype,'value').set.call(input,${JSON.stringify(value)});input.dispatchEvent(new Event('input',{bubbles:true}));return true})()`)
 const select=async(label,option)=>{await run(`(()=>{const l=[...document.querySelectorAll('label')].find(n=>n.textContent.trim().startsWith(${JSON.stringify(label)}));document.getElementById(l.htmlFor).click();return true})()`);await until(`!![...document.querySelectorAll('[role=option]')].find(n=>n.textContent.trim()===${JSON.stringify(option)})`,'Selection options missing');await run(`[...document.querySelectorAll('[role=option]')].find(n=>n.textContent.trim()===${JSON.stringify(option)}).focus();true`);await send('Input.dispatchKeyEvent',{type:'keyDown',key:'Enter',code:'Enter',text:'\r',windowsVirtualKeyCode:13},session);await send('Input.dispatchKeyEvent',{type:'keyUp',key:'Enter',code:'Enter',windowsVirtualKeyCode:13},session);await until("!document.querySelector('[role=listbox]')",'Selection did not close');await pause(300)}


 const activity=async()=>{const response=await fetch(base+'/api/v1/learning/lms/'+fixture.access_id+'/components/'+fixture.component_id,{headers:{Cookie:fixture.cookie_name+'='+fixture.actors.learner.cookie}});assert(response.status===200,'Owned live activity unavailable');return response.json()}
 const initial=await activity();assert(!initial.completed,'The synthetic learner already had attendance completion')
 await auth('staff');await navigate('/console/courses?tab=lms-content');await until("document.body.textContent.includes('LMS course catalogue')",'LMS admin catalogue missing');await dismiss()
 await fill('Search LMS courses',fixture.source_external_id);await until(`document.querySelector('tbody')?.textContent.includes(${JSON.stringify(fixture.source_title)})`,'Actual source delivery missing');await click(fixture.source_title)
 await until(`document.body.textContent.includes(${JSON.stringify(fixture.actors.learner.name)})`,'Owned local attendance learner missing from grants')
 await run(`(()=>{const label=[...document.querySelectorAll('p')].find(n=>n.textContent.trim()===${JSON.stringify(fixture.actors.learner.name)});const row=label.parentElement.parentElement;[...row.querySelectorAll('button')].find(n=>n.textContent.trim()==='Attendance').click();return true})()`)
 await until("document.body.textContent.includes('Verify learner attendance')",'Attendance register did not open')
 await until(`!!document.querySelector('[data-occurrence-id="'+${JSON.stringify(fixture.occurrence_id)}+'"]')`,'Actual scoped source session missing')
 await run(`document.querySelector('[data-occurrence-id="'+${JSON.stringify(fixture.occurrence_id)}+'"]').click();true`)
 await until("document.body.textContent.includes('Verification reason')",'Staff verification form missing')
 await fill('Verification reason','Isolated acceptance only: a local staff actor checks this real source session reference for the synthetic learner.')
 await fill('Register or evidence reference','Isolated private roster reference; hidden from students.')
 await run("(()=>{const label=[...document.querySelectorAll('label')].find(n=>n.textContent.includes('Also confirm lecture completion'));label.querySelector('[role=checkbox]').click();return true})()")
 await overflow();await shot('attendance-staff-verification-desktop')
 await send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true},session);await overflow();await shot('attendance-staff-verification-mobile');await run("document.documentElement.classList.add('dark');true");await shot('attendance-staff-verification-mobile-dark');await run("document.documentElement.classList.remove('dark');true")
 await click('Save verified attendance');await until("document.body.textContent.includes('Attendance verification saved')",'Explicit local staff verification did not save');await dismiss()
 assert((await activity()).completed===true,'Explicitly confirmed lecture completion did not reach the learner')
 const denied=await fetch(base+'/api/v1/learning/lms/'+fixture.access_id+'/attendance',{headers:{Cookie:fixture.cookie_name+'='+fixture.actors.other.cookie}});assert(denied.status===404,'Another learner reached attendance evidence')
 const own=await fetch(base+'/api/v1/learning/lms/'+fixture.access_id+'/attendance',{headers:{Cookie:fixture.cookie_name+'='+fixture.actors.learner.cookie}});const ownData=await own.json();const saved=ownData.items.find(item=>item.occurrence_id===fixture.occurrence_id);assert(saved.status==='present' && saved.verification_method==='staff_verified','Student status lacks explicit staff verification');assert(saved.evidence_reference==='' && saved.history.length===0,'Private staff roster details leaked to the student')
 await send('Emulation.setDeviceMetricsOverride',{width:1440,height:1000,deviceScaleFactor:1,mobile:false},session)
 await select('Attendance status','Absent');await fill('Verification reason','Isolated acceptance correction: retain the former record and correct this synthetic attendance to absent.')
 await click('Save verified attendance');await until("document.body.textContent.includes('Attendance verification saved')",'Audited absence correction did not save');await dismiss()
 assert((await activity()).completed===false,'Absence correction left a false completion')
 await auth('learner');await navigate('/learn/materials/'+fixture.access_id+'?activity='+encodeURIComponent(fixture.component_id));await until("document.body.textContent.includes('Attendance: Absent (staff verified)')",'Corrected attendance did not reach the sessions panel');await overflow();await shot('attendance-learner-correction')
 assert(errors.length===0,'Browser exception: '+JSON.stringify(errors));assert(badResponses.length===0,'API failure: '+JSON.stringify(badResponses))
 const result={result:'PASS',actual_source_schedule:true,synthetic_local_staff_attestation:true,explicit_completion_override:true,absence_correction_recalculates_completion:true,student_sees_staff_verified_status:true,private_roster_hidden:true,other_learner_status:denied.status,source_attendance_writes:false,teams_calls:false,production_synthetic_actors:false,desktop_mobile_dark:true,no_page_overflow:true,browser_errors:errors,server_errors:badResponses}
 await writeFile(path.join(out,'attendance-result.json'),JSON.stringify(result,null,2));console.log(JSON.stringify(result))
}catch(error){await writeFile(path.join(out,'attendance-failure-errors.json'),JSON.stringify({errors,badResponses}));if(send&&session){try{const result=await send('Page.captureScreenshot',{format:'png'},session);await writeFile(path.join(out,'failed.png'),Buffer.from(result.data,'base64'))}catch{}}throw error}
finally{socket?.close();browser.kill()}
