import time, torch, os
from transformers import AutoModelForCausalLM, AutoTokenizer
MD=r"D:/tcm-ft/models/Qwen2.5-1.5B-Instruct"
t0=time.time(); tok=AutoTokenizer.from_pretrained(MD, trust_remote_code=True)
print("tokenizer loaded %.1fs"%(time.time()-t0), flush=True)
t1=time.time(); m=AutoModelForCausalLM.from_pretrained(MD, torch_dtype=torch.bfloat16, device_map="auto", trust_remote_code=True)
print("model loaded %.1fs on %s"%(time.time()-t1, m.device), flush=True); m.eval()
msgs=[{"role":"user","content":"人参的主要功效是什么？"}]
txt=tok.apply_chat_template(msgs,tokenize=False,add_generation_prompt=True)
inp=tok(txt,return_tensors="pt").to(m.device)
t2=time.time()
with torch.no_grad(): out=m.generate(**inp,max_new_tokens=128,do_sample=False,repetition_penalty=1.1)
print("1-question generate %.1fs, ~%.1f tok/s"%(time.time()-t2,128/(time.time()-t2)), flush=True)
print("ANSWER:", tok.decode(out[0][inp['input_ids'].shape[1]:],skip_special_tokens=True), flush=True)
