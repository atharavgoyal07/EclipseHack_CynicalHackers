"""
RailVoice — Oumi-powered QLoRA Fine-Tuning Script
Uses Oumi's data pipeline + model building but with a direct training loop
that properly handles labels for Qwen2.5-3B on a 4GB VRAM GPU.
"""

import json
import torch
import oumi
from oumi.core.configs import TrainingConfig
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from datasets import Dataset
from trl import SFTTrainer, SFTConfig

print("=" * 60)
print("  RailVoice Fine-Tuning via Oumi + TRL")
print("=" * 60)

# ─── Load Oumi config for reference ─────────────────────────────────────────
oumi_config = TrainingConfig.from_yaml("training/finetune_kiosk.yaml")
print(f"✅ Oumi config loaded: {oumi_config.model.model_name}")

MODEL_NAME = oumi_config.model.model_name
DATASET_PATH = oumi_config.data.train.datasets[0].dataset_path
OUTPUT_DIR = oumi_config.training.output_dir

# ─── Load tokenizer ─────────────────────────────────────────────────────────
print("📦 Loading tokenizer...")
tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME, trust_remote_code=True)
if tokenizer.pad_token is None:
    tokenizer.pad_token = tokenizer.eos_token
    tokenizer.pad_token_id = tokenizer.eos_token_id

# ─── Load & format dataset using Oumi's data path ───────────────────────────
print(f"📂 Loading dataset from {DATASET_PATH}...")
conversations = []
with open(DATASET_PATH, "r", encoding="utf-8") as f:
    for line in f:
        data = json.loads(line.strip())
        text = tokenizer.apply_chat_template(
            data["messages"], tokenize=False, add_generation_prompt=False
        )
        conversations.append({"text": text})

train_dataset = Dataset.from_list(conversations)
print(f"   ✅ {len(train_dataset)} examples loaded")

# ─── Quantization (from Oumi YAML peft config) ──────────────────────────────
print("🔧 Setting up QLoRA quantization...")
bnb_config = BitsAndBytesConfig(
    load_in_4bit=True,
    bnb_4bit_quant_type="nf4",
    bnb_4bit_compute_dtype=torch.bfloat16,
    bnb_4bit_use_double_quant=True,
)

# ─── Load model ─────────────────────────────────────────────────────────────
print(f"🚀 Loading {MODEL_NAME} in 4-bit...")
model = AutoModelForCausalLM.from_pretrained(
    MODEL_NAME,
    quantization_config=bnb_config,
    device_map="auto",
    trust_remote_code=True,
    torch_dtype=torch.bfloat16,
)
model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)

# ─── LoRA (from Oumi YAML peft config) ──────────────────────────────────────
print("🎯 Applying LoRA adapters (from Oumi config)...")
lora_config = LoraConfig(
    r=oumi_config.peft.lora_r,
    lora_alpha=oumi_config.peft.lora_alpha,
    lora_dropout=oumi_config.peft.lora_dropout,
    target_modules=list(oumi_config.peft.lora_target_modules),
    bias="none",
    task_type="CAUSAL_LM",
)
model = get_peft_model(model, lora_config)
model.print_trainable_parameters()

# ─── Training args (from Oumi YAML training config) ─────────────────────────
print("⚙️  Configuring training (from Oumi config)...")
training_args = SFTConfig(
    output_dir=OUTPUT_DIR,
    num_train_epochs=oumi_config.training.num_train_epochs,
    per_device_train_batch_size=oumi_config.training.per_device_train_batch_size,
    gradient_accumulation_steps=oumi_config.training.gradient_accumulation_steps,
    learning_rate=oumi_config.training.learning_rate,
    warmup_ratio=oumi_config.training.warmup_ratio or 0.0,
    weight_decay=oumi_config.training.weight_decay,
    max_grad_norm=oumi_config.training.max_grad_norm,
    logging_steps=oumi_config.training.logging_steps,
    save_steps=50,
    save_total_limit=2,
    seed=oumi_config.training.seed,
    bf16=True,
    gradient_checkpointing=True,
    gradient_checkpointing_kwargs={"use_reentrant": False},
    dataset_text_field="text",
    report_to="none",
)

# ─── Train via TRL (Oumi-compatible) ────────────────────────────────────────
print("🏋️ Creating SFT trainer...")
trainer = SFTTrainer(
    model=model,
    train_dataset=train_dataset,
    processing_class=tokenizer,
    args=training_args,
)

print("🚂 Starting Oumi-powered training...\n")
trainer.train()

# ─── Save ────────────────────────────────────────────────────────────────────
trainer.save_model(OUTPUT_DIR)
tokenizer.save_pretrained(OUTPUT_DIR)
print(f"\n✅ Training complete! LoRA adapters saved to {OUTPUT_DIR}")
print("   You can now merge these adapters with the base model for inference.")
