"""Model-off failure test against the public IdiomClear Space.

Sends the same sentences three times: model ON, model OFF (the demo's switch that simulates a
dead model), and model ON again to restore the normal path. Every response is saved to
raw/failure_test.json. The test passes when every model-OFF request still returns HTTP 200
with a fallback source and a warning banner, and the model-ON requests use the normal path.
Usage: python proof/bonus/cloud_loadtest/failure_test.py
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

HOST = "https://12412mohamed-idiomclear-demo.hf.space"
SYSTEM = "[Recommended] m3_pooled_hint_s12_hint_retry"
ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent / "raw" / "failure_test.json"

sentences = []
for lang in ["FR", "PT", "UK", "JA", "KA"]:
    rows = json.loads((ROOT / "data" / "splits" / f"{lang}.dev.json").read_text(encoding="utf-8"))
    sentences.append((lang, rows[1]["text"]))


def call(text: str, lang: str, model_on: bool) -> dict:
    t0 = time.perf_counter()
    r = requests.post(f"{HOST}/gradio_api/call/run", json={"data": [text, lang, SYSTEM, "auto", "", model_on]}, timeout=120)
    status_post = r.status_code
    if status_post != 200:
        return {"language": lang, "model_on": model_on, "http_post": status_post, "http_stream": None,
                "completed": False, "latency_ms": round((time.perf_counter() - t0) * 1000, 1), "source": None,
                "warning": None, "paraphrase": None, "gate_passed": None}
    eid = r.json()["event_id"]
    g = requests.get(f"{HOST}/gradio_api/call/run/{eid}", timeout=120)
    ms = round((time.perf_counter() - t0) * 1000, 1)
    body = g.text
    out = {}
    if "event: complete" in body:
        payload = json.loads(body[body.find("data:") + 5:].strip().splitlines()[0])
        out = json.loads(payload[4])
    return {"language": lang, "model_on": model_on, "http_post": status_post, "http_stream": g.status_code,
            "completed": "event: complete" in body, "latency_ms": ms, "source": out.get("source"),
            "warning": out.get("warning"), "paraphrase": out.get("paraphrase"), "gate_passed": out.get("gate_passed")}


results = []
for phase, on in [("before", True), ("model_off", False), ("restored", True)]:
    for lang, text in sentences:
        res = call(text, lang, on)
        res["phase"] = phase
        results.append(res)
        print(phase, lang, res["http_post"], res["source"], res["latency_ms"], "ms")
        time.sleep(1.0)

off = [r for r in results if r["phase"] == "model_off"]
on = [r for r in results if r["phase"] != "model_off"]
summary = {
    "time_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    "host": HOST,
    "model_off_requests": len(off),
    "model_off_http_200": sum(r["http_post"] == 200 and r["http_stream"] == 200 and r["completed"] for r in off),
    "model_off_fallback_source": sum(str(r["source"]).startswith("fallback") for r in off),
    "model_off_with_warning": sum(bool(r["warning"]) for r in off),
    "model_on_normal_source": sum(not str(r["source"]).startswith("fallback") for r in on),
    "model_on_requests": len(on),
}
summary["passed"] = (summary["model_off_http_200"] == len(off) == summary["model_off_fallback_source"]
                     == summary["model_off_with_warning"] and summary["model_on_normal_source"] == len(on))
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps({"summary": summary, "requests": results}, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(summary, indent=2))
