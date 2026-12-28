const $=id=>document.getElementById(id), main=$('main'), modal=$('modal')
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const money=n=>'₹'+Number(n).toLocaleString('en-IN'), human=s=>s.replaceAll('_',' ')
const pill=(text,col='')=>'<span class="pill '+col+'">'+esc(text)+'</span>'
const line=(k,v)=>'<div class="row line"><span>'+esc(k)+'</span><b>'+esc(v)+'</b></div>'
const metric=(k,n,h)=>'<div class="card"><small>'+esc(k)+'</small><b>'+esc(n)+'</b><span class="muted">'+esc(h)+'</span></div>'
const act=(id,t,cl='')=>'<button class="'+cl+'" id="'+id+'">'+esc(t)+'</button>'
function popup(html){$('inner').innerHTML=html; if(!modal.open)modal.showModal()}
$('close').onclick=()=>modal.close()
let jobs=[],files={},filter='All',search='',selected,view='desk'
const api=async(url,p)=>{
 const res=await fetch('/api/'+url,p?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(p)}:{cache:'no-store'})
 const j=await res.json()
 if(!res.ok)throw Error(j.error||'Request failed ('+res.status+'). Retry from the queue.')
 return j
}
const hours=j=>Math.max(0,Math.floor((Date.now()/1000-j.created+1)/3600))
function priority(j){
 if(j.final)return ['Reviewed','',-1]
 if(j.pending)return ['Check core receipt','warn',500]
 const f=j.detail.result.fraud_flags
 if(f.length)return [human(f[0]),'red',400+Math.min(hours(j),90)]
 if(hours(j)>=72)return ['Ageing · 72h+','warn',300+Math.min(hours(j),90)]
 if(j.detail.checks.length)return [j.detail.checks[0],'warn',200+Math.min(hours(j),90)]
 return ['Standard review','',hours(j)]
}
function tab(name){view=name;for(const k of ['desk','ops'])$(k).className=k===name?'active':''}
$('desk').onclick=()=>{filter='All';search='';home()}
$('ops').onclick=()=>operations()
const sum=(a,fn)=>a.reduce((s,j)=>s+fn(j),0)
function home(){
 tab('desk')
 const active=jobs.filter(j=>!j.final)
 main.innerHTML='<div class="row"><div><div class="eyebrow">Officer workspace　 /　 India pilot</div><h1>Review queue</h1></div>'+act('upload','＋  New claim','primary')+'</div>'+
 '<div class="grid">'+metric('Awaiting review',active.length,'Across this workspace')+
 metric('Evidence alerts',active.filter(j=>j.c.flags.length).length,'Verify before deciding')+
 metric('Over 72 hours',active.filter(j=>hours(j)>=72).length,'Pilot escalation threshold')+
 metric('Provisional value',money(sum(active,j=>j.detail.result.payable_amount)),'Open recommendations')+'</div>'+
 '<div class="panel"><div class="row"><div class="tabs">'+['All','Alerts','Ageing','Reviewed'].map(k=>'<button data-filter="'+k+'" class="'+(filter===k?'on':'')+'">'+k+'</button>').join('')+'</div><input id="search" placeholder="Find claim, hospital or patient" aria-label="Search" value="'+esc(search)+'"></div>'+
 '<div class="scroll"><table><thead><tr><th>Claim / patient</th><th>Care / plan</th><th>Next check</th><th>Waiting</th><th class="num">Billed</th><th class="num">Provisional</th><th></th></tr></thead><tbody id="rows"></tbody></table></div></div>'+
 '<p><a href="/check.html">Run synthetic integration check ↗</a></p><p>Priority order · Evidence alerts → ageing cases → missing information → standard review. DEMO rows use invented records and simulated waiting times.</p>'
 $('upload').onclick=upload
 $('search').oninput=e=>{search=e.target.value;rows()}
 document.querySelectorAll('[data-filter]').forEach(b=>b.onclick=()=>{filter=b.dataset.filter;home()})
 rows()
}
function rows(){
 const list=jobs.filter(j=>(filter==='All'||(filter==='Alerts'&&j.c.flags.length&&!j.final)||(filter==='Ageing'&&hours(j)>=72&&!j.final)||(filter==='Reviewed'&&j.final))&&[j.claim,j.c.hospital,j.c.fields.patient_name].join(' ').toLowerCase().includes(search.toLowerCase())).sort((a,b)=>priority(b)[2]-priority(a)[2])
 $('rows').innerHTML=list.map(j=>{
 const f=j.c.fields,r=j.detail.result,[label,color]=priority(j)
 return '<tr data-id="'+jobs.indexOf(j)+'"><td><b>'+esc(f.patient_name||'Unknown')+'</b><br><span class="muted">'+esc(j.claim)+'</span></td><td>'+esc(f.diagnosis)+'<br><span class="muted">'+esc(j.c.plan)+' · '+r.claim_type+'</span></td><td>'+pill(label,color)+'</td><td>'+(j.final?'—':hours(j)+'h')+'</td><td class="num">'+money(f.total_billed)+'</td><td class="num"><b>'+money(j.final?j.final[0]:r.payable_amount)+'</b></td><td><button class="link">Review →</button></td></tr>'
 }).join('')||'<tr><td colspan="7">No matching claims.</td></tr>'
 document.querySelectorAll('[data-id]').forEach(row=>row.onclick=()=>inspect(jobs[+row.dataset.id]))
}
function operations(){
 tab('ops')
 const done=jobs.filter(j=>j.final),all=jobs.length,open=jobs.filter(j=>!j.final)
 const closed=done.filter(j=>!j.demo).map(j=>(j.events.at(-1).at-j.created)/3600)
 const replay=jobs.filter(j=>j.c.network!==null)
 main.innerHTML='<small>Management / pilot measures</small><h1>Where is work waiting?</h1><p>Illustrative queue plus this browser’s uploads. Excludes other officers. Simulated cases are labelled DEMO.</p><div class="grid">'+
 metric('Reviewed',done.length+' / '+all,'Decisions recorded')+
 metric('Mean turnaround',closed.length?(sum(closed,x=>x)/closed.length).toFixed(3)+'h':'—','Uploads only · receipt to decision')+
 metric('Oldest open',Math.max(0,...open.map(hours))+'h','Compare with 96h baseline')+
 metric('Overrides',done.filter(j=>j.final[0]!==j.detail.result.payable_amount||j.final[1]!==j.detail.result.decision).length,'Changed amount or decision')+'</div><div class="split"><div class="panel"><h2>Open work by age</h2>'+
 [[0,24],[24,48],[48,72],[72,Infinity]].map(([l,h])=>{let n=open.filter(j=>hours(j)>=l&&hours(j)<h).length;return line(h===Infinity?'72h and above':l+'–'+h+'h',n)+'<div class="bar"><i style="width:'+100*n/(open.length||1)+'%"></i></div>'}).join('')+act('ageing','Open ageing queue')+'</div><div class="panel"><h2>Policy impact</h2><p>Replay the same '+replay.length+' cases with known network status under each rule set. Recorded decisions stay unchanged.</p>'+
 line('Earlier rules',money(sum(replay,j=>j.detail.replay.old)))+line('January 2027',money(sum(replay,j=>j.detail.replay.new)))+
 line('Difference',money(sum(replay,j=>j.detail.replay.new-j.detail.replay.old)))+'<p>This difference is a scenario estimate. It does not measure fraud or realised savings.</p></div></div>'
 $('ageing').onclick=()=>{filter='Ageing';search='';home()}
}
function scanLinks(j){
 const pdf='/api/scans/'+encodeURIComponent(j.claim)+'.pdf'
 return '<div class="tabs"><a href="'+pdf+'" target="_blank" rel="noopener">Open scanned PDF ↗</a><a download href="'+pdf+'">Download PDF</a></div>'
}
function source(j,i,needle='',key=''){
 const p=j.pages[i];if(!p){popup('No source page found. Ask for the missing document.');return}
 const url=files[j.key]?.[p.file]
 const text=esc(p.text)
 let n=esc(needle)
 if(n&&!text.includes(n)&&/^[0-9,]+$/.test(n))n=n.replaceAll(',','')
 if(j.demo && p.anchors){
  const top=p.anchors[key||needle]
  const highlight=Number.isFinite(top)?'<span class="focusRow" style="top:'+top+'%"></span>':''
  const comparison=i===0?'<p>Printed '+money(j.c.printed)+' · Line sum '+money(j.c.fields.total_billed)+'</p>':''
  popup('<small>'+esc(j.claim)+' · Synthetic scan · Page '+(i+1)+' of 2</small><div class="tabs">'+['Bill','Discharge summary'].map((label,k)=>'<button data-scan="'+k+'" '+(i===k?'disabled':'')+'>'+label+'</button>').join('')+'</div>'+scanLinks(j)+comparison+
   '<div class="paper"><img alt="'+esc(j.c.kinds[i])+' scan" src="/api/scans/'+encodeURIComponent(j.claim)+'/'+(i+1)+'.jpg">'+highlight+'</div><details><summary>OCR transcript</summary><pre>'+(n?text.split(n).join('<mark>'+n+'</mark>'):text)+'</pre></details>')
  document.querySelectorAll('[data-scan]').forEach(b=>b.onclick=()=>source(j,+b.dataset.scan))
  modal.scrollTop=0
  return
 }
 popup('<small>'+esc(j.c.kinds[i])+' · File '+(p.file+1)+' / page '+p.page+'</small><h2>Source evidence</h2><pre>'+(n?text.split(n).join('<mark>'+n+'</mark>'):text)+'</pre>'+(url?'<iframe title="Source document" src="'+url+'#page='+p.page+'"></iframe>':'<p>'+(j.demo?'Synthetic source page':'OCR transcript · original available during upload session')+'</p>'))
}
function inspect(j){
 selected=j
 const c=j.c,d=j.detail,r=d.result,f=c.fields,alert=r.fraud_flags.length||d.checks.length
 main.innerHTML=act('back','← Review queue','link')+'<div class="row"><div><h1>'+esc(f.patient_name||'Unknown patient')+'</h1><p>'+esc(j.claim+'　/　'+c.hospital+'　/　'+c.plan)+'　·　'+r.claim_type+'　·　Rules '+d.version+'</p></div>'+act('chat','Ask this claim ↗','primary')+'</div>'+
 (alert?'<div class="banner warn"><b>Verify before release</b>　'+esc([...r.fraud_flags.map(human),...d.checks].join(' · '))+(r.fraud_flags.includes('total_mismatch')?'<br>Printed '+money(c.printed)+'　 /　Line sum '+money(f.total_billed)+'　 /　Difference '+money(Math.abs(c.printed-f.total_billed)):'')+'</div>':'')+
 '<div class="split"><section><div class="panel"><h2>Evidence</h2>'+(j.demo?scanLinks(j)+'<div class="previews">'+['1 · Bill','2 · Discharge summary'].map((label,i)=>'<button data-p="'+i+'"><img alt="" src="/api/scans/'+encodeURIComponent(j.claim)+'/'+(i+1)+'.jpg">'+label+' ↗</button>').join('')+'</div>':'')+'<p>Open any value to inspect its source page.</p><div class="detail">'+Object.entries(f).map(([k,v])=>'<div><small>'+(k==='total_billed'?'Billed line sum':human(k))+'</small><button class="link" data-source="'+k+'">'+esc(k==='total_billed'?money(v):v||'Unavailable')+' ↗</button></div>').join('')+
 '<div><small>Hospital network</small><select id="network" '+(j.final||j.pending?'disabled':'')+'><option value="" disabled '+(c.network===null?'selected':'')+'>Select network</option><option value="1" '+(c.network===true?'selected':'')+'>In network</option><option value="0" '+(c.network===false?'selected':'')+'>Non-network</option></select></div></div><div class="tabs" '+(j.demo?'style="display:none"':'')+'>'+j.pages.map((p,i)=>'<button data-p="'+i+'">'+esc(c.kinds[i])+' '+(i+1)+' ↗</button>').join('')+'</div></div>'+
 '<div class="panel"><div class="row"><h2>Bill reconciliation</h2>'+act('clause','Policy clauses ↗','link')+'</div><div class="scroll"><table><thead><tr><th>Item</th><th>Billed</th><th>Allowed</th><th>Basis</th></tr></thead><tbody>'+d.lines.map((x,i)=>'<tr><td><button class="link" data-line="'+i+'">'+esc(x.label)+'</button></td><td>'+money(x.billed)+'</td><td>'+money(x.allowed)+'</td><td>'+esc(x.reason)+'</td></tr>').join('')+'</tbody></table></div></div></section>'+
 '<aside><div class="panel">'+pill(j.final?'Reviewed':r.decision,r.decision==='query'?'warn':'')+'<div class="big">'+money(j.final?j.final[0]:r.payable_amount)+'</div><p>'+esc(d.reason)+'</p>'+line('Billed lines',money(f.total_billed))+line('After line rules',money(d.subtotal))+line('After caps',money(d.covered))+line('Co-pay · '+d.share+'%',money(d.covered-r.payable_amount))+line('Provisional payable',money(r.payable_amount))+
 (j.final?'<p>Recorded · '+esc(j.final.join(' / '))+'</p>':'<div class="actions">'+act('confirm',j.pending?'Retry submission':'Review decision','primary')+'</div>')+
 (j.pending&&!j.final?'<p class="banner warn">Core confirmation pending. Retry the same decision.</p>':'')+
 '<p>'+esc(j.demo?'Example only · saved in this browser':j.sync?.confirmed?'Core confirmed · '+j.sync.reference:'Sandbox · '+j.policy)+'</p></div><div class="panel"><h3>Policy replay</h3><p>What if the same treatment fell under the other rules?</p>'+
 (c.network==null?'Set hospital network to compare.':line('Earlier',money(d.replay.old))+line('2027',money(d.replay.new))+line('Change',money(d.replay.new-d.replay.old)))+'</div><div class="panel"><h3>Audit history</h3>'+j.events.map(e=>'<p><small>'+new Date(e.at*1000).toLocaleString('en-IN')+'</small><br>'+esc(e.what)+'</p>').join('')+'</div></aside></div>'
 $('back').onclick=home
 $('chat').onclick=()=>chat(j)
 $('clause').onclick=()=>clauses(j)
 if($('confirm'))$('confirm').onclick=()=>review(j)
 $('network').onchange=async e=>{
  const network=e.target.value==='1'
  try{
   const update=await api(j.demo?'simulate':'network/'+j.key,{network,i:j.index})
   if(j.demo){j.c=update.c;j.detail=update.detail;j.events.push({at:Date.now()/1000,what:'Network set to '+network})}
   else Object.assign(j,update)
   persist();inspect(j)
  }catch(err){inspect(j);popup(esc(err.message))}
 }
 document.querySelectorAll('[data-source]').forEach(b=>b.onclick=()=>{let k=b.dataset.source;source(j,c.sources[k],k==='total_billed'?c.printed.toLocaleString('en-US'):f[k],k)})
 document.querySelectorAll('[data-p]').forEach(b=>b.onclick=()=>source(j,+b.dataset.p))
 document.querySelectorAll('[data-line]').forEach(b=>b.onclick=()=>source(j,c.sources.total_billed,d.lines[b.dataset.line].label))
 scrollTo(0,0)
}
function persist(){localStorage.setItem('starr-v3',JSON.stringify(jobs.map(j=>j.demo?j:{key:j.key})))}
function review(j){
 const r=j.detail.result, [amt,decision,why]=j.pending||[r.payable_amount,r.decision,'']
 popup('<h2>Review decision</h2><p>'+esc(j.demo?'Training case · no core write':'This sends a decision to the mock SOAP core.')+'</p><form id="decision"><label>Officer ID<input id="officer" required maxlength="60" value="Pilot-01"></label><label>Disposition<select id="outcome">'+['approve','partial','reject','query'].map(k=>'<option '+(k===decision?'selected':'')+'>'+k+'</option>').join('')+'</select></label><label>Amount in rupees<input required id="pay" type="number" min="0" max="'+r.fields.total_billed+'" value="'+amt+'"></label><label>Reason<textarea id="why" required maxlength="400">'+esc(why)+'</textarea></label><p id="msg"></p>'+act('save','Confirm decision','primary')+'</form>')
 $('decision').onsubmit=async e=>{
 e.preventDefault()
 const officer=$('officer').value.trim()
 const amount=+$('pay').value,decision=$('outcome').value,reason=$('why').value.trim()
 if(!officer||!reason||decision!=='query'&&(j.detail.checks.length||decision!==(amount===0?'reject':amount===r.fields.total_billed?'approve':'partial'))){$('msg').textContent='Check amount and decision. Resolve outstanding checks or select query.';return}
 $('save').disabled=true
 try{
 if(j.demo){j.final=[amount,decision,reason];j.events.push({at:Date.now()/1000,what:officer+' · '+r.decision+' '+r.payable_amount+' → '+decision+' '+amount+' · '+reason})}
 else Object.assign(j,await api('review/'+j.key,{amount,decision,reason,officer}))
 persist();modal.close();inspect(j)
 }catch(err){$('msg').textContent=err.message+' Retry the same details.';$('save').disabled=false}
 }
}
function upload(){
 popup('<h2>Receive a claim</h2><p>Use synthetic PDFs or photos only. Combined file size up to 3 MB.</p><form id="receive"><label>Claim ID<input id="cid" required pattern="[a-zA-Z0-9_.\\-]+"></label><label>Policy number<input id="pol" required></label><label>Hospital network<select id="net"><option value="">Unknown</option><option value="1">Network</option><option value="0">Non-network</option></select></label><label>Documents<input type="file" multiple required accept=".pdf,.png,.jpg,.jpeg" id="docs"></label><p id="progress"></p>'+act('send','Queue claim','primary')+'</form>')
 $('receive').onsubmit=async e=>{
 e.preventDefault()
 const input=Array.from($('docs').files),progress=$('progress'),btn=$('send')
 if(sum(input,f=>f.size)>3000000){progress.textContent='Use files totalling under 3 MB.';return}
 btn.disabled=true;progress.textContent='Sending documents…'
 try{
 const docs=await Promise.all(input.map(f=>new Promise((ok,fail)=>{let reader=new FileReader();reader.onload=()=>ok(reader.result.split(',')[1]);reader.onerror=fail;reader.readAsDataURL(f)})))
 const {key}=await api('upload',{claim_id:$('cid').value.trim(),policy_number:$('pol').value.trim(),network:$('net').value===''?null:$('net').value==='1',files:docs})
 files[key]=input.map(f=>URL.createObjectURL(f))
 // Restore evidence after a same-tab reload when browser quota permits.
 try{sessionStorage.setItem('scan-'+key,JSON.stringify(docs))}catch{}
 for(let i=0;i<100;i++){
 await new Promise(ok=>setTimeout(ok,1600))
 const j=await api('job/'+key)
 progress.textContent=j.step||j.status
 if(j.status==='ready'){jobs.unshift({...j,key});persist();if(modal.open&&$('progress')===progress){modal.close();inspect(jobs[0])}else if(view==='desk')home();return}
 if(j.status==='failed')throw Error(j.step)
 }
 throw Error('Time limit reached. Try again.')
 }catch(err){progress.textContent=err.message;btn.disabled=false}
 }
}
function clauses(j){
 const p=policies[j.c.plan]||{}
 popup('<h2>'+esc(j.c.plan)+' policy</h2><p>Clause excerpts from the pack. M7 summarises the dated amendment.</p>'+Object.entries(p).map(([k,v])=>'<h3>§'+k+'</h3><p>'+esc(v)+'</p>').join(''))
}
function chat(j){
 const c=j.c,d=j.detail,r=d.result
 popup('<small>Evidence chat · '+esc(j.claim)+'</small><h2>Ask this claim</h2><p>Search this claim’s pages and its policy. Links open the evidence.</p><div class="tabs">'+['Why this payment?','Any mismatch?','Admission date','Room limit','Co-pay'].map(q=>'<button data-q="'+q+'">'+q+'</button>').join('')+'</div><div id="thread"></div><form id="ask"><label>Question<input id="question" required placeholder="What did the doctor charge?"></label><button class="primary">Find evidence</button></form><div class="actions">'+act('interpret','Interpret clauses locally')+'</div><p id="interpretation">Optional AI · runs on this device. First use may download model weights (~400 MB).</p>')
 const thread=$('thread')
 function ask(q){
 const terms=q.toLowerCase().match(/[a-z]{3,}/g)?.filter(t=>!['was','why','the','and','for','this','how','are','what','did','any','which','patient','that'].includes(t))||[]
 const match=s=>terms.reduce((n,t)=>n+Number(s.toLowerCase().includes(t)),0)
 const lines=j.pages.flatMap((p,i)=>p.text.split('\n').map(t=>({t,i,score:match(t)}))).filter(x=>x.score).sort((a,b)=>b.score-a.score).slice(0,4)
 const rules=Object.entries(policies[c.plan]||{}).filter(([k,t])=>match(t)>0&&k!=='M7').sort((a,b)=>match(b[1])-match(a[1])).slice(0,2)
 let answer=''
 if(/why|payment|payable|deduct|co.?pay|decision/i.test(q))answer=money(r.payable_amount)+' · '+d.reason
 if(/fraud|alert|mismatch|discrepan/i.test(q))answer=(r.fraud_flags.join(', ')||'No automated flags')+' · Printed '+money(c.printed)+' / line sum '+money(c.fields.total_billed)+' · §7.4'
 if(/room/i.test(q))answer=r.claim_type==='daycare'?'Day-care bypasses room and linked charge reductions · M7':'Room limit '+money(d.cap)+' per day · eligible ratio '+d.ratio+'% · §4.1–4.2'
 const block=document.createElement('div')
 block.innerHTML='<hr><b>'+esc(q)+'</b><p>'+esc(answer||(!lines.length&&!rules.length?'No supporting evidence found.':''))+'</p>'+lines.map(l=>'<div>'+esc(l.t)+' <button class="link" data-doc="'+l.i+'">Source '+(l.i+1)+' ↗</button></div>').join('')+rules.map(([k,t])=>'<p>§'+k+' '+esc(t)+'</p>').join('')
 block.querySelectorAll('[data-doc]').forEach(b=>b.onclick=()=>source(j,+b.dataset.doc))
 thread.append(block);block.scrollIntoView({block:'nearest'})
 }
 $('ask').onsubmit=e=>{e.preventDefault();ask($('question').value);$('question').value=''}
 document.querySelectorAll('[data-q]').forEach(b=>b.onclick=()=>ask(b.dataset.q))
 $('interpret').onclick=async()=>{
 const node=$('interpretation')
 const control=$('interpret')
 control.disabled=true
 node.textContent='Loading the on-device language model…'
 let expired=false,worker,cancel
 const timer=setTimeout(()=>{
  expired=true
  worker?.terminate()
  cancel?.(Error('Timeout'))
  node.textContent='Model timed out. Review the policy excerpts. '+contextFallback(j)
  control.disabled=false
 },120000)
 try{
 const refs=policies[c.plan]
 const ids=Array.from(new Set([...(r.fraud_flags.length?['7.4']:[]),...(r.claim_type==='daycare'||d.version==='2027.01'&&c.network===false?['M7']:[]),...Array.from([d.reason,...d.lines.map(l=>l.reason)].join(' ').matchAll(/§(\d+\.\d+)/g),m=>m[1])])).filter(k=>refs?.[k])
 if(!ids.length)throw Error('No applicable policy')
 const context=ids.map((k,i)=>String.fromCharCode(65+i)+'. §'+k+' '+refs[k]).join('\n')
 node.textContent='Matching policy excerpts locally… '+context
 // Use a concise issue description. Keep the complete policy wording on screen.
 const issue=r.fraud_flags.length?r.fraud_flags.map(human).join(', '):
  d.ratio<100?'room rent over limit':d.subtotal>d.eligible?'cataract ceiling':
  d.reason.includes('wait')||d.reason.includes('Initial')?'waiting period':
  r.claim_type==='daycare'?'day care':d.share?'co-payment':'hospital charges'
 const choices=ids.map((k,i)=>String.fromCharCode(65+i)+'. '+refs[k].split(/\s+/).slice(0,12).join(' ')).join('\n')
 const prompt='Which insurance clause applies to '+issue+'? Answer with one letter only.\n'+choices
 let answer
 if(window.LanguageModel&&await window.LanguageModel.availability()!=='unavailable'){
 const session=await window.LanguageModel.create();answer=await session.prompt(prompt);session.destroy()
 }else{
 answer=await new Promise((resolve,reject)=>{
  cancel=reject
  worker=new Worker('/clause-worker.js',{type:'module'})
  worker.onerror=()=>reject(Error('Worker unavailable'))
  worker.onmessage=({data})=>data.failed?reject(Error('Model unavailable')):resolve(data.answer)
  worker.postMessage(prompt)
 })
 }
 if(expired)return
 const index=(answer.trim().match(/^(?:option\s*)?([A-Z])\b/i)?.[1]||'').toUpperCase().charCodeAt(0)-65
 const id=ids[index]
 if(!id){
   node.textContent='Unverified model selection. Review these excerpts. '+context
   return
 }
 node.textContent='AI clause selection · '+c.plan+' §'+id+' — '+refs[id]+' Evidence · '+(id==='7.4'?r.fraud_flags.map(human).join(', '):d.reason)
 }catch{if(!expired)node.textContent='Local model unavailable. Policy excerpts follow. '+contextFallback(j)}
 finally{worker?.terminate();clearTimeout(timer);if(!expired)control.disabled=false}
 }
}
function contextFallback(j){return Object.entries(policies[j.c.plan]||{}).filter(([k])=>k!=='M7'||j.detail.version==='2027.01').map(([k,v])=>'§'+k+' '+v).join(' ')||'Verify membership.'}
async function start(){
 try{
 const examples=await api('examples')
 jobs=examples.map((j,index)=>({...j,index}))
 const history=JSON.parse(localStorage.getItem('starr-v3')||'[]')
 for(const stored of history.filter(s=>s.demo)){
  const fresh=jobs[stored.index]
  if(fresh?.claim===stored.claim)jobs[stored.index]={...stored,pages:fresh.pages,c:{...stored.c,sources:fresh.c.sources,kinds:fresh.c.kinds}}
 }
 for(const stored of history.filter(s=>!s.demo).reverse()){
 try{const j=await api('job/'+stored.key);if(j.status==='ready'){
  jobs.unshift({...j,key:stored.key})
  try{
   const originals=JSON.parse(sessionStorage.getItem('scan-'+stored.key)||'[]')
   files[stored.key]=originals.map(encoded=>{
    const bytes=Uint8Array.from(atob(encoded),c=>c.charCodeAt(0))
    const type=encoded.startsWith('JVBER')?'application/pdf':encoded.startsWith('iVBOR')?'image/png':'image/jpeg'
    return URL.createObjectURL(new Blob([bytes],{type}))
   })
  }catch{}
 }}catch{}
 }
 home()
 }catch(e){main.innerHTML='<h2>Could not open the queue</h2><p>'+esc(e.message)+'</p>'+act('retry','Retry');$('retry').onclick=start}
}
start()
