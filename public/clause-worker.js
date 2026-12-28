// Only receive non-identifying rule facts and published clause options.
// Inference must not block the officer's review controls.
self.onmessage=async ({data})=>{
 try{
  const {pipeline,env}=await import('https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.7.2')
  env.allowLocalModels=false
  env.backends.onnx.wasm.numThreads=1
  const model=await pipeline('text-generation','onnx-community/Qwen2.5-0.5B-Instruct',{dtype:'q4',device:'wasm'})
  const out=await model([{role:'user',content:data}],{max_new_tokens:4,do_sample:false})
  self.postMessage({answer:out[0].generated_text.at(-1).content})
 }catch{self.postMessage({failed:true})}
}
