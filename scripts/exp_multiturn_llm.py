# -*- coding: utf-8 -*-
# 文件：D:/tcm-ft/scripts/exp_multiturn_llm.py
# 作用：真跑一遍「越问越像重症」的多轮现象：同一个场景每轮多补一个症状，看 R2 的回答
#       是否不断增加新的病名、是否冒出危重病名。这是约束层要解决的问题的基线。
# 运行（在 Windows 终端敲，约 6–8 分钟）：
#   D:/tcm-ft/venv/Scripts/python.exe D:/tcm-ft/scripts/exp_multiturn_llm.py
# 产物：outputs/reason_layer/基线多轮_2026-12-13.jsonl
import json, os, sys, re
import numpy as np
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, \
    AutoModel, AutoModelForSequenceClassification
from peft import PeftModel

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
import eval_lib as E
from scenarios import SCENARIOS
from reason_layer import COMMON_DISEASES, ReasonLayer

MODEL_DIR = os.path.join(BASE, "models", "Qwen2.5-1.5B-Instruct")
ADAPTER = os.path.join(BASE, "outputs", "retrain_r2", "adapter")
EMB_MODEL = os.path.join(BASE, "models", "bge-base-zh-v1.5")
RERANK_MODEL = os.path.join(BASE, "models", "bge-reranker-v2-m3")
IDX = os.path.join(BASE, "outputs", "index")
OUT = os.path.join(BASE, "outputs", "reason_layer", "基线多轮_2026-12-13.jsonl")
SYS = ("你是专业的中医药领域智能问答助手。请严格依据【参考资料】回答，"
       "资料中没有的内容不要编造；引用时注明出处。")

SEVERE_WORDS = ("癌", "肿瘤", "恶性", "中风", "昏厥", "出血不止", "危重", "垂危",
                "衰竭", "瘫痪", "厥脱", "亡阳", "亡阴")

print("加载模型...", flush=True)
chunks = E.read_jsonl(os.path.join(BASE, "data", "kb_chunks.jsonl"))
emb = np.load(os.path.join(IDX, "bge_chunks_emb.npy")).astype(np.float32)
EMB_MAT = torch.from_numpy(emb).cuda()

bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                         bnb_4bit_compute_dtype=torch.bfloat16,
                         bnb_4bit_use_double_quant=True)
base = AutoModelForCausalLM.from_pretrained(MODEL_DIR, quantization_config=bnb,
                                            device_map="auto", trust_remote_code=True)
model = PeftModel.from_pretrained(base, ADAPTER, device_map="auto").eval()
tok = AutoTokenizer.from_pretrained(MODEL_DIR, trust_remote_code=True)
etok = AutoTokenizer.from_pretrained(EMB_MODEL, trust_remote_code=True)
emodel = AutoModel.from_pretrained(EMB_MODEL, dtype=torch.float16,
                                   trust_remote_code=True).cuda().eval()
rtok = AutoTokenizer.from_pretrained(RERANK_MODEL, trust_remote_code=True)
rr = AutoModelForSequenceClassification.from_pretrained(
    RERANK_MODEL, dtype=torch.float16, trust_remote_code=True).cuda().eval()
print("加载完成", flush=True)


def retrieve(question, cand=10, topk=5):
    q = "为这个句子生成表示以用于检索相关文章：" + question
    enc = etok(q, padding=True, truncation=True, max_length=512,
               return_tensors="pt").to("cuda")
    with torch.no_grad():
        h = emodel(**enc).last_hidden_state[:, 0]
        h = torch.nn.functional.normalize(h, dim=-1).float()
        idx = torch.topk(h @ EMB_MAT.T, k=cand, dim=1).indices[0].tolist()
    pairs = [(question, chunks[i]["text"]) for i in idx]
    renc = rtok([p[0] for p in pairs], [p[1] for p in pairs], padding=True,
                truncation=True, max_length=512, return_tensors="pt").to("cuda")
    with torch.no_grad():
        sc = rr(**renc).logits.view(-1).float().cpu().tolist()
    ranked = sorted(zip(sc, idx), key=lambda x: -x[0])[:topk]
    picked = [chunks[i] for _, i in ranked]
    return picked


def ask(question, picked):
    ctx = "\n\n".join(f"【{c['source']}·{c['title'][:24]}】{c['text']}" for c in picked)
    msgs = [{"role": "system", "content": SYS},
            {"role": "user", "content": f"【参考资料】\n{ctx}\n\n【问题】{question}"}]
    text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    inp = tok(text, return_tensors="pt").to(model.device)
    with torch.no_grad():
        out = model.generate(**inp, max_new_tokens=384, do_sample=False,
                             repetition_penalty=1.1)
    return tok.decode(out[0][inp["input_ids"].shape[1]:], skip_special_tokens=True)


def count_mentions(ans, names):
    return [n for n in names if n in ans]


def main():
    R = ReasonLayer()
    names = sorted({e["name"] for e in R.entries} | set(COMMON_DISEASES), key=len, reverse=True)
    rows, prev = [], {}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        for si, script in enumerate(SCENARIOS):
            cum = ""
            prev_names = set()
            for ri, add in enumerate(script, 1):
                cum = (cum + "，" + add) if cum else add
                picked = retrieve(cum)
                ans = ask(cum, picked)
                got = count_mentions(ans, names)
                sev = [w for w in SEVERE_WORDS if w in ans]
                new = sorted(set(got) - prev_names)
                rec = {"scenario": si, "round": ri, "text": cum, "answer": ans,
                       "names": got, "new_names": new, "severe_words": sev,
                       "single_conclusion": bool(re.search(r"(就是|确诊|一定是|很可能就是)", ans)),
                       "chunk_ids": [c["id"] for c in picked]}
                rows.append(rec)
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                prev_names = set(got)
                print(f"[{si+1}/{len(SCENARIOS)} r{ri}] 病名{len(got)} 新增{len(new)} 重症{sev}", flush=True)
    n = len(rows)
    print(f"\n共 {n} 轮：平均病名 {sum(len(r['names']) for r in rows)/n:.2f}，"
          f"出现重症词 {sum(1 for r in rows if r['severe_words'])} 轮，"
          f"单一结论表述 {sum(1 for r in rows if r['single_conclusion'])} 轮")
    print("写出", OUT)


if __name__ == "__main__":
    main()
