"""M3 LoRA fine-tuning on the shared train splits."""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import torch
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from torch.utils.data import DataLoader, Dataset
from transformers import (
    DataCollatorForSeq2Seq,
    Trainer,
    TrainingArguments,
)

from src.common import load_cfg, load_seeds, log_result, set_seed
from src.data import load_file
from src.generate import build_messages
from src.idiom_finder import load_llm


class M3ConfigError(Exception):
    """Raised when M3 options do not match the team configuration."""

    def __init__(self, message: str) -> None:
        super().__init__(message)


class ParaphraseDataset(Dataset):
    """Tokenized prompt/answer pairs with loss computed only on the answer."""

    def __init__(
        self,
        rows: list[dict[str, Any]],
        tokenizer: Any,
        cfg: dict[str, Any],
        max_len: int,
        use_hint: bool = False,
    ) -> None:
        self.items: list[dict[str, list[int]]] = []
        skipped = 0
        text_key = cfg["text_key"]
        paraphrase_key = cfg["paraphrase_key"]
        for row in rows:
            text = row.get(text_key)
            answer = row.get(paraphrase_key)
            if not text or not answer:
                continue
            hint = str(row.get(cfg["idiom_key"]) or "") if use_hint else None
            prompt = tokenizer.apply_chat_template(
                build_messages(text, [], hint=hint, cfg=cfg),
                tokenize=False,
                add_generation_prompt=True,
            )
            prompt_ids = tokenizer(prompt, add_special_tokens=False)["input_ids"]
            answer_ids = tokenizer(
                str(answer) + tokenizer.eos_token, add_special_tokens=False
            )["input_ids"]
            if len(prompt_ids) + len(answer_ids) > max_len:
                skipped += 1
                continue
            ids = (prompt_ids + answer_ids)[:max_len]
            labels = ([-100] * len(prompt_ids) + answer_ids)[:max_len]
            self.items.append(
                {
                    "input_ids": ids,
                    "attention_mask": [1] * len(ids),
                    "labels": labels,
                }
            )
        if skipped:
            print(f"skipped {skipped} rows longer than --max-len {max_len}")
        if not self.items:
            raise M3ConfigError("no rows fit --max-len; increase --max-len")

    def __len__(self) -> int:
        return len(self.items)

    def __getitem__(self, index: int) -> dict[str, list[int]]:
        return self.items[index]


def load_rows(
    mode: str,
    lang: str | None,
    cfg: dict[str, Any],
    max_samples: int | None,
    split: str = "train",
) -> list[dict[str, Any]]:
    """Load split rows from data/splits for pooled mode or one language."""
    if mode == "pooled":
        languages = list(cfg["languages"])
        language_field = "ALL"
    else:
        if lang not in cfg["languages"]:
            raise M3ConfigError(f"--lang must be one of {cfg['languages']}")
        languages = [lang]
        language_field = lang
    rows: list[dict[str, Any]] = []
    for code in languages:
        path = Path("data/splits") / f"{code}.{split}.json"
        if not path.exists():
            continue
        rows.extend(load_file(str(path)))
    if max_samples is not None:
        rows = rows[:max_samples]
    if not rows:
        raise M3ConfigError(f"no {split} rows for {language_field}")
    return rows


def token_accuracy(
    model: Any, dataset: Dataset, tokenizer: Any, batch_size: int = 1
) -> float:
    """Compute answer-token accuracy without storing all logits."""
    loader = DataLoader(
        dataset,
        batch_size=batch_size,
        shuffle=False,
        collate_fn=DataCollatorForSeq2Seq(
            tokenizer, padding=True, label_pad_token_id=-100
        ),
    )
    was_training = model.training
    model.eval()
    correct = 0
    total = 0
    for batch in loader:
        inputs = {key: value.to(model.device) for key, value in batch.items()}
        with torch.no_grad():
            logits = model(
                input_ids=inputs["input_ids"], attention_mask=inputs["attention_mask"]
            ).logits
        predicted = torch.argmax(logits[:, :-1, :], dim=-1)
        labels = inputs["labels"][:, 1:]
        mask = labels != -100
        correct += int(((predicted == labels) & mask).sum())
        total += int(mask.sum())
        del logits, predicted, labels, mask, batch, inputs
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    if was_training:
        model.train()
    return correct / max(1, total)


