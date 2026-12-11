# Live Demo Implementation Spec (M2-first)

Status: implementation-ready design spec (no demo app code created in this step).
Builds on: `LIVE_DEMO_DESIGN.md`, `BONUS_CLOUD_DEPLOYMENT.md`, `README.md`.

## Decision (M3 before demo?)
- M3 fixes are **not** a blocker for starting/building the live demo.
- Reason: demo default is M2 (`m2_fs1_hint_retry`, 76.02 dev, strongest). M3 is comparison-only (70.60, below M2) and has known training-input defects documented in `M3_FIX_AND_NEXT_STEPS.md`.
- M3 fixes **are** required before claiming a corrected/final M3: (1) `{lang}` prompt mismatch (train/eval must match), (2) gold-hint train vs predicted-hint eval mismatch, (3) max-len row dropping/truncation. All require retraining; keep old M3 as ablation.
- Local note (2026-12-08): working tree already contains an uncommitted partial `{lang}` fix (`--format-lang`) and one smoke seed (`m3_pooled_hint_langfmt_s44_hint_retry`, macro 68.91, worse than 70.60). Do not present as improvement; do not retrain/overwrite old M3 artifacts during demo work.

## Scope for v1 (demo + bonus evidence)
- Public single-page demo: input sentence -> paraphrase with idiom removed.
- Default system: M2. Optional system toggle: M3 experimental (disabled unless adapter + corrected path explicitly enabled).
- Required bonus behaviors: real deployment, real load test, model-off failure test with visible fallback, raw evidence saved.

## Proposed file layout (new, isolated from research code)
```
demo/
  README.md                     # run/deploy/test commands
  docker-compose.yml            # api + worker + redis (+ optional ui)
  .env.example                  # ports, model ids, admin token, limits
  api/
    main.py                     # FastAPI app, endpoints, validation
    schemas.py                  # Pydantic request/response models
    cache.py                    # cache key + get/set
    queue.py                    # enqueue/dequeue/wait/timeout
    metrics.py                  # counters, p95, queue len, cache hits
    fallback.py                 # cache -> lexicon/unavailable response
  worker/
    worker.py                   # model load once, warmup, consume jobs
    inference_m2.py             # wraps existing M2 prompt+retry path
    inference_m3.py             # optional; loads LoRA adapter behind flag
    gate.py                     # idiom-removed gate/status
  ui/
    app.py                      # Gradio UI calling API (no model load here)
  loadtest/
    locustfile.py               # step load, unique-sentence mode
    run_failure_test.md         # manual steps + expected evidence
proof/bonus/                    # screenshots, raw csv/json, notes
```

## Runtime architecture
Browser (Gradio UI) -> FastAPI API -> Redis cache.
Cache miss -> Redis queue -> GPU worker (Qwen2.5-7B-Instruct 4-bit, loaded once).
Worker -> gate/cleanup -> response (+ SQLite/Redis metadata) -> API -> UI.
Model off/timeout/error -> fallback path (exact cache, else baseline/unavailable) with explicit `source=fallback`.

Why separate worker: enables model on/off failure test, protects GPU with queue, keeps UI responsive, matches bonus design.

## API contract (v1)
- `GET /health` -> `{status:"ok"}` (process alive).
- `GET /ready` -> `{ready:bool, model_loaded:bool, system:str, queue_depth:int}`.
- `POST /paraphrase` request:
  ```json
  {"sentence":"...", "language":"FR", "system":"m2|m3", "hint_mode":"auto|manual|none", "manual_hint":null}
  ```
  response:
  ```json
  {"request_id":"...", "system":"m2", "language":"FR", "detected_idiom":"...", "paraphrase":"...", "gate_passed":true, "source":"live|cache|fallback", "latency_s":1.23, "model_version":"...", "warning":null}
  ```
