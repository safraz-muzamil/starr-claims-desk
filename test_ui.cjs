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
 vm.runInContext('source(selected,0,"53500")',env)
 assert(nodes.inner.innerHTML.includes('<mark>53500</mark>'))
 vm.runInContext('operations()',env)
 assert(nodes.main.innerHTML.includes('Policy impact'))
 console.log('Local DOM stub: seven demo rows + restored upload, detail, highlights and operations passed')
})
