# Bonus: Cloud Deployment and Startup System Design — Simplified Guide

This is an optional bonus on top of the main project. It is worth up to **2 extra points** (30 becomes 32 maximum). It is graded separately, the same team does it, and it only counts if the project and paper are complete.

The short version: invent a startup, show the model as one component of its cloud system, deploy it, break it on purpose, measure how many users it can handle, and explain the business.

---

## 1. What you must do

Five required actions:

1. Design and draw the full system, with the model as one component.
2. Deploy it on a cloud provider.
3. Make it resilient when the model fails.
4. Load-test it to find the maximum number of concurrent users.
5. Show how it supports the startup's business plan.

Important distinction: **the system design can be hypothetical and descriptive** — you describe the pieces in writing and in a diagram. **The deployment and the load test are real** — you must actually run them on your own deployment.

---

## 2. What to include in the system design

The design document must describe all eight of these. Each one is explained in plain words below.

| Requirement | What it means | How it applies to our model |
|---|---|---|
| Load balancing and autoscaling | Spread incoming requests across servers, and add or remove servers as traffic changes | Several API copies behind a load balancer; more model workers when the queue grows |
| Model serving suited to size and latency | Serve the model in a way that matches how big and slow it is | Qwen2.5-7B-Instruct in 4-bit needs a GPU; expect seconds per paraphrase, so use batching and keep workers warm |
| Queue for slow requests, and caching | Put slow work in a line instead of blocking users; reuse results you already computed | Queue paraphrase jobs; cache repeated sentences or repeated idiom-plus-hint pairs |
| Database or storage | Keep request history, results, and cached outputs somewhere durable | Store user sentences, predictions, and feedback for later analysis |
| Multi-zone fault tolerance with health checks and retries | Run in more than one data-center zone, check that components are alive, and retry failed calls | Two zones, health endpoint on every service, automatic retry on timeout |
| Fallback when the model is down or slow | Give a usable answer without the model | Return a cached paraphrase, a lexicon baseline result, or a polite "try again" message |
| Monitoring, alerts and security | Watch the system, get notified when it breaks, and protect it | Dashboard for latency, error rate, GPU memory and queue length; API keys and rate limits |
| Cost estimate at low and peak traffic | Say what the system costs at quiet times and busy times | Use the load-test numbers to estimate monthly cloud spend and cost per 1,000 requests |

### Starter architecture diagram

You can adapt this in your design document. It shows the model as one component among many.

```mermaid
flowchart LR
    U[User app] --> LB[Load balancer]
    LB --> API[API service]
    API --> C{Cache hit?}
    C -->|yes| OUT[Return cached paraphrase]
    C -->|no| Q[Request queue]
    Q --> MW[Model worker: Qwen2.5-7B-Instruct 4-bit]
    MW --> V[Validator and M4 filter or reranker]
    V --> DB[(Database and storage)]
    V --> OUT
    MW -. health check .-> MON[Monitoring and alerts]
    MON -. failure detected .-> FB[Fallback: cached or lexicon result]
    FB --> OUT
```

Write a short paragraph for each arrow: what it does, why it is there, and what happens if it fails.

---

## 3. Load testing — what is actually measured

Use a tool such as **Locust**, **k6**, or **JMeter**.

Steps:

1. Deploy the system and confirm it works for a single request.
2. Start with a small number of concurrent users.
3. Raise the load in steps. After each step, record latency and error rate.
4. Keep going until the system fails or exceeds your limits.
5. Report the **maximum concurrent users sustained** at a stated **p95 latency** and **under 1 percent errors**.
6. Include graphs of users versus latency and users versus errors.
7. Run **one failure test with the model switched off**, and show that the fallback still answers.
8. Save the **raw load-test data** and **dashboard screenshots** as evidence.

Suggestion: keep evidence in a dedicated folder such as `proof/bonus/` and reference it from the design document.

---

## 4. Startup viability — the 1 to 2 page business plan

Cover these five points:

1. **Customer and problem** — who needs idiom paraphrasing, and what pain does it solve?
2. **Product and the model's role** — what does the user actually get, and where does the paraphrase model fit?
3. **Market and competitors** — who else solves this, and what is different about your approach?
4. **Pricing** — how much does the customer pay?
5. **Cloud cost versus price** — compute cost per 1,000 requests from the load test, then compare it with what you charge.

The last point matters most: it connects the technical result to the business idea. Use real numbers from your own load test.

---

## 5. Deliverables

- A **design document (PDF)** containing: architecture diagram, design decisions, failure handling, load-test results, cost, and business plan.
- A **live demo**, including the failure test with the model off.
- The **raw load-test data**.

---

## 6. Rules

- Use free tiers or credits.
- Set budget alerts so you do not get charged unexpectedly.
- Shut everything down after the demo.
- Test only your own deployment.

---

## 7. Grading rubric

| Criterion | Points |
|---|---|
| Quality of the system design | 1.0 |
| Clarity of the design document and viability of the startup idea | 0.5 |
| Concurrent users reached in practice, scored relative to other teams | 0.5 |
| **Total added to the original 30** | **2.0** |

---

## 8. Suggested order of work

1. Pick the startup idea and write one sentence describing the customer and the problem.
2. Draw the architecture diagram, with the paraphrase model as one component, and describe all eight design requirements.
3. Choose the cloud provider and the serving setup for a 7B model in 4-bit; note expected latency and GPU memory.
4. Deploy a working single-request version with a health check and a fallback response.
5. Add or describe the queue, cache, storage, multi-zone setup, monitoring, alerts, and security.
6. Run the load test in steps with Locust, k6, or JMeter; save raw data and screenshots.
7. Run the failure test with the model switched off; capture the fallback behavior.
8. Compute cloud cost per 1,000 requests from the measurements.
9. Write the 1 to 2 page business plan, including price versus cost.
10. Assemble the PDF design document and rehearse the live demo.
11. Set budget alerts, then shut down all cloud resources after the demo.

---

## 9. Quick checklist

- [ ] Startup idea and customer chosen
- [ ] Architecture diagram drawn with the model as one component
- [ ] All eight design requirements described
- [ ] Model deployed on a cloud provider
- [ ] Health checks, retries, and fallback working
- [ ] Load test done in steps, with graphs and p95 latency reported
- [ ] Failure test done with the model off
- [ ] Raw data and dashboard screenshots saved
- [ ] Cost per 1,000 requests computed
- [ ] 1 to 2 page business plan written
- [ ] Design document PDF assembled
- [ ] Live demo rehearsed
- [ ] Budget alerts set and resources shut down after the demo
