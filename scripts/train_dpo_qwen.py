"""Sovereign AI: Local DPO Fine-Tuning Script for Qwen 2.5 Coder 7B using cagent verified traces."""

import os
from pathlib import Path
import sys

def main():
    """
    Direct Preference Optimization (DPO) training pipeline using HuggingFace TRL & Unsloth.
    Fine-tunes Qwen/Qwen2.5-Coder-7B-Instruct using sandbox verification traces.
    """
    dataset_path = Path("./datasets/distillation/cagent_dpo_pairs.jsonl")
    output_dir = Path("./models/qwen2.5-coder-cagent-dpo")

    print("[*] cagent Sovereign AI Distillation Flywheel")
    print(f"    Dataset: {dataset_path}")
    print(f"    Base Model: Qwen/Qwen2.5-Coder-7B-Instruct")
    print(f"    Output: {output_dir}")

    if not dataset_path.exists():
        print(f"[!] Dataset not found at {dataset_path}.")
        print("    Run 'cagent export-dpo' during agent runs to collect verified traces first.")
        return

    print("""
--------------------------------------------------------------------------
To start training on your local GPU or cloud instance (A100 / RTX 4090):
--------------------------------------------------------------------------
1. Install Unsloth / TRL:
   pip install "unsloth[colab-new] @ git+https://github.com/unslothai/unsloth.git"
   pip install trl peft bitsandbytes

2. Run DPO training:
   python -c "
from unsloth import FastLanguageModel, PatchDPOTrainer
from trl import DPOTrainer, DPOConfig
from datasets import load_dataset

model, tokenizer = FastLanguageModel.from_pretrained(
    model_name = 'Qwen/Qwen2.5-Coder-7B-Instruct',
    max_seq_length = 4096,
    load_in_4bit = True,
)

model = FastLanguageModel.get_peft_model(
    model,
    r = 16,
    target_modules = ['q_proj', 'k_proj', 'v_proj', 'o_proj', 'gate_proj', 'up_proj', 'down_proj'],
    lora_alpha = 16,
    lora_dropout = 0,
    bias = 'none',
)

dataset = load_dataset('json', data_files='datasets/distillation/cagent_dpo_pairs.jsonl')

dpo_trainer = DPOTrainer(
    model = model,
    ref_model = None,
    args = DPOConfig(
        per_device_train_batch_size = 2,
        gradient_accumulation_steps = 4,
        warmup_ratio = 0.1,
        num_train_epochs = 3,
        learning_rate = 5e-6,
        fp16 = True,
        logging_steps = 10,
        output_dir = './models/qwen2.5-coder-cagent-dpo',
    ),
    beta = 0.1,
    train_dataset = dataset['train'],
    tokenizer = tokenizer,
    max_length = 4096,
    max_prompt_length = 1024,
)

dpo_trainer.train()
model.save_pretrained_merged('./models/qwen-cagent-final', tokenizer, save_method='merged_16bit')
"
--------------------------------------------------------------------------
3. Export to Ollama for 100% Offline Zero-Token Cost Execution:
   ollama create cagent-7b -f Modelfile
--------------------------------------------------------------------------
""")

if __name__ == "__main__":
    main()
