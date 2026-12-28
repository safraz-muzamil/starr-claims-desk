const fs=require('node:fs'), vm=require('node:vm'),assert=require('node:assert/strict')
// Offline rendering smoke test. A stub document is enough for these pure views.
const {execFileSync}=require('node:child_process')
const ex=JSON.parse(execFileSync('python3',['-c','import json; from examples import examples; print(json.dumps(examples()))']))
const nodes={},el=id=>nodes[id]??={innerHTML:'',value:'',showModal(){this.open=true},close(){this.open=false},querySelectorAll(){return []}}
const env={document:{getElementById:el,querySelectorAll:()=>[]},localStorage:{getItem:()=>JSON.stringify([{key:'x'},...ex.map((j,index)=>({...j,index}))]),setItem(){}},fetch:async url=>({ok:true,json:async()=>url==='/api/examples'?ex:{...ex[0],claim:'local'}}),scrollTo(){},console}
vm.createContext(env)
for(const file of ['public/policies.js','public/app.js'])vm.runInContext(fs.readFileSync(file,'utf8'),env)
setImmediate(()=>{
 assert(nodes.main.innerHTML.includes('Review queue'))
 assert(nodes.rows.innerHTML.includes('local'))
 for(const j of ex)assert(nodes.rows.innerHTML.includes(j.claim))
 vm.runInContext('inspect(jobs.find(j=>j.claim==="DEMO-101"))',env)
 assert(nodes.main.innerHTML.includes('₹40,200'))
 assert(nodes.main.innerHTML.includes('₹5,500'))
 vm.runInContext('source(selected,0,"53,500","total_billed")',env)
 assert(nodes.inner.innerHTML.includes('<mark>53,500</mark>'))
 assert(nodes.main.innerHTML.includes('/api/scans/DEMO-101.pdf'))
 assert(nodes.inner.innerHTML.includes('/api/scans/DEMO-101/1.jpg'))
 assert(nodes.inner.innerHTML.includes('focusRow'))
 vm.runInContext('source(selected,1,"Dengue fever","diagnosis")',env)
 assert(nodes.inner.innerHTML.includes('/api/scans/DEMO-101/2.jpg'))
 assert(nodes.inner.innerHTML.includes('focusRow'))
 vm.runInContext('operations()',env)
 assert(nodes.main.innerHTML.includes('Policy impact'))
 console.log('Local DOM stub: seven demo rows + restored upload, detail, highlights and operations passed')
})

setImmediate(async()=>{
 let prompt,answer='A'
 env.setTimeout=setTimeout
 env.clearTimeout=clearTimeout
 env.window={}
 env.Worker=class {
  postMessage(input){prompt=input;this.onmessage({data:{answer}})}
  terminate(){}
 }
 vm.runInContext('chat(jobs.find(j=>j.claim==="DEMO-101"))',env)
 await nodes.interpret.onclick()
 assert(prompt.includes('total mismatch'))
 assert(!prompt.includes('Rohan')&&!prompt.includes('40200'))
 assert(nodes.interpretation.textContent.includes('Smart §7.4'))
 answer='Z'
 await nodes.interpret.onclick()
 assert(nodes.interpretation.textContent.includes('Unverified model selection'))
 console.log('Stubbed clause worker: valid choice, invalid choice and minimized prompt passed')
})
