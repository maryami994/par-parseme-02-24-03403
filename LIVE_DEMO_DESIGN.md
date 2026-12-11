# Live Demo Design

Status: design document only. No demo application code has been created yet.

Scope: a live demo for the Par-PARSEME project and the optional cloud deployment bonus.

## 1. Goal

Build a small public web demo where a user enters a sentence containing an idiom and receives a paraphrase where the idiom is removed and the meaning is kept.

The demo must show the model as one component of a larger system, not as a notebook cell. It must also support the bonus requirements:

- a working deployment
- a failure test with the model switched off
- a load test with real measurements
- a clear fallback path
- evidence for the design document

## 2. Demo concept

Working name: IdiomClear.

The product idea: a writing and localization assistant that rewrites idiomatic sentences into plain, literal wording while keeping the meaning.

Possible users:

- language learners who do not understand an idiom
- localization teams checking whether a translation kept an idiom
- content teams simplifying text for international readers

The demo is not a full product. It is a focused demonstration of the paraphrase system.

## 3. What the user sees

The page has four areas.

### 3.1 Input area

- text box for one sentence
- language selector
- hint mode selector: automatic, manual, or none
- system selector: M2 default or M3 experimental
- paraphrase button

### 3.2 Result area

- original sentence
- detected idiom
- rewritten sentence
- idiom gate status: passed or failed
- latency in seconds
- response source: live model, cache, or fallback

### 3.3 Explanation area

- short note on what the gate means
- short note that the detected idiom is predicted, not gold
- short note that the demo uses a predicted hint, not a gold hint

### 3.4 Admin and evidence area

- model on or off switch
- queue length
- cache hit rate
- recent request count
- link or panel for load-test results

The admin area should be hidden or protected during a public demo.

## 4. System modes

### 4.1 M2 mode

This is the default demo mode.

M2 is the strongest system on the dev split:

- 1-shot prompt
- predicted hint
- retry rule
- dev score 76.02

Use M2 for the main demo because it gives the best honest result.

### 4.2 M3 mode

This is the comparison mode.

M3 is the hint-conditioned fine-tuned adapter:

- Qwen2.5-7B-Instruct base
- LoRA adapter
- predicted hint
- retry rule
- dev score 70.60

Label it clearly as the fine-tuned experiment. Do not present M3 as the best system.

### 4.3 Fallback mode

Fallback mode is used when the model worker is unavailable or too slow.

Possible fallback answers:

- a cached answer for the same sentence and system
- a lexicon baseline answer
- a clear message that the live model is unavailable

The fallback must not call the model.

## 5. Architecture

```mermaid
flowchart LR
    U[Browser UI] --> API[FastAPI service]
    API --> C{Cache hit}
    C -->|yes| OUT[Return cached answer]
    C -->|no| Q[Request queue]
    Q --> W[GPU model worker]
    W --> V[Gate check and output cleanup]
    V --> DB[(SQLite or Postgres)]
    V --> OUT
    W -. health .-> M[Monitoring]
    M -. failure .-> F[Fallback path]
    F --> OUT
```

### 5.1 Components

| Component | Role | Simple choice |
|---|---|---|
| Frontend | User interface | Gradio |
| API | Request handling, validation, health checks | FastAPI |
| Cache | Reuse repeated sentences | Redis or SQLite |
| Queue | Protect the GPU from bursts | Redis queue or simple worker queue |
| Model worker | Run Qwen and the selected adapter | Separate Python process |
| Database | Store request metadata and feedback | SQLite for demo |
| Monitoring | Health, latency, error rate | JSON metrics and logs |
| Fallback | Answer without the model | Cache or lexicon baseline |

### 5.2 Why the worker is separate

Do not load the model inside the Gradio process.

Reasons:

- the model can be restarted without restarting the UI
- the failure test becomes easy
- the load test can target the API directly
- the GPU worker can be replaced or scaled separately
- the design matches a real serving system

## 6. API design

Suggested endpoints:

| Endpoint | Method | Purpose |
|---|---|---|
| `/health` | GET | process is alive |
| `/ready` | GET | model is loaded and ready |
| `/paraphrase` | POST | submit one sentence |
| `/feedback` | POST | store a rating |
| `/stats` | GET | queue length, cache rate, request count |
| `/admin/model` | POST | turn model on or off for the failure test |

The paraphrase request should include:

- sentence
- language
- system name
- hint mode
- optional manual hint

The response should include:

- request id
- detected idiom
- paraphrase
- gate status
- source: live, cache, or fallback
- latency
- model and system version

## 7. Model serving

The worker loads the pinned Qwen2.5-7B-Instruct revision in 4-bit.

For M2 mode, use the M2 prompt and retry path.

For M3 mode, load the saved LoRA adapter and use the M3 prompt path.

Important rules:

- load the model once at worker startup
- run a warmup request after loading
- keep the worker alive during the demo
- limit input length
- set a generation timeout
- return a clear error if the worker is not ready

A 7B model in 4-bit is still slow on a small GPU. Expect seconds per request, not milliseconds. The queue is necessary.

## 8. Cache design

Cache key should include:

- normalized sentence
- language
- system name
- hint mode
- model version or adapter version

Do not cache across systems. M2 and M3 outputs can differ.

Cache is useful for:

- repeated demo examples
- repeated load-test requests
- fallback when the model is down

Cache must not hide model performance during the main load test. Run one load test with cache disabled or with unique sentences, and report cache behavior separately.

## 9. Queue design

The queue protects the GPU.

Suggested behavior:

