/** Isolated local browser acceptance. No external requests, source writes or payments. */
import { spawn, spawnSync } from 'node:child_process'
import { readFile, writeFile, mkdir } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../..')
const out=path.join(root,'tmp/lms-integration-20261201/browser')
const real=process.argv.includes('--real')
await mkdir(out,{recursive:true})
const fixtureRun=spawnSync(process.env.LMS_TEST_PYTHON ?? path.join(root,process.platform==='win32'?'backend/.venv/Scripts/python.exe':'backend/.venv/bin/python'),[path.join(root,'tools/harness/lms_local.py'),real?'fixture-real':'fixture'],{cwd:root,encoding:'utf8',windowsHide:true})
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
 const click=async text=>{const point=await run(`(()=>{const button=[...document.querySelectorAll('button,a,summary,[role=option]')].find(n=>n.textContent.trim()===${JSON.stringify(text)});if(!button)throw Error('Missing control: '+${JSON.stringify(text)});button.scrollIntoView({block:'center'});const r=button.getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height/2}})()`);await send('Input.dispatchMouseEvent',{type:'mousePressed',button:'left',clickCount:1,...point},session);await send('Input.dispatchMouseEvent',{type:'mouseReleased',button:'left',clickCount:1,...point},session)}
 const dismiss=async()=>{for(let i=0;i<5;i++){if(!await run("[...document.querySelectorAll('button')].some(n=>n.textContent.trim()==='Continue')"))break;await click('Continue');await pause(350)}}
 const shot=async name=>{await pause(300);const result=await send('Page.captureScreenshot',{format:'png'},session);await writeFile(path.join(out,name+'.png'),Buffer.from(result.data,'base64'))}
 const overflow=async()=>assert(await run('document.documentElement.scrollWidth <= innerWidth + 1'),'Horizontal page overflow')
 await send('Emulation.setDeviceMetricsOverride',{width:1440,height:1000,deviceScaleFactor:1,mobile:false},session)
 if(real){
   await auth('learner');await navigate('/learn/materials/'+fixture.access_id+'?activity='+fixture.reading)
   await until("document.body.textContent.includes('Your notes or reflection') && !!document.querySelector('iframe[title=\"Learning resource\"]')",'Real reading/PDF did not load')
   for(let attempt=0;attempt<100 && !pdfResponses.length;attempt++)await pause(100)
   assert(pdfResponses.some(status=>status===200||status===206),'The source PDF did not load in the reading frame')
   await pause(1200);await overflow();await shot('real-reading-desktop')
   await run("(()=>{const input=document.querySelector('textarea');Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set.call(input,'Local acceptance review of the source reading.');input.dispatchEvent(new Event('input',{bubbles:true}));return true})()")
   await click('Complete activity');await until("document.body.textContent.includes('Activity completed')",'Real reading completion failed');await dismiss()
   await navigate('/learn/materials/'+fixture.access_id+'?activity='+fixture.quiz)
   await until("document.body.textContent.includes('Start quiz')",'Real quiz activity did not load')
   await click('Start quiz');await until("!!document.querySelector('input[type=radio]')",'Real native questions did not load')
   for(const answer of fixture.answers){await run(`(()=>{const field=[...document.querySelectorAll('fieldset')].find(n=>n.querySelector('input[name="q-${answer.question_id}"]'));const label=[...field.querySelectorAll('label')].find(n=>n.textContent.trim()===${JSON.stringify(answer.text.trim())});if(!label)throw Error('Source quiz option missing');label.querySelector('input').click();return true})()`)}
   await click('Submit answers');await until("document.body.textContent.includes('Quiz submitted') && document.body.textContent.includes('100%')",'Real native score did not match the source key');await dismiss();await shot('real-quiz-desktop')
   await navigate('/learn/materials/'+fixture.access_id+'?activity='+fixture.video)
   await until("!!document.querySelector('iframe[src*=youtube]')",'Real source video embed did not load')
   await pause(1200)
   const videoPoint=await run("(()=>{const frame=document.querySelector('iframe[src*=youtube]');frame.scrollIntoView({block:'center'});const r=frame.getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height/2}})()")
   await send('Input.dispatchMouseEvent',{type:'mouseMoved',...videoPoint},session)
   await send('Input.dispatchMouseEvent',{type:'mousePressed',button:'left',clickCount:1,...videoPoint},session)
   await send('Input.dispatchMouseEvent',{type:'mouseReleased',button:'left',clickCount:1,...videoPoint},session)
   await pause(17000);assert(!await run("document.body.textContent.includes('This video is temporarily unavailable')"),'Source video was unavailable')
   assert(progressResponses.has('/api/v1/learning/lms/'+fixture.access_id+'/components/'+fixture.video+'/progress'),'Real video did not persist a playback heartbeat')
   await send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true},session)
   await overflow();await shot('real-video-mobile')
   assert(errors.length===0,'Browser exception during real content acceptance: '+JSON.stringify(errors));assert(badResponses.length===0,'Server failure during real content acceptance: '+JSON.stringify(badResponses))
   const result={result:'PASS',source_curriculum:'MOD-KBC-ALWI-CONSULTANCY',real_pdf:true,real_quiz_questions:fixture.answers.length,grade_pct:100,real_video_embed:true,local_synthetic_learner_only:true,source_learner_writes:false,no_page_overflow:true,server_errors:badResponses,browser_errors:errors}
   await writeFile(path.join(out,'real-result.json'),JSON.stringify(result,null,2));console.log(JSON.stringify(result))
 }else{
 await auth('staff');await navigate('/console/courses?tab=lms-content')
 await until("document.body.textContent.includes('LMS content, managed locally') && document.body.textContent.includes('Acceptance learning material')",'Staff mirror did not load')
 await shot('staff-desktop');await overflow()
 console.log('Staff review loaded')
 await click('Acceptance learning material')
 await until("!!document.querySelector('[role=dialog] input')",'Review dialog did not load')
 await run("(()=>{const input=document.querySelector('[role=dialog] input');Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(input,'Acceptance edited title');input.dispatchEvent(new Event('input',{bubbles:true}));return true})()")
 await click('Save display details')
 await until("document.body.textContent.includes('Display details saved')",'Staff edit did not save')
 await dismiss()
 await click('Manage learner access')
 await run("(()=>{const label=[...document.querySelectorAll('label')].find(n=>n.textContent.trim()==='Find learner');const input=document.getElementById(label.htmlFor);Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(input,'lms-acceptance-other@example.test');input.dispatchEvent(new Event('input',{bubbles:true}));return true})()")
 await click('Choose an existing learner')
 await until("[...document.querySelectorAll('[role=option]')].some(n=>n.textContent.includes('lms-acceptance-other@example.test'))",'Learner search did not return an existing account')
 await until("document.querySelectorAll('[role=option]').length===2",'Learner search is still loading')
 await pause(300)
 await run("[...document.querySelectorAll('[role=option]')].find(n=>n.textContent.includes('lms-acceptance-other@example.test')).focus(); true")
 await send('Input.dispatchKeyEvent',{type:'keyDown',key:'Enter',code:'Enter',text:'\r',windowsVirtualKeyCode:13,nativeVirtualKeyCode:13},session)
 await send('Input.dispatchKeyEvent',{type:'keyUp',key:'Enter',code:'Enter',windowsVirtualKeyCode:13,nativeVirtualKeyCode:13},session)
 await until("[...document.querySelectorAll('[role=combobox]')].some(n=>n.textContent.includes('lms-acceptance-other@example.test'))",'Existing learner selection did not commit')
 await pause(500)
 await shot('staff-selected-learner')
 await until("[...document.querySelectorAll('button')].some(n=>n.textContent.trim()==='Grant personal access' && !n.disabled)",'The selected learner did not enable access assignment')
 await click('Grant personal access');await until("document.body.textContent.includes('Learner access granted')",'Local access grant failed');await dismiss()
 await until("[...document.querySelectorAll('button')].some(n=>n.textContent.trim()==='Revoke access' && n.parentElement.textContent.includes('lms-acceptance-other@example.test'))",'Access list did not refresh')
 await click('Revoke access');await until("document.body.textContent.includes('Learner access revoked')",'Local access revocation failed');await dismiss()
 await run("document.querySelector('[aria-label=Close]').click(); true")
 await until("!document.querySelector('[role=dialog]')",'Dialog did not close')
 await until("document.body.textContent.includes('Acceptance edited title')",'List did not refresh after editing')
 await send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true},session)
 await shot('staff-mobile');await overflow()
 await run("document.documentElement.classList.add('dark'); true");await shot('staff-mobile-dark')
 await run("document.documentElement.classList.remove('dark'); true")
 console.log('Staff edit and phone layout passed')
 await auth('learner');await navigate('/learn')
 await until("document.body.textContent.includes('Your learning materials')",'Assigned local learning material did not appear in My learning')
 assert(!await run("document.body.textContent.includes('No courses yet')"),'Assigned learner was shown an incorrect empty state')
 await navigate('/learn/'+fixture.course_slug)
 await until(`location.pathname==='/learn/materials/${fixture.access_id}'`,'The enrolled course did not open its pinned local materials')
 await until("document.body.textContent.includes('Original lesson')",'Local reading did not load')
 await overflow();await shot('learner-mobile')
 console.log('Learner local reading loaded')
 const initial=await run(`fetch('/api/v1/learning/lms/${fixture.access_id}/components/c1').then(r=>r.json())`)
 assert(!JSON.stringify(initial).includes('isCorrect'),'Answer key leaked in the activity')
 await run("(()=>{const input=document.querySelector('textarea');Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set.call(input,'A saved local reflection');input.dispatchEvent(new Event('input',{bubbles:true}));return true})()")
 await click('Complete activity')
 await until("document.body.textContent.includes('Activity completed')",'Local activity completion failed')
 await dismiss()
 await click('Check your learning');await until("document.body.textContent.includes('Start quiz')",'Quiz activity missing')
 await click('Start quiz');await until("!!document.querySelector('input[type=radio]')",'Native quiz did not start')
 const payload=await run(`fetch('/api/v1/learning/lms/${fixture.access_id}/components/c2/attempts',{method:'POST',headers:{'Content-Type':'application/json','X-CSRFToken':${JSON.stringify(fixture.csrf)}},body:'{}'}).then(r=>r.json())`)
 assert(!JSON.stringify(payload).includes('isCorrect')&&!JSON.stringify(payload).includes('secret explanation'),'Answer key or explanation leaked before submission')
 await run("[...document.querySelectorAll('label')].find(n=>n.textContent.trim()==='Right').querySelector('input').click()")
 await click('Submit answers');await until("document.body.textContent.includes('Quiz submitted')",'Native quiz submission failed')
 assert(await run("document.body.textContent.includes('100%') && document.body.textContent.includes('Passed')"),'Native grade did not match expected result')
 await dismiss()
 await send('Emulation.setDeviceMetricsOverride',{width:1440,height:1000,deviceScaleFactor:1,mobile:false},session)
 await shot('learner-desktop');await overflow()
 await run("document.documentElement.classList.add('dark'); true");await shot('learner-desktop-dark');await overflow()
 const denied=await fetch(base+'/api/v1/learning/lms/'+fixture.access_id,{headers:{Cookie:fixture.cookie_name+'='+fixture.actors.other.cookie}})
 assert(denied.status===404,'Another learner reached this grant')
 assert(errors.length===0,'Browser exception: '+errors.join('; '));assert(badResponses.length===0,'API server failure: '+JSON.stringify(badResponses))
 const result={result:'PASS',staff_edit:true,staff_grant_and_revoke:true,bound_course_redirect:true,local_reading:true,local_progress:true,native_quiz_grade:100,other_learner_status:denied.status,desktop_and_mobile:true,no_page_overflow:true,browser_errors:errors,server_errors:badResponses}
 await writeFile(path.join(out,'result.json'),JSON.stringify(result,null,2));console.log(JSON.stringify(result))
 }
}catch(error){if(send&&session){try{const result=await send('Page.captureScreenshot',{format:'png'},session);await writeFile(path.join(out,'failed.png'),Buffer.from(result.data,'base64'))}catch{}}throw error}
finally{socket?.close();browser.kill()}
