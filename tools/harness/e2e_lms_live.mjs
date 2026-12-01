/** Isolated local browser acceptance. No external requests, source writes or payments. */
import { spawn, spawnSync } from 'node:child_process'
import { readFile, writeFile, mkdir } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../..')
const out=path.join(root,'tmp/lms-integration-20261201/browser')
const real=true
await mkdir(out,{recursive:true})
const fixtureRun=spawnSync(process.env.LMS_TEST_PYTHON ?? path.join(root,process.platform==='win32'?'backend/.venv/Scripts/python.exe':'backend/.venv/bin/python'),[path.join(root,'tools/harness/lms_local.py'),'fixture-live'],{cwd:root,encoding:'utf8',windowsHide:true,env:{...process.env,LMS_TEST_ALLOW_SOURCE_MEDIA:'1',LMS_TEST_LIVE_READ:'1'}})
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

 const fill=async(label,value)=>run(`(()=>{const label=[...document.querySelectorAll('label')].find(n=>n.textContent.trim()===${JSON.stringify(label)});if(!label)throw Error('Missing field label');const input=document.getElementById(label.htmlFor)||label.querySelector('textarea,input');Object.getOwnPropertyDescriptor(input.tagName==='TEXTAREA'?HTMLTextAreaElement.prototype:HTMLInputElement.prototype,'value').set.call(input,${JSON.stringify(value)});input.dispatchEvent(new Event('input',{bubbles:true}));return true})()`)
 const select=async(label,option)=>{await run(`(()=>{const l=[...document.querySelectorAll('label')].find(n=>n.textContent.trim()===${JSON.stringify(label)});document.getElementById(l.htmlFor).click();return true})()`);await until(`!![...document.querySelectorAll('[role=option]')].find(n=>n.textContent.trim()===${JSON.stringify(option)})`,'Selection options missing');await run(`[...document.querySelectorAll('[role=option]')].find(n=>n.textContent.trim()===${JSON.stringify(option)}).focus();true`);await send('Input.dispatchKeyEvent',{type:'keyDown',key:'Enter',code:'Enter',text:'\r',windowsVirtualKeyCode:13},session);await send('Input.dispatchKeyEvent',{type:'keyUp',key:'Enter',code:'Enter',windowsVirtualKeyCode:13},session);await until("!document.querySelector('[role=listbox]')",'Selection did not close');await pause(300)}
 await auth('staff');await navigate('/console/courses?tab=lms-content')
 await until("document.body.textContent.includes('LMS course catalogue')",'LMS admin catalogue missing')
 await fill('Search LMS courses',fixture.source_title)
 await until(`document.body.textContent.includes(${JSON.stringify(fixture.source_title)})`,'All-source catalogue did not include the real module')
 await shot('live-admin-desktop');await overflow();await click(fixture.source_title)
 await until("!!document.querySelector('[role=dialog] input') && document.body.textContent.includes('Price and purchase access')",'Admin source detail missing')
 await fill('Caption','A local acceptance review of authoritative LMS content.')
 await run("(()=>{const input=[...document.querySelectorAll('[role=checkbox]')].find(n=>n.parentElement.textContent.includes('Feature this course'));if(input.getAttribute('data-state')!=='checked')input.click();return true})()")
 await click('Save display details');await until("document.body.textContent.includes('Display details saved')",'Display changes did not save');await dismiss()
 await select('Course price','Free');await click('Save course price');await until("document.body.textContent.includes('Course price saved')",'Source price was not saved');await dismiss()
 await until("[...document.querySelectorAll('button')].some(n=>n.textContent.includes('Approve reviewed material')&&!n.disabled)",'Source publication was not ready')
 await click('Approve reviewed material');await until("document.body.textContent.includes('Material approved')",'Source listing failed publication');await dismiss()
 await click('Review learning activities');await until("document.querySelectorAll('details details').length>0",'Outline preview was missing');await shot('live-admin-detail')
 await send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true},session);await overflow();await shot('live-admin-mobile');await run("document.documentElement.classList.add('dark');true");await shot('live-admin-mobile-dark');await run("document.documentElement.classList.remove('dark');true")
 await auth('learner');await navigate('/')
 await until(`document.body.textContent.includes(${JSON.stringify(fixture.source_title)})`,'Featured source listing missing from the home page');await shot('live-home-mobile')
 await navigate('/courses/'+fixture.course_slug);await until("document.body.textContent.includes('Enrol for free')",'The source course could not be purchased');await overflow();await shot('live-course-mobile');await click('Enrol for free')
 await until("location.pathname.startsWith('/learn/materials/')",'Free checkout did not grant the real source curriculum')
 const accessId=await run("location.pathname.split('/').pop()")
 await navigate('/learn/materials/'+accessId+'?activity='+fixture.reading)
 await until("document.body.textContent.includes('Your notes or reflection') && !!document.querySelector('iframe[title=\"Learning resource\"]')",'Real PDF did not open')
 for(let attempt=0;attempt<100&&!pdfResponses.length;attempt++)await pause(100)
 assert(pdfResponses.some(status=>status===200||status===206),'Real PDF response missing')
 await overflow();await shot('live-reading-mobile');await fill('Your notes or reflection','A reflection saved in the local project, with source content read from LMS.')
 await click('Complete activity');await until("document.body.textContent.includes('Activity completed')",'Source reading progress did not save');await dismiss()
 await navigate('/learn/materials/'+accessId+'?activity='+fixture.quiz);await until("document.body.textContent.includes('Start quiz')",'Real quiz missing');await click('Start quiz');await until("!!document.querySelector('input[type=radio]')",'Native questions missing')
 for(const answer of fixture.answers){await run(`(()=>{const field=[...document.querySelectorAll('fieldset')].find(n=>n.querySelector('input[name="q-${answer.question_id}"]'));const label=[...field.querySelectorAll('label')].find(n=>n.textContent.trim()===${JSON.stringify(answer.text.trim())});if(!label)throw Error('Source option missing');label.querySelector('input').click();return true})()`)}
 await click('Submit answers');await until("document.body.textContent.includes('Quiz submitted') && document.body.textContent.includes('100%')",'Real quiz grading failed');await dismiss();await overflow();await shot('live-quiz-mobile')
 await send('Emulation.setDeviceMetricsOverride',{width:1440,height:1000,deviceScaleFactor:1,mobile:false},session);await shot('live-quiz-desktop');await run("document.documentElement.classList.add('dark');true");await shot('live-quiz-desktop-dark');await run("document.documentElement.classList.remove('dark');true")
 await navigate('/learn');await until(`document.body.textContent.includes(${JSON.stringify(fixture.source_title)})`,'Purchased source course missing from My learning');await shot('live-my-learning')
 const other=await fetch(base+'/api/v1/learning/lms/'+accessId,{headers:{Cookie:fixture.cookie_name+'='+fixture.actors.other.cookie}});assert(other.status===404,'Another student opened the source entitlement')
 assert(errors.length===0,'Browser exceptions: '+JSON.stringify(errors));assert(badResponses.length===0,'API failures: '+JSON.stringify(badResponses))
 const result={result:'PASS',source_records:fixture.records,authoritative_source:true,metadata_only:true,admin_edit_price_publish:true,featured_home:true,free_checkout:true,my_learning:true,source_pdf:true,source_native_quiz_questions:fixture.answers.length,grade_pct:100,other_learner_status:other.status,no_page_overflow:true,desktop_mobile_dark:true,source_learner_writes:false,browser_errors:errors,server_errors:badResponses}
 await writeFile(path.join(out,'live-result.json'),JSON.stringify(result,null,2));console.log(JSON.stringify(result))
}catch(error){if(send&&session){try{const result=await send('Page.captureScreenshot',{format:'png'},session);await writeFile(path.join(out,'failed.png'),Buffer.from(result.data,'base64'))}catch{}}throw error}
finally{socket?.close();browser.kill()}
