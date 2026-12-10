"""Locust load test for demo API.

Usage:
  locust -f demo/loadtest/locustfile.py --host http://127.0.0.1:8000
"""
from __future__ import annotations

import json
import random
from pathlib import Path

from locust import HttpUser, between, task

ROOT = Path(__file__).resolve().parents[2]
SPLITS = ROOT / "data" / "splits"

LANGS = ["FR", "EL", "FA", "HE", "JA"]
EXAMPLES: list[tuple[str, str]] = []
for lang in LANGS:
    p = SPLITS / f"{lang}.dev.json"
    if p.exists():
        rows = json.loads(p.read_text(encoding="utf-8"))[:20]
        for r in rows:
            EXAMPLES.append((lang, r.get("text", "")))
if not EXAMPLES:
    EXAMPLES = [("FR", "Il a pris une décision importante.")]


class DemoUser(HttpUser):
    wait_time = between(1, 3)

    @task(5)
    def paraphrase(self):
        lang, text = random.choice(EXAMPLES)
        self.client.post("/paraphrase", json={
            "sentence": text,
            "language": lang,
            "system": "m3_pooled_hint_s12_hint_retry",
            "hint_mode": "auto",
        }, name="/paraphrase")

    @task(1)
    def health(self):
        self.client.get("/health", name="/health")
