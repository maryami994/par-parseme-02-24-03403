"""Compatibility bridge for the guide's ``load_llm`` import."""
from __future__ import annotations

from typing import Any

from src.common import load_cfg


def load_llm(cfg: dict[str, Any] | None = None) -> tuple[Any, Any]:
    """Load the pinned chat model the same way M1/M2 do (4-bit, greedy-ready)."""
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    cfg = cfg or load_cfg()
    name = cfg["model_name"]
    rev = dict(revision=cfg["model_revision"]) if cfg.get("model_revision") else {}
    dtype = (
        torch.bfloat16
        if torch.cuda.is_available() and torch.cuda.get_device_capability()[0] >= 8
        else torch.float16
    )
    bnb = BitsAndBytesConfig(
        load_in_4bit=True, bnb_4bit_compute_dtype=dtype, bnb_4bit_quant_type="nf4"
    )
    tok = AutoTokenizer.from_pretrained(name, padding_side="left", **rev)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        name, quantization_config=bnb, device_map="auto", torch_dtype=dtype, **rev
    )
    return tok, model.eval()