- `GET /stats` -> `{requests, errors, p95_latency_s, queue_depth, cache_hit_rate, model_ready}`.
- `POST /admin/model` (token-protected, not public) -> `{"enabled":false}` to simulate model down for failure test.
- `POST /feedback` (optional) -> `{request_id, rating, comment}` stored to SQLite.

Validation: max sentence length (e.g. 500 chars), language whitelist (13 train + optional EN/IT only if supported), system whitelist, timeout, per-client rate limit.

## M2 inference path (default)
- Reuse existing project logic; do not reimplement prompt/gate rules ad hoc.
- Inputs: plain sentence (`raw_text` equivalent), selected language.
- Hint `auto`: use predicted idiom finder output (`results/spans/xlmr_base/...` for known dev examples) or run finder in worker (v2). For public demo v1, accept manual hint or run generator-only fallback when finder unavailable; label clearly.
- Generation: v2 prompt + 1-shot + predicted hint + retry (M2 final). Use pinned model revision/config already used by project.
- Gate: existing token-level idiom-removal check; return `gate_passed` and keep output even if failed (marked failed).
- Version label: include git SHA + system name + model revision.

## M3 inference path (optional, off by default)
- Same API/UI shape, `system=m3`.
- Worker loads base model + LoRA adapter from `results/adapters/pooled_hint/seed12` (or chosen seed) only when enabled.
- Must display "experimental / below M2 / known M3 defects; old ablation" in UI.
- Do not use langfmt-corrected adapter until retrained and logged as a new variant.

## Cache / queue / fallback
- Cache key: `sha256(normalized_sentence | language | system | hint_mode | manual_hint | model_version)`.
- Cache only successful responses (or cache failures separately with short TTL). Never mix systems.
- Queue: single GPU worker, bounded max wait; return busy error when full.
- Fallback order: exact cache hit -> lexicon baseline (`c_lexicon` logic) if available for language/input -> clear unavailable response. Never call model in fallback.

## Failure test (required evidence)
1. Normal `/paraphrase` (model on) -> screenshot/log shows `source=live`.
2. `POST /admin/model enabled=false` (or stop worker).
3. Same request -> fallback response + visible banner; no model call.
4. Re-enable/start worker -> live response recovers.
Save: screenshots, API JSON, logs, timestamped notes in `proof/bonus/`.

## Load test (required evidence)
- Tool: Locust (`demo/loadtest/locustfile.py`), k6/JMeter acceptable.
- Warmup first. Step users (1,2,4,8,...) with fixed think time.
- Record per step: RPS, p50/p95 latency, error %, queue depth, cache hit rate.
- Run A: unique sentences/cache-disabled (real model cost). Run B: repeated sentence (cache behavior).
- Report max concurrent users at stated p95 and <1% errors; include graphs + raw CSV/HTML.
- Cost: derive cost per 1,000 requests from GPU hourly price and measured throughput.

## Security / ops minimums
- Admin endpoint behind token + not exposed publicly.
- Rate limit + max input length + timeout.
- No secrets in frontend/repo; `.env.example` only.
- Budget alert + shutdown after demo.
- Test only own deployment.

## Acceptance checklist
- [ ] UI runs and calls API.
- [ ] M2 default returns paraphrase + gate + latency + source.
- [ ] Cache hit visible on repeated request.
- [ ] Model-off failure test shows fallback banner/response.
- [ ] Recovery after model on.
- [ ] Load test raw data + graphs saved in `proof/bonus/`.
- [ ] Cost estimate written (cost/1k requests).
- [ ] M3 labeled experimental or hidden.
- [ ] No gold-hint/test-data leakage.

## Next implementation order (small, verifiable)
1. `demo/api/schemas.py` + `main.py` with `/health` `/ready` `/paraphrase` (stub worker).
2. `demo/worker/inference_m2.py` wrapping existing M2 generation path on a tiny local sample.
3. Add cache/queue/fallback + admin model switch.
4. Add Gradio UI.
5. Dockerize + deploy + run failure/load tests + collect evidence.
