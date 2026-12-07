"""M4 reranker: meaning, fluency and diversity-aware selection.

Meaning is LaBSE cosine similarity between the source sentence and a candidate.
Fluency is the geometric-mean token probability of the candidate under the same
pinned Qwen model that generated it.  Diversity is a greedy MMR penalty over the
tokens changed in already-selected sentences of the same language, because the
official diversity metric is computed on exactly those changed tokens.
"""
from __future__ import annotations

import difflib
import re
from typing import Sequence

import regex

from src.m4_verify import PUNCT


def _norm_token(token: str) -> str:
    return regex.sub(PUNCT, "", token).lower()


def changed_tokens(source: str, output: str) -> set[str]:
    """Tokens the candidate changed, as the official diversity metric sees them."""
    src, hyp = source.split(), output.split()
    changed = [
        token
        for tag, _, _, j1, j2 in difflib.SequenceMatcher(None, src, hyp).get_opcodes()
        if tag != "equal"
        for token in hyp[j1:j2]
    ]
    tokens = {_norm_token(token) for token in changed}
    tokens.discard("")
    if not tokens:  # only punctuation changed, or Japanese has no spaces
        tokens = {_norm_token(token) for token in hyp}
        tokens.discard("")
    return tokens


def jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 0.0
    return len(a & b) / len(a | b)


class LabseScorer:
    """Pinned multilingual sentence encoder used only for meaning similarity."""

    def __init__(self, name: str, revision: str | None = None, device: str | None = None,
                 max_seq_length: int = 256):
        from sentence_transformers import SentenceTransformer

        kw: dict[str, str] = {}
        if revision:
            kw["revision"] = revision
        if device:
            kw["device"] = device
        self.model = SentenceTransformer(name, **kw)
        self.model.max_seq_length = max_seq_length

    def score(self, source: str, candidates: Sequence[str]) -> list[float]:
        if not candidates:
            return []
        import numpy as np  # sentence-transformers already depends on it

        texts = [source] + list(candidates)
        emb = self.model.encode(
            texts,
            normalize_embeddings=True,
            convert_to_numpy=True,
            batch_size=16,
            show_progress_bar=False,
        )
        return [float(x) for x in np.asarray(emb[1:]) @ np.asarray(emb[0])]


class TokenOverlapScorer:
    """CPU fallback for --dry; never used for a reported number."""

    def score(self, source: str, candidates: Sequence[str]) -> list[float]:
        src = set(re.findall(r"\w+", source.lower()))
        out = []
        for candidate in candidates:
            cand = set(re.findall(r"\w+", candidate.lower()))
            out.append(len(src & cand) / max(1, len(src | cand)))
        return out


class FluencyScorer:
    """Mean token probability of a text under the generator LM."""

    def __init__(self, tok, model, max_length: int = 256):
        self.tok = tok
        self.model = model
        self.max_length = max_length

    def score(self, texts: Sequence[str], batch_size: int = 4) -> list[float]:
        if not texts:
            return []
        import torch
        import torch.nn.functional as functional

        device = self.model.device
        scores: list[float] = []
        for start in range(0, len(texts), batch_size):
            batch = list(texts[start:start + batch_size])
            enc = self.tok(
                batch,
                return_tensors="pt",
                padding=True,
                truncation=True,
                max_length=self.max_length,
                add_special_tokens=False,
            )
            enc = {key: value.to(device) for key, value in enc.items()}
            labels = enc["input_ids"].clone()
            labels[enc["attention_mask"] == 0] = -100
            with torch.no_grad():
                logits = self.model(**enc).logits
            shift_logits = logits[:, :-1, :].contiguous()
            shift_labels = labels[:, 1:].contiguous()
            losses = functional.cross_entropy(
                shift_logits.view(-1, shift_logits.size(-1)),
                shift_labels.view(-1),
                reduction="none",
                ignore_index=-100,
            ).view(shift_labels.size())
            counts = (shift_labels != -100).sum(dim=1).clamp(min=1)
            means = losses.sum(dim=1) / counts
            probabilities = torch.exp(-means).clamp(0.0, 1.0)
            for value, count in zip(probabilities.tolist(), counts.tolist()):
                scores.append(float(value) if count else 0.5)
        return scores


def quality(semantic: float, elimination: float, fluency: float, args) -> float:
    """Weighted quality score used by row 8."""
    return (
        args.semantic_weight * semantic
        + args.elimination_weight * elimination
        + args.fluency_weight * fluency
    )


def mmr_choice(
    qualities: Sequence[float],
    signatures: Sequence[set[str]],
    selected_signatures: Sequence[set[str]],
    weight: float,
) -> tuple[int, float, list[float]]:
    """Pick the candidate maximising quality - weight * max Jaccard(selected)."""
    values, penalties = [], []
    for i, score in enumerate(qualities):
        penalty = max((jaccard(signatures[i], chosen) for chosen in selected_signatures), default=0.0)
        penalties.append(penalty)
        values.append(score - weight * penalty)
    best = max(range(len(values)), key=values.__getitem__) if values else 0
    return best, penalties[best] if penalties else 0.0, values