- accept a limited number of waiting requests
- process one or a small number of requests at a time
- set a maximum wait time
- return a clear busy response when the queue is full
- log queue length

For the demo, a single worker with a short queue is enough.

## 10. Fallback design

Fallback is required for the bonus failure test.

Fallback order:

1. exact cache hit
2. lexicon baseline answer if available
3. polite unavailable message with retry guidance

The UI should show a visible banner:

"Live model is unavailable. Showing cached or baseline result."

Do not silently return a fallback as if it came from the model.

## 11. Failure test

The failure test must be real.

Steps:

1. Run a normal request and show a live model answer.
2. Turn the model worker off with the admin switch.
3. Submit the same or another request.
4. Show the fallback response and the degraded-mode banner.
5. Turn the worker back on and show recovery.

Save screenshots and logs under `proof/bonus/`.

## 12. Load test

Use Locust.

Test plan:

1. Warm up the model.
2. Start with one user.
3. Increase to two, four, and eight users.
4. Record p95 latency and error rate at each step.
5. Stop when errors pass 1 percent or latency becomes unacceptable.
6. Repeat with unique sentences so the cache does not hide model cost.
7. Run a separate cached test if cache performance is part of the story.

Report:

- maximum concurrent users sustained
- p95 latency at that point
- error rate
- cache hit rate
- GPU memory and queue length
- cost per 1,000 requests

Save raw Locust data and dashboard screenshots.

## 13. Deployment options

### Option A: GPU cloud pod with Docker Compose

This is the recommended option.

Run these services on one GPU pod:

- frontend
- API
- Redis
- model worker
- database

Use a provider with short-term GPU rental or credits.

Advantages:

- real GPU
- simple networking
- easy to shut down
- good enough for the bonus

Risks:

- cost if left running
- slow model cold start
- single point of failure, which is acceptable if documented

### Option B: Kaggle or Colab plus tunnel

Use a free GPU notebook and expose the API with a tunnel.

Advantages:

- free
- quick to start

Risks:

- session limits
- unstable URL
- not suitable for a graded live demo without a backup

### Option C: Precomputed demo mode

Use saved predictions for the UI when no GPU is available.

This is useful as a backup, but it must be labeled clearly. It is not a live model demo.

## 14. Security and limits

Minimum protections:

- maximum input length
- language whitelist
- request timeout
- rate limit per client
- no public admin switch
- no secrets in the frontend
- no long-term storage of user text without consent
- clear note that outputs are automatic and may be wrong

Do not expose the GPU worker directly to the internet. Only the API should be public.

## 15. Monitoring

Keep it simple.

Track:

- request count
- error count
- p95 latency
- queue length
- cache hit rate
- GPU memory
- model ready state

A JSON `/stats` endpoint plus logs is enough for the course demo. Screenshots of the provider dashboard are useful evidence.

## 16. Cost estimate

The design document needs a cost estimate at low and peak traffic.

Use the load-test numbers:

- hourly GPU cost
- requests served per hour
- cost per 1,000 requests
- idle cost
- peak cost

State the assumptions clearly. Do not claim precision that the demo did not measure.

## 17. Build order

1. Minimal Gradio page with fixed examples.
2. Load the model in a separate worker process.
3. Add FastAPI and the paraphrase endpoint.
4. Add health and ready checks.
5. Add cache.
6. Add fallback.
7. Add the model on/off switch.
8. Dockerize the services.
9. Deploy to a GPU cloud pod.
10. Run the failure test.
11. Run the load test.
12. Save evidence and rehearse the demo.

## 18. Suggested demo script

1. Open the demo and show the input page.
2. Enter a sentence with a clear idiom.
3. Show the detected idiom and the paraphrase.
4. Show the gate status and latency.
5. Switch from M2 to M3 and show the comparison.
6. Submit the same sentence again and show the cache hit.
7. Turn the model off.
8. Submit again and show the fallback banner.
9. Turn the model on and show recovery.
10. Show the load-test graph and the cost estimate.

## 19. Acceptance checklist

- [ ] Single request works in the browser
- [ ] M2 mode works
- [ ] M3 mode works or is clearly marked as optional
- [ ] Health check works
- [ ] Ready check works
- [ ] Cache works
- [ ] Fallback works with the model off
- [ ] Admin switch is protected
- [ ] Public URL is reachable
- [ ] Failure test is recorded
- [ ] Load test is recorded
- [ ] Raw data and screenshots are saved
- [ ] Cost estimate is written
- [ ] Resources are shut down after the demo

## 20. Risks

- GPU memory is tight with a 7B model in 4-bit.
- Cold start can make the first request very slow.
- A public demo can be abused without rate limits.
- A cache can make the load test look better than the real model.
- M3 is weaker than M2, so the default must be M2.
- The official test data is not available yet, so the demo uses dev or user-provided sentences.
- A single GPU pod is not highly available; describe the multi-zone design as the target architecture, as the bonus guide allows.

## 21. Open decisions

1. Use Gradio or a custom HTML frontend?
2. Use Redis or SQLite for the first version?
3. Use a paid GPU pod with credits or a free notebook with a tunnel?
4. Show M3 as a comparison mode or leave it out?
5. Use only cached examples for the public page and live model for the graded demo?
6. How long should the demo stay online before shutdown?

## 22. Bottom line

Build the simplest real system first:

- Gradio UI
- FastAPI API
- separate GPU worker
- cache
- fallback
- model on/off switch

Then deploy it, break it on purpose, load-test it, and save the evidence.

Use M2 as the default demo system. Keep M3 as the labeled fine-tuned comparison.
