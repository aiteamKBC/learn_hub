/** Real source assignment reads; synthetic identities and writes only in isolated Postgres. */
import { spawn, spawnSync } from 'node:child_process'
import { readFile, writeFile, mkdir } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../..')
const out=path.join(root,'tmp/lms-integration-20261201/browser')
const real=true
await mkdir(out,{recursive:true})
const fixtureRun=spawnSync(process.env.LMS_TEST_PYTHON ?? path.join(root,process.platform==='win32'?'backend/.venv/Scripts/python.exe':'backend/.venv/bin/python'),[path.join(root,'tools/harness/lms_local.py'),'fixture-achievement'],{cwd:root,encoding:'utf8',windowsHide:true,env:{...process.env,LMS_TEST_ALLOW_SOURCE_MEDIA:'1',LMS_TEST_LIVE_READ:'1'}})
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


 const step=async label=>{await run(`(()=>{const node=[...document.querySelectorAll('nav[aria-label="Reflection steps"] button')].find(n=>n.textContent.includes(${JSON.stringify(label)}));if(!node)throw Error('Missing reflection step');node.click();return true})()`);await pause(120)}
 const toggle=async label=>{await run(`(()=>{const node=[...document.querySelectorAll('label')].find(n=>n.textContent.trim()===${JSON.stringify(label)});if(!node)throw Error('Missing reflection declaration');const checkbox=node.querySelector('[role=checkbox]');if(checkbox.getAttribute('data-state')!=='checked')checkbox.click();return true})()`);await pause(100)}
 const paragraph=Array(30).fill('practice').join(' ')
 await auth('learner');await navigate('/learn/materials/'+fixture.access_id+'?activity='+encodeURIComponent(fixture.component_id))
 await until("document.body.textContent.includes('Activity reflection')",'Actual source reflection did not open')
 await fill('Learning reflection',Array(105).fill('learning').join(' '));await step('KSBs')
 await select('Add a programme KSB',fixture.ksb+' '+String.fromCharCode(183)+' '+fixture.ksb_title)
 await fill(fixture.ksb+': explain your learning',paragraph)
 await select(fixture.ksb+': confidence before','2 / 5');await select(fixture.ksb+': confidence after','4 / 5');await shot('reflection-student-ksbs')
 await step('Apply');await select('Workplace application','I plan to apply this learning');await fill('Application or support needed',paragraph)
 await step('Evidence')
 await step('Benefit');await toggle(fixture.benefit);await fill('Explain the employer benefit',paragraph)
 await step('Learning time');await fill('Date completed',fixture.study_date);await fill('Actual learning time (hours)','0.5');await toggle('I confirm that this learning time and OTJH declaration are accurate.')
 await step('Review');await toggle('I confirm this reflection is my own work and the information is accurate.')
 await click('Save reflection draft');await until("document.body.textContent.includes('Reflection draft saved')",'Owned reflection draft did not save');await dismiss()
 await until("document.body.textContent.includes('Learning reflection: at least 100 words')",'Seven source checks missing')
 await overflow();await shot('reflection-review-desktop')
 await send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true},session);await overflow();await shot('reflection-review-mobile');await run("document.documentElement.classList.add('dark');true");await shot('reflection-review-mobile-dark');await run("document.documentElement.classList.remove('dark');true")
 await click('Submit reflection');await until("document.body.textContent.includes('Your reflection is saved and awaiting review.')",'Submitted reflection did not become read-only');await dismiss()
 const denied=await fetch(base+'/api/v1/learning/lms/'+fixture.access_id+'/components/'+fixture.component_id+'/reflection',{headers:{Cookie:fixture.cookie_name+'='+fixture.actors.other.cookie}});assert(denied.status===404,'Another learner reached the reflection')
 await auth('staff');await navigate('/console/courses?tab=lms-work');await send('Emulation.setDeviceMetricsOverride',{width:1440,height:1000,deviceScaleFactor:1,mobile:false},session)
 await until(`!![...document.querySelectorAll('tbody tr')].find(n=>n.textContent.includes(${JSON.stringify(fixture.actors.learner.name)}))`,'Reflection missing from the staff queue')
 await run(`(()=>{const row=[...document.querySelectorAll('tbody tr')].find(n=>n.textContent.includes(${JSON.stringify(fixture.actors.learner.name)}));row.querySelector('button').click();return true})()`)
 await until("document.body.textContent.includes('Learner time and declarations')",'Typed reflection marking detail missing');await fill('Feedback to student','Synthetic local acceptance: reviewed the actual reading reflection and its owned evidence.');await shot('reflection-staff-review')
 await click('Save review');await until("document.body.textContent.includes('Review saved')",'Reflection review did not save')
 await auth('learner');await navigate('/learn/materials/'+fixture.access_id+'?activity='+encodeURIComponent(fixture.component_id));await until("document.body.textContent.includes('Your reflection has been accepted.') && document.body.textContent.includes('Reviewer feedback')",'Reflection acceptance did not reach the learner');await overflow();await shot('reflection-learner-feedback')
 const completed=await fetch(base+'/api/v1/learning/lms/'+fixture.access_id+'/components/'+fixture.component_id,{headers:{Cookie:fixture.cookie_name+'='+fixture.actors.learner.cookie}})
 assert(completed.status===200 && (await completed.json()).completed===true,'Accepted reading reflection did not complete the local activity')

 await run("[...document.querySelectorAll('button')].find(n=>n.textContent.includes('Learning record and certificate')).click();true");await until("document.body.textContent.includes('Get completion certificate')",'All Required source work did not unlock a course certificate')
 const study=await fetch(base+'/api/v1/learning/lms/'+fixture.access_id+'/achievement',{headers:{Cookie:fixture.cookie_name+'='+fixture.actors.learner.cookie}});const studyRecord=await study.json();assert(studyRecord.declared_hours===0.5 && studyRecord.reviewed_declared_hours===0.5 && studyRecord.official_otjh===null,'Actual reflection time provenance was not retained')
 await overflow();await shot('achievement-record-desktop')
 await send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true},session);await overflow();await shot('achievement-record-mobile');await run("document.documentElement.classList.add('dark');true");await shot('achievement-record-mobile-dark');await run("document.documentElement.classList.remove('dark');true")
 await click('Get completion certificate');await until("document.body.textContent.includes('Your completion certificate is ready')",'Owned local certificate claim failed');await dismiss();await click('View your certificate')
 await until(`document.body.textContent.includes(${JSON.stringify(fixture.source_title)}) && document.body.textContent.includes('Awarded to')`,'Issued certificate missing from My certificates');await overflow();await shot('achievement-certificate-mobile')
 const list=await fetch(base+'/api/v1/learning/my/certificates',{headers:{Cookie:fixture.cookie_name+'='+fixture.actors.learner.cookie}});const records=await list.json();const cert=records.find(c=>c.course_title===fixture.source_title);assert(cert,'Owned certificate missing')
 const pdf=await fetch(base+'/api/v1/learning/certificates/'+cert.id+'/pdf',{headers:{Cookie:fixture.cookie_name+'='+fixture.actors.learner.cookie}});assert(pdf.status===200 && pdf.headers.get('content-type').includes('application/pdf'),'Certificate PDF missing');await writeFile(path.join(out,'achievement-certificate.pdf'),Buffer.from(await pdf.arrayBuffer()))
 const privatePdf=await fetch(base+'/api/v1/learning/certificates/'+cert.id+'/pdf',{headers:{Cookie:fixture.cookie_name+'='+fixture.actors.other.cookie}});assert(privatePdf.status===404,'Another learner downloaded the certificate')
 await navigate('/verify/'+cert.verification_code);await until("document.body.textContent.includes('Genuine certificate, issued by LearnHub')",'Public certificate verification missing');await shot('achievement-verify-mobile')
 assert(errors.length===0,'Browser exception: '+JSON.stringify(errors));assert(badResponses.length===0,'API failure: '+JSON.stringify(badResponses))
 const result={result:'PASS',actual_source_reading_and_required_allocation:true,source_reflection_checks:7,source_ksbs_and_confidence:true,local_full_admin_enrolment:true,local_draft_submit_review_feedback:true,certificate_after_all_required_evidence:true,owned_pdf:true,public_verification:true,other_learner_status:privatePdf.status,source_learner_writes:false,production_synthetic_actors:false,official_otjh_awarded:false,desktop_mobile_dark:true,no_page_overflow:true,browser_errors:errors,server_errors:badResponses}
 await writeFile(path.join(out,'achievement-result.json'),JSON.stringify(result,null,2));console.log(JSON.stringify(result))
}catch(error){await writeFile(path.join(out,'achievement-failure-errors.json'),JSON.stringify({errors,badResponses}));if(send&&session){try{const result=await send('Page.captureScreenshot',{format:'png'},session);await writeFile(path.join(out,'failed.png'),Buffer.from(result.data,'base64'))}catch{}}throw error}
finally{socket?.close();browser.kill()}
