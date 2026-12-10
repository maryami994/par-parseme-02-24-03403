"""Stepped load test of the public IdiomClear Space (Gradio API, endpoint /run).

Each simulated user picks a dev sentence, posts it to /gradio_api/call/run and reads the
result stream. One request = both steps; its end-to-end time is reported as
"paraphrase (end-to-end)". The load rises in 60-second steps and stops early once more
than 10% of requests fail.

Run (from the repository root, after `pip install locust`):
  locust -f proof/bonus/cloud_loadtest/locustfile_space.py --headless \
      --host https://12412mohamed-idiomclear-demo.hf.space \
      --csv proof/bonus/cloud_loadtest/raw/space --csv-full-history
"""
from __future__ import annotations

import json
import os
import random
import time
from pathlib import Path

from locust import HttpUser, LoadTestShape, between, events, task

ROOT = Path(__file__).resolve().parents[3]
LANGS = ["FR", "EL", "FA", "HE", "JA", "KA", "LV", "PL", "PT", "RO", "SL", "SV", "UK"]
SYSTEM = "[Recommended] m3_pooled_hint_s12_hint_retry"
EXAMPLES: list[tuple[str, str]] = []
for lang in LANGS:
    p = ROOT / "data" / "splits" / f"{lang}.dev.json"
    if p.exists():
        for row in json.loads(p.read_text(encoding="utf-8")):
            EXAMPLES.append((lang, row["text"]))
if not EXAMPLES:
    EXAMPLES = [("FR", "Association fédérative nationale des étudiants universitaires scientifiques")]

# (end of step in seconds, users)
STEPS = [(60, 1), (120, 5), (180, 10), (240, 20), (300, 40), (360, 60), (420, 80), (480, 100), (540, 150)]
# Optional finer run, e.g. LOAD_STEPS="20,25,30,35": 60 s per step
if os.environ.get("LOAD_STEPS"):
    STEPS = [(60 * (i + 1), int(u)) for i, u in enumerate(os.environ["LOAD_STEPS"].split(","))]
STOP_FAIL_RATIO = 0.10


class SpaceUser(HttpUser):
    wait_time = between(1, 3)

    @task
    def paraphrase(self):
        lang, text = random.choice(EXAMPLES)
        start = time.perf_counter()
        exc, length = None, 0
        try:
            r = self.client.post("/gradio_api/call/run", name="POST /call/run",
                                 json={"data": [text, lang, SYSTEM, "auto", "", True]}, timeout=120)
            r.raise_for_status()
            event_id = r.json()["event_id"]
            with self.client.get(f"/gradio_api/call/run/{event_id}", name="GET /call/run/[id]",
                                 timeout=120, catch_response=True) as g:
                body = g.text or ""
                length = len(body)
                if "event: complete" not in body:
                    g.failure("no complete event: " + body[:80].replace("\n", " "))
                    exc = RuntimeError("stream did not complete")
        except Exception as e:  # noqa: BLE001 - every failure counts as a failed request
            exc = e
        events.request.fire(request_type="E2E", name="paraphrase (end-to-end)",
                            response_time=(time.perf_counter() - start) * 1000,
                            response_length=length, exception=exc, context={})


class Steps(LoadTestShape):
    def tick(self):
        t = self.get_run_time()
        total = self.runner.stats.get("paraphrase (end-to-end)", "E2E")
        if total.num_requests >= 50 and total.fail_ratio > STOP_FAIL_RATIO:
            return None
        for end, users in STEPS:
            if t < end:
                return users, max(1, users)  # (user count, spawn rate per second)
        return None
