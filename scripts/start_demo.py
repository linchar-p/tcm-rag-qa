# -*- coding: utf-8 -*-
# 文件：D:/tcm-ft/scripts/start_demo.py
# 作用：加载「4bit 量化基座 + 已训好的 LoRA 适配器」，进入对话循环回答问题
# 运行方式（在 Windows 终端敲，不要在这里敲）：
#   D:/tcm-ft/venv/Scripts/python.exe D:/tcm-ft/scripts/start_demo.py
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
from peft import PeftModel

# 基座模型目录（已下载到 D 盘）
MODEL_DIR = r"D:\tcm-ft\models\Qwen2.5-1.5B-Instruct"
# 微调适配器目录（已训练好，73.9MB）
ADAPTER = r"D:\tcm-ft\outputs\qwen15-tcm-lora"
# 系统提示词
SYS = "你是专业的中医药领域智能问答助手，回答应准确、严谨，必要时说明出处与注意事项。"

print("正在加载模型（4bit 基座 + LoRA 适配器）...")

# ① 4bit 量化加载基座（显存从 ~3GB 降到 ~1GB）
bnb = BitsAndBytesConfig(
    load_in_4bit=True,
    bnb_4bit_quant_type="nf4",
    bnb_4bit_compute_dtype=torch.bfloat16,
    bnb_4bit_use_double_quant=True,
)
base = AutoModelForCausalLM.from_pretrained(
    MODEL_DIR, quantization_config=bnb, device_map="auto", trust_remote_code=True
)

# ② 叠加 LoRA 适配器（这就是"微调后模型"）。
#    若只想用未微调的基座对比，把下面这行删掉，并改成：model = base
model = PeftModel.from_pretrained(base, ADAPTER, device_map="auto")
model.eval()

tok = AutoTokenizer.from_pretrained(MODEL_DIR, trust_remote_code=True)
print("加载完成，可以开始提问（输入 q 退出）")

# ③ 对话循环
while True:
    q = input("\n问（输入 q 退出）: ")
    if q.strip().lower() == "q":
        break
    msgs = [{"role": "system", "content": SYS}, {"role": "user", "content": q}]
    text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    inp = tok(text, return_tensors="pt").to(model.device)
    with torch.no_grad():
        out = model.generate(
            **inp, max_new_tokens=256, do_sample=False, repetition_penalty=1.1
        )
    ans = tok.decode(out[0][inp["input_ids"].shape[1]:], skip_special_tokens=True)
    print("答:", ans)
