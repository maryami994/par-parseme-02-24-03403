"""Demo engine: loads dev examples, hints, and precomputed predictions."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SPLITS = ROOT / "data" / "splits"
PREDS = ROOT / "results" / "preds"
SPANS = ROOT / "results" / "spans"


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def list_languages() -> list[str]:
    if not SPLITS.exists():
        return []
    return sorted({p.name.split(".")[0] for p in SPLITS.glob("*.dev.json")})


def list_variants() -> list[str]:
    if not PREDS.exists():
        return []
    out = []
    for p in sorted(PREDS.iterdir()):
        if p.is_dir() and (p / "FR" / "test.system.json").exists():
            out.append(p.name)

    def key(name: str) -> tuple[int, str]:
        if name.startswith("m2_") and "hint_retry" in name:
            return (0, name)
        if name == "m3_pooled_hint_s12_hint_retry":
            return (1, name)
        if "hint_retry" in name:
            return (2, name)
        return (3, name)

    return sorted(out, key=key)


def load_dev(lang: str) -> list[dict[str, Any]]:
    path = SPLITS / f"{lang}.dev.json"
    return load_json(path) if path.exists() else []


def load_hints(lang: str, hint_dir: str = "xlmr_base") -> dict[str, str]:
    path = SPANS / hint_dir / lang / "expressions.json"
    if not path.exists():
        return {}
    rows = load_json(path)
    return {str(r["source_sent_id"]): str(r.get("expression") or "") for r in rows}


def load_predictions(variant: str, lang: str) -> dict[str, str]:
    path = PREDS / variant / lang / "test.system.json"
    if not path.exists():
        return {}
    rows = load_json(path)
    return {str(r["source_sent_id"]): str(r.get("prediction") or "") for r in rows}


def norm(s: str) -> str:
    return " ".join((s or "").split()).strip()


def gate_passed(text: str, prediction: str, idiom: str | None) -> bool | None:
    """Heuristic demo gate: idiom string no longer appears in prediction."""
    if not idiom:
        return None
    p = norm(prediction).lower()
    idiom_n = norm(idiom).lower()
    if not idiom_n:
        return None
    return idiom_n not in p


class DemoEngine:
    def __init__(self) -> None:
        self.langs = list_languages()
        self.variants = list_variants()
        self.default_variant = self._pick_default()
        self._dev: dict[str, list[dict[str, Any]]] = {}
        self._hints: dict[str, dict[str, str]] = {}
        self._preds: dict[tuple[str, str], dict[str, str]] = {}
        self.model_enabled = True
        self.requests = 0
        self.errors = 0
        self.cache_hits = 0
        self.latencies: list[float] = []
        self.cache: dict[str, dict[str, Any]] = {}

    def _pick_default(self) -> str:
        for name in ["m2_fs1_hint_retry", "m3_pooled_hint_s12_hint_retry", "0_organizer_baseline"]:
            if name in self.variants:
                return name
        return self.variants[0] if self.variants else ""

    def dev(self, lang: str) -> list[dict[str, Any]]:
        if lang not in self._dev:
            self._dev[lang] = load_dev(lang)
        return self._dev[lang]

    def hints(self, lang: str) -> dict[str, str]:
        if lang not in self._hints:
            self._hints[lang] = load_hints(lang)
        return self._hints[lang]

    def preds(self, variant: str, lang: str) -> dict[str, str]:
        key = (variant, lang)
        if key not in self._preds:
            self._preds[key] = load_predictions(variant, lang)
        return self._preds[key]

    def examples(self, lang: str, n: int = 5) -> list[dict[str, str]]:
        rows = self.dev(lang)[:n]
        return [{"id": str(r.get("id")), "text": str(r.get("text") or "")} for r in rows]

    def find_record(self, lang: str, sentence: str) -> dict[str, Any] | None:
        s = norm(sentence)
        for r in self.dev(lang):
            if norm(str(r.get("text") or "")) == s:
                return r
        return None

    def paraphrase(self, sentence: str, lang: str, system: str, hint_mode: str = "auto", manual_hint: str | None = None) -> dict[str, Any]:
        t0 = time.time()
        self.requests += 1
        key = json.dumps({"s": norm(sentence), "l": lang, "sys": system, "h": hint_mode, "m": manual_hint or ""}, ensure_ascii=False)
        if key in self.cache:
            self.cache_hits += 1
            out = dict(self.cache[key])
            out["source"] = "fallback-cache" if not self.model_enabled else "cache"
            out["latency_s"] = round(time.time() - t0, 4)
            if not self.model_enabled:
                out["warning"] = "Live model is OFF. Serving cached result via fallback path."
            return out

        record = self.find_record(lang, sentence)
        hint = manual_hint or (self.hints(lang).get(str(record.get("id")), "") if record else "")
        if hint_mode == "none":
            hint = ""

        if not self.model_enabled:
            fallback = ""
            warning = "Live model is OFF. Showing fallback result (gold minimal when available, else unavailable)."
            if record and record.get("minimal"):
                fallback = str(record["minimal"])
            elif record and record.get("paraphrase"):
                fallback = str(record["paraphrase"])
            else:
                fallback = "[fallback] Model unavailable and no cached/dev fallback for this sentence."
            out = {
                "request_id": f"req-{self.requests}",
                "system": system,
                "language": lang,
                "input": sentence,
                "detected_idiom": hint or None,
                "paraphrase": fallback,
                "gate_passed": gate_passed(sentence, fallback, str(record.get("idiom")) if record else hint),
                "source": "fallback",
                "latency_s": round(time.time() - t0, 4),
                "model_version": "fallback-no-model",
                "warning": warning,
            }
            self.latencies.append(out["latency_s"])
            return out

        pred = None
        used_variant = system
        if record:
            pred = self.preds(system, lang).get(str(record.get("id")))
        if pred is None and record:
            pred = self.preds(self.default_variant, lang).get(str(record.get("id")))
            used_variant = self.default_variant
        if pred is None:
            self.errors += 1
            out = {
                "request_id": f"req-{self.requests}",
                "system": system,
                "language": lang,
                "input": sentence,
                "detected_idiom": hint or None,
                "paraphrase": "[no precomputed prediction for this exact sentence/system] Use a dev example or switch system.",
                "gate_passed": None,
                "source": "unavailable",
                "latency_s": round(time.time() - t0, 4),
                "model_version": used_variant,
                "warning": "No precomputed output found. Real GPU model worker can be plugged in via demo worker interface.",
            }
            self.latencies.append(out["latency_s"])
            return out

        out = {
            "request_id": f"req-{self.requests}",
            "system": system,
            "language": lang,
            "input": sentence,
            "detected_idiom": hint or None,
            "paraphrase": pred,
            "gate_passed": gate_passed(sentence, pred, str(record.get("idiom")) if record else hint),
            "source": "live-precomputed",
            "latency_s": round(time.time() - t0, 4),
            "model_version": used_variant,
            "warning": None,
        }
        self.cache[key] = dict(out)
        self.latencies.append(out["latency_s"])
        return out

    def stats(self) -> dict[str, Any]:
        lat = sorted(self.latencies)
        p95 = lat[int(0.95 * (len(lat) - 1))] if lat else 0.0
        return {
            "requests": self.requests,
            "errors": self.errors,
            "cache_hits": self.cache_hits,
            "cache_hit_rate": round(self.cache_hits / self.requests, 4) if self.requests else 0.0,
            "p95_latency_s": round(p95, 4),
            "model_enabled": self.model_enabled,
            "variants_available": self.variants,
            "default_variant": self.default_variant,
            "languages": self.langs,
        }
