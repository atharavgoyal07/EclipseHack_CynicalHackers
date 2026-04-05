"""
Preprocess the kiosk JSONL to include 'labels' for Oumi training.
Oumi's text_sft dataset tokenizes messages into input_ids + attention_mask,
but does NOT create labels. The OUMI trainer needs labels to compute loss.

This script reads the original JSONL, tokenizes with Qwen's chat template,
and saves a new JSONL where each line has input_ids, attention_mask, AND labels.
"""

import json
from transformers import AutoTokenizer

MODEL_NAME = "Qwen/Qwen2.5-3B-Instruct"
INPUT_PATH = "training/data/kiosk_finetune.jsonl"
OUTPUT_PATH = "training/data/kiosk_finetune_with_labels.jsonl"

print("Loading tokenizer...")
tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME, trust_remote_code=True)

print(f"Reading {INPUT_PATH}...")
with open(INPUT_PATH, "r", encoding="utf-8") as f:
    raw_data = [json.loads(line.strip()) for line in f if line.strip()]

print(f"Processing {len(raw_data)} conversations...")
processed = []
for conv in raw_data:
    messages = conv["messages"]
    
    # Tokenize the full conversation using the chat template
    text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=False)
    encoded = tokenizer(text, truncation=True, max_length=512)
    
    input_ids = encoded["input_ids"]
    attention_mask = encoded["attention_mask"]
    
    # For causal LM SFT: labels = input_ids (model internally shifts them)
    # Replace pad positions with -100 so they don't contribute to loss
    labels = [
        tok_id if mask == 1 else -100
        for tok_id, mask in zip(input_ids, attention_mask)
    ]
    
    processed.append({
        "input_ids": input_ids,
        "attention_mask": attention_mask,
        "labels": labels,
    })

print(f"Writing {len(processed)} examples to {OUTPUT_PATH}...")
with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
    for item in processed:
        f.write(json.dumps(item) + "\n")

print(f"Done! Avg sequence length: {sum(len(p['input_ids']) for p in processed) / len(processed):.0f} tokens")