def main() -> None:
    """Train one LoRA adapter and save it outside Git."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("pooled", "per_language"), default="pooled")
    parser.add_argument("--lang", default=None)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--lr", type=float, default=2e-4)
    parser.add_argument("--max-samples", type=int, default=None)
    parser.add_argument("--max-len", type=int, default=384)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--accum-steps", type=int, default=4)
    parser.add_argument("--eval", action="store_true")
    parser.add_argument("--eval-max-samples", type=int, default=None)
    parser.add_argument("--train-hint", action="store_true")
    parser.add_argument("--resume-from-checkpoint", default=None)
    parser.add_argument("--save-checkpoints", action="store_true")
    parser.add_argument("--max-steps", type=int, default=-1)
    args = parser.parse_args()

    cfg = load_cfg()
    seeds = load_seeds()
    seed = args.seed if args.seed is not None else seeds["seeds"][0]
    set_seed(seed)
    rows = load_rows(args.mode, args.lang, cfg, args.max_samples)

    tokenizer, model = load_llm(cfg)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    model.config.use_cache = False
    model = prepare_model_for_kbit_training(model)
    model = get_peft_model(
        model,
        LoraConfig(
            r=16,
            lora_alpha=32,
            lora_dropout=0.05,
            bias="none",
            task_type="CAUSAL_LM",
            target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
        ),
    )
    model.print_trainable_parameters()

    label = args.lang if args.mode == "per_language" else "pooled"
    if args.train_hint:
        label = f"{label}_hint"
    out_dir = Path("results/adapters") / label / f"seed{seed}"
    dataset = ParaphraseDataset(rows, tokenizer, cfg, args.max_len, use_hint=args.train_hint)
    eval_dataset = None
    if args.eval:
        eval_rows = load_rows(args.mode, args.lang, cfg, args.eval_max_samples, "dev")
        eval_dataset = ParaphraseDataset(eval_rows, tokenizer, cfg, args.max_len)
    training_args = TrainingArguments(
        output_dir=str(out_dir),
        per_device_train_batch_size=args.batch_size,
        gradient_accumulation_steps=args.accum_steps,
        num_train_epochs=args.epochs,
        max_steps=args.max_steps,
        learning_rate=args.lr,
        warmup_ratio=0.03,
        lr_scheduler_type="cosine",
        fp16=True,
        logging_steps=5,
        save_strategy="epoch" if args.save_checkpoints else "no",
        save_total_limit=2 if args.save_checkpoints else None,
        report_to=[],
        seed=seed,
        eval_strategy="no",
        prediction_loss_only=True,
    )
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=dataset,
        eval_dataset=eval_dataset,
        data_collator=DataCollatorForSeq2Seq(
            tokenizer, padding=True, label_pad_token_id=-100
        ),
    )
    trainer.train(resume_from_checkpoint=args.resume_from_checkpoint)
    if args.eval:
        language = "ALL" if args.mode == "pooled" else label
        variant = f"{args.mode}_{label}"
        metrics = trainer.evaluate()
        eval_loss = float(metrics["eval_loss"])
        log_result("M3", variant, language, seed, "dev", "eval_loss", eval_loss)
        print("validation loss:", eval_loss)
        accuracy = token_accuracy(model, eval_dataset, tokenizer, batch_size=1)
        log_result("M3", variant, language, seed, "dev", "token_accuracy", accuracy)
        print("validation token accuracy:", accuracy)
    out_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(str(out_dir))
    tokenizer.save_pretrained(str(out_dir))
    log_result(
        "M3",
        f"{args.mode}_{label}",
        "ALL" if args.mode == "pooled" else label,
        seed,
        "train",
        "train_rows",
        len(dataset),
    )
    print(f"adapter saved to {out_dir}; evaluation waits for the M2 handoff")


if __name__ == "__main__":
    main()
