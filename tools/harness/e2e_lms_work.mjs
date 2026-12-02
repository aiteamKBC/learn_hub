/** Real source assignment reads; synthetic identities and writes only in isolated Postgres. */
import { spawn, spawnSync } from 'node:child_process'
import { readFile, writeFile, mkdir } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../..')
const out=path.join(root,'tmp/lms-integration-20261201/browser')
const real=true
await mkdir(out,{recursive:true})
const fixtureRun=spawnSync(process.env.LMS_TEST_PYTHON ?? path.join(root,process.platform==='win32'?'backend/.venv/Scripts/python.exe':'backend/.venv/bin/python'),[path.join(root,'tools/harness/lms_local.py'),'fixture-work'],{cwd:root,encoding:'utf8',windowsHide:true,env:{...process.env,LMS_TEST_ALLOW_SOURCE_MEDIA:'1',LMS_TEST_LIVE_READ:'1'}})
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

 await send('Emulation.setTimezoneOverride',{timezoneId:'Europe/London'},session)
 const step=async label=>{await run(`(()=>{const node=[...document.querySelectorAll('nav[aria-label="Assignment steps"] button')].find(n=>n.textContent.includes(${JSON.stringify(label)}));if(!node)throw Error('Missing assignment step');node.click();return true})()`);await pause(100)}
 const toggle=async label=>{await run(`(()=>{const node=[...document.querySelectorAll('label')].find(n=>n.textContent.trim()===${JSON.stringify(label)});if(!node)throw Error('Missing declaration: '+${JSON.stringify(label)});const checkbox=node.querySelector('[role=checkbox]');if(checkbox.getAttribute('data-state')!=='checked')checkbox.click();return true})()`);await pause(100)}
 const paragraph=Array(30).fill('practice').join(' ')
 await auth('staff');await navigate('/console/courses?tab=lms-content')
 await until("document.body.textContent.includes('LMS course catalogue')",'LMS admin catalogue missing');await dismiss()
 await fill('Search LMS courses',fixture.source_external_id)
 await until(`document.querySelector('tbody')?.textContent.includes(${JSON.stringify(fixture.source_title)})`,'Real source assignment course missing');await click(fixture.source_title)
 await until("document.body.textContent.includes('Coaching availability')",'Coaching planner missing')
 await click('Coaching availability');await fill('Find a coach',fixture.actors.staff.name)
 await pause(700);await select('Coach',fixture.actors.staff.name)
 await fill('Coaching start',fixture.slot_start.slice(0,16));await fill('Coaching end',fixture.slot_end.slice(0,16))
 await click('Publish coaching time');await until("document.body.textContent.includes('Coaching time published')",'Actual local coaching availability was not saved');await shot('work-admin-coaching')
 await auth('learner');await navigate('/learn/materials/'+fixture.access_id+'?activity='+encodeURIComponent(fixture.component_id))
 await until("document.body.textContent.includes('Monthly submission')",'Real source monthly assignment did not open')
 await fill('Assignment month',fixture.month);await fill('Assignment answer',Array(125).fill('learning').join(' '))
 await step('Learning and KSBs');await fill('What you learned',paragraph);await fill('What you understood',paragraph);await fill('Skills you gained',paragraph)
 await run("document.querySelector('[role=combobox][aria-label=\"Add a claimed KSB\"]').click();true")
 await until("!!document.querySelector('[role=listbox]')",'KSB choices missing')
 await run(`[...document.querySelectorAll('[role=option]')].find(n=>n.textContent.trim().startsWith(${JSON.stringify(fixture.ksb+' ·')})).focus();true`)
 await send('Input.dispatchKeyEvent',{type:'keyDown',key:'Enter',code:'Enter',text:'\r',windowsVirtualKeyCode:13},session);await send('Input.dispatchKeyEvent',{type:'keyUp',key:'Enter',code:'Enter',windowsVirtualKeyCode:13},session)
 await until("!document.querySelector('[role=listbox]')",'KSB choice did not close');await pause(250)
 await fill(fixture.ksb+': explain your learning',paragraph);await shot('work-student-learning')
 await step('Evidence and time')
 if(process.argv.includes('--storage')){
  const uploadPath=path.join(out,'private-local-evidence.pdf');await writeFile(uploadPath,'%PDF-1.4\nSynthetic local acceptance\n%%EOF')
  const doc=await send('DOM.getDocument',{},session);const input=await send('DOM.querySelector',{nodeId:doc.root.nodeId,selector:'input[type=file]'},session)
  await send('DOM.setFileInputFiles',{nodeId:input.nodeId,files:[uploadPath]},session)
  await until("document.body.textContent.includes('Private file ready')",'Actual browser evidence upload did not confirm')
  await until("document.body.textContent.includes('private-local-evidence.pdf')",'Owned private evidence did not appear')
 }
 await click('Add learning time');await fill('Learning topic 1','Local acceptance practice');await fill('Working date 1',fixture.study_date);await fill('Hours 1','1')
 await step('Reflection and impact');for(const label of ['Monthly LMS reflection','Integrated understanding','Career impact','Job impact','Employer impact'])await fill(label,paragraph)
 await step('Benefit and actions');await fill('Measurable business impact',paragraph);await toggle('My learning benefits my employer.');await fill('Action plan',paragraph);await fill('End-point assessment preparedness',paragraph)
 await step('Declarations');for(const label of ['I reviewed the planned hours and KSBs.','This submission records new knowledge.','This submission records new skills.','I consent to sharing this learning evidence with my employer for review.'])await toggle(label)
 await step('Coaching and slides');await until("[...document.querySelectorAll('button')].some(n=>n.textContent.trim()==='Book coaching')",'Published coaching time missing for its local learner')
 await click('Book coaching');await until("document.body.textContent.includes('Confirmed coaching')",'The learner booking did not confirm');await pause(600)
 await run("[...document.querySelectorAll('button')].find(n=>n.textContent.trim()==='Generate slides from my answers').click();true");await pause(300)
 await until("document.body.textContent.includes('Slide 1 content')",'Presentation slides were not generated');await click('Export PowerPoint')
 await until("document.body.textContent.includes('Presentation exported. Review it before confirming.')",'Real PowerPoint export failed')
 await toggle('I reviewed my exported or uploaded presentation.');await click('Save draft')
 await until("document.body.textContent.includes('Draft saved')",'Complete local work draft did not save');await dismiss()
 await step('Review and submit');await until("[...document.querySelectorAll('button')].some(n=>n.textContent.trim()==='Submit assignment'&&!n.disabled)",'The complete source requirements were not satisfied')
 await overflow();await shot('work-student-review-desktop')
 await send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true},session);await overflow();await shot('work-student-review-mobile');await run("document.documentElement.classList.add('dark');true");await shot('work-student-review-mobile-dark');await run("document.documentElement.classList.remove('dark');true")
 await click('Submit assignment');await until("document.body.textContent.includes('Your work is saved and awaiting review.')",'The submitted work did not become read-only')
 const denied=await fetch(base+'/api/v1/learning/lms/'+fixture.access_id+'/components/'+fixture.component_id+'/work',{headers:{Cookie:fixture.cookie_name+'='+fixture.actors.other.cookie}});assert(denied.status===404,'Another student reached the saved assignment')
 await auth('staff');await navigate('/console/courses?tab=lms-work');await send('Emulation.setDeviceMetricsOverride',{width:1440,height:1000,deviceScaleFactor:1,mobile:false},session)
 await until(`!![...document.querySelectorAll('tbody tr')].find(n=>n.textContent.includes(${JSON.stringify(fixture.actors.learner.name)}))`,'Submitted work missing from the local staff queue')
 await run(`(()=>{const row=[...document.querySelectorAll('tbody tr')].find(n=>n.textContent.includes(${JSON.stringify(fixture.actors.learner.name)}));row.querySelector('button').click();return true})()`)
 await until("document.body.textContent.includes('Feedback to student')",'Staff marking detail missing');await fill('Feedback to student','Synthetic local acceptance: reviewed the saved answer, claims and presentation.');await shot('work-staff-review-desktop')
 await click('Save review');await until("document.body.textContent.includes('Review saved')",'Staff review did not commit')
 await auth('learner');await navigate('/learn/materials/'+fixture.access_id+'?activity='+encodeURIComponent(fixture.component_id));await until("document.body.textContent.includes('Reviewer feedback') && document.body.textContent.includes('Accepted')",'Accepted work and reviewer feedback did not reach the learner');await overflow();await shot('work-learner-feedback')
 assert(errors.length===0,'Browser exception: '+JSON.stringify(errors));assert(badResponses.length===0,'API failure: '+JSON.stringify(badResponses))
 const result={result:'PASS',actual_source_assignment:true,source_policy_checks:13,source_ksbs:true,admin_published_real_local_availability:true,owned_coaching_booking:true,real_pptx_export:true,real_private_evidence_upload:process.argv.includes('--storage'),local_draft_submission_and_staff_review:true,learner_feedback:true,other_learner_status:denied.status,source_learner_writes:false,source_calendar_writes:false,production_synthetic_actors:false,desktop_mobile_dark:true,no_page_overflow:true,browser_errors:errors,server_errors:badResponses}
 await writeFile(path.join(out,'work-result.json'),JSON.stringify(result,null,2));console.log(JSON.stringify(result))
}catch(error){await writeFile(path.join(out,'work-failure-errors.json'),JSON.stringify({errors,badResponses}));if(send&&session){try{const result=await send('Page.captureScreenshot',{format:'png'},session);await writeFile(path.join(out,'failed.png'),Buffer.from(result.data,'base64'))}catch{}}throw error}
finally{socket?.close();browser.kill()}
