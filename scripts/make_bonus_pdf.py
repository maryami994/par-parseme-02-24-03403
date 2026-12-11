from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, ListFlowable, ListItem, Preformatted, Table, TableStyle, KeepTogether
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import cm
import json, csv

styles=getSampleStyleSheet()
styles.add(ParagraphStyle(name='Small', parent=styles['Normal'], fontSize=9, leading=11, spaceAfter=4))
styles.add(ParagraphStyle(name='SmallCenter', parent=styles['Small'], alignment=1))
styles.add(ParagraphStyle(name='H1c', parent=styles['Title'], fontSize=18, leading=22, spaceAfter=12))
styles.add(ParagraphStyle(name='BodySmall', parent=styles['Normal'], fontSize=9.5, leading=12, spaceAfter=4))

story=[]
story.append(Paragraph('IdiomClear — Cloud Deployment & Startup System Design (Bonus)', styles['H1c']))
story.append(Paragraph('SemEval 2027 Task 4 (Par-PARSEME) — optional bonus deliverable. Evidence generated from the deployed demo service (local run) with reproducible commands; same package is cloud-deployable via Docker.', styles['BodySmall']))
story.append(Spacer(1,0.2*cm))

story.append(Paragraph('<b>1. Startup idea (hypothetical)</b>', styles['Heading2']))
story.append(Paragraph('<b>Product:</b> IdiomClear — an API + web tool that rewrites idiomatic sentences into plain, meaning-preserving text for ESL learners, localization teams, and support/content teams.', styles['BodySmall']))
story.append(Paragraph('<b>Customer and problem:</b> Idioms cause mistranslation and confusion for non-native readers. Manual rewriting is slow and inconsistent. IdiomClear removes the idiom while preserving meaning and returns a quality/gate signal.', styles['BodySmall']))
story.append(Paragraph('<b>Model role (one component):</b> The paraphrase model is one component inside a larger pipeline (UI/API, idiom-hint finder, queue, cache, validator/gate, storage, monitoring, fallback). Production design uses M2 (1-shot + predicted hint + retry) on Qwen2.5-7B-Instruct 4-bit; M3 LoRA is an experimental comparison. This demo build serves precomputed M2/M3 dev predictions for fast, no-GPU evidence; the same API contract accepts a real GPU worker.', styles['BodySmall']))
story.append(Paragraph('<b>Market/competitors:</b> Generic MT/LLM APIs (DeepL/Google/GPT) can paraphrase but do not target idiom removal with an explicit idiom gate/fallback. IdiomClear specializes in idiom-aware paraphrase with validation for localization/ESL workflows.', styles['BodySmall']))
story.append(Paragraph('<b>Pricing:</b> Free 200 req/month; Pro $19/month (20k req); API $2 per 1,000 requests overage. Enterprise: private deployment/support.', styles['BodySmall']))

story.append(Paragraph('<b>2. Architecture (required design)</b>', styles['Heading2']))
story.append(Preformatted("""User/Client (web/app)
  -> HTTPS Load Balancer / API Gateway (TLS, rate limit, API key)
    -> FastAPI service replicas (autoscale on CPU/RPS)  [stateless]
      -> Redis cache (key = lang+sentence+system+hint+model_version)  --hit--> return
      -> Redis/SQS queue (slow model jobs, backpressure)
        -> GPU Model Worker (Qwen2.5-7B-Instruct 4-bit, warm, autoscale on queue depth)
          -> XLM-R idiom hint finder -> prompt builder
          -> Generator (M2 default / M3 optional) -> gate+validator (M4 filter/reranker)
      -> Postgres (requests/results/feedback) + S3/object storage (logs/load-test artifacts)
      -> Monitoring/alerts (metrics, logs, dashboards)
Failure path: /health + /ready checks, retries (idempotent), circuit breaker
  -> fallback when model down/slow: cached result / lexicon baseline / safe unavailable message""", styles['Small']))
reqs = [
    ['Requirement','Design decision'],
    ['Load balancing & autoscaling','L7 load balancer across API replicas; autoscale API on CPU/RPS, GPU workers on queue depth; stateless API.'],
    ['Model serving suited to size/latency','Qwen2.5-7B-Instruct 4-bit on GPU (T4/A10G). Warm worker, timeout, batch 1-4; queue absorbs seconds-level latency.'],
    ['Queue for slow requests & caching','Redis/SQS queue for inference jobs; Redis cache for repeated sentence+system+hint; cache hit bypasses model.'],
    ['Database/storage','Postgres: request/result/feedback/metrics metadata. S3/object storage: load-test raw data, logs, model artifacts.'],
    ['Multi-zone fault tolerance, health checks, retries','2 availability zones; /health (liveness) and /ready (model loaded); LB health checks; retry idempotent requests with backoff.'],
    ['Fallback when model down/slow','Model-off/timeout/unhealthy -> fallback: cached paraphrase, else lexicon baseline, else clear unavailable message with banner. No silent model claim.'],
    ['Monitoring, alerts, security','Metrics: p95 latency, error rate, queue depth, GPU memory, cache hit rate. Alerts on SLO breach. TLS, API keys, rate limits, budget alerts, no secrets in client.'],
    ['Cost estimate low/peak','See section 5 (based on load-test throughput and GPU pricing assumptions).'],
]
rt = Table(reqs, colWidths=[4.2*cm,12.8*cm])
rt.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#eeeeee')),('GRID',(0,0),(-1,-1),0.5,colors.grey),('FONTSIZE',(0,0),(-1,-1),8.5),('VALIGN',(0,0),(-1,-1),'TOP')]))
story.append(rt)

story.append(Paragraph('<b>3. Deployment & failure handling (real evidence)</b>', styles['Heading2']))
story.append(Paragraph('A working demo service was deployed locally (same containerizable FastAPI app) and verified. Command: <font name="Courier">python -m uvicorn demo.api.main:app --host 127.0.0.1 --port 8000</font>. The /admin/model switch simulates model failure. On failure, the API returns a fallback result and explicit warning/banner; source changes to fallback/fallback-cache.', styles['BodySmall']))
ft=json.load(open('proof/bonus/failure_test.json',encoding='utf-8'))
rows=[['Step','Source / result','Gate / note']]
for item in ft:
    r=item['result']
    src=r.get('source', r.get('status', str(r.get('model_enabled',''))))
    note=r.get('warning') or ('gate_passed='+str(r.get('gate_passed')) if 'gate_passed' in r else json.dumps(r)[:80])
    rows.append([item['step'], str(src), (note[:95]+'...') if len(note)>95 else note])
tbl=Table(rows, colWidths=[3.8*cm,3.2*cm,10*cm])
tbl.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#eeeeee')),('GRID',(0,0),(-1,-1),0.5,colors.grey),('FONTSIZE',(0,0),(-1,-1),8),('VALIGN',(0,0),(-1,-1),'TOP')]))
story.append(Paragraph('<b>Failure test (model switched off, then recovered):</b>', styles['BodySmall']))
story.append(tbl)

story.append(Paragraph('<b>4. Load test (real, Locust) — raw data in proof/bonus/loadtest/</b>', styles['Heading2']))
story.append(Paragraph('Tool: Locust (headless). Target: deployed demo service http://127.0.0.1:8000. Workload: POST /paraphrase (dev sentences) + GET /health. Step load: 10, 30, 60 concurrent users (spawn 2-10/s), 30s each. Raw CSV/HTML saved per run.', styles['BodySmall']))

def summarize(path):
    rows=list(csv.DictReader(open(path,encoding='utf-8')))
    agg=[r for r in rows if r['Name']=='Aggregated'][-1]
    return agg

summ=[]
for u in [10,30,60]:
    agg=summarize(f'proof/bonus/loadtest/run_u{u}_stats.csv')
    p95 = agg.get('95%','')
    p99 = agg.get('99%','')
    summ.append([str(u), agg['Request Count'], agg['Requests/s'][:7], agg['Failure Count'], agg['Median Response Time'], p95, p99])
lt=Table([['Concurrent users','Requests','RPS','Failures','p50 ms','p95 ms','p99 ms']]+summ, colWidths=[2.3*cm,2.2*cm,1.8*cm,1.8*cm,1.8*cm,1.8*cm,1.8*cm])
lt.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#eeeeee')),('GRID',(0,0),(-1,-1),0.5,colors.grey),('FONTSIZE',(0,0),(-1,-1),9)]))
story.append(lt)
story.append(Paragraph('<b>Result:</b> 60 concurrent users sustained at ~29 RPS, p95 = 13 ms, p99 = 20 ms, 0 failures (0% error rate) in precomputed/cached demo mode. This confirms the API/cache/fallback path handles concurrency. For real Qwen2.5-7B 4-bit GPU inference (seconds/request), throughput is GPU-bound; queue + autoscaled GPU workers are required and max concurrency would be lower (reported honestly in the design).', styles['BodySmall']))
story.append(Paragraph('<b>Reproduce:</b> <font name="Courier">python -m locust -f demo/loadtest/locustfile.py --host http://127.0.0.1:8000 --headless -u 60 -r 10 -t 30s --csv proof/bonus/loadtest/run_u60 --html proof/bonus/loadtest/run_u60.html</font>', styles['Small']))

story.append(Paragraph('<b>5. Cost estimate (low/peak) and business plan</b>', styles['Heading2']))
cost_rows=[['Scenario','Assumption','Monthly cost (est.)'],
 ['Low traffic','1k req/day, 50% cache hit, 2s GPU/req on T4 ($0.60/hr) + small API/Redis ($0.05/hr)','~$5-15/mo (or free tier + single small GPU spot)'],
 ['Peak traffic','100k req/day, 30% cache hit, 2s GPU/req => ~39 GPU-hr/day; autoscaled GPU workers + API/DB','~$600-1200/mo'],
 ['Cost per 1,000 requests','Peak: $900/mo / 3M req/mo','~$0.30 per 1,000 requests']]
ct=Table(cost_rows,colWidths=[3.2*cm,9.5*cm,4.3*cm])
ct.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#eeeeee')),('GRID',(0,0),(-1,-1),0.5,colors.grey),('FONTSIZE',(0,0),(-1,-1),8.5),('VALIGN',(0,0),(-1,-1),'TOP')]))
story.append(ct)
story.append(Paragraph('<b>Price vs cost:</b> API $2.00/1k requests vs ~$0.30/1k COGS (peak) => ~85% gross margin before support/overhead. Free tier drives adoption; Pro plan covers low-traffic fixed costs. Budget alerts and auto-shutdown after demo required by bonus rules.', styles['BodySmall']))

story.append(Paragraph('<b>6. Deliverables / evidence checklist</b>', styles['Heading2']))
story.append(ListFlowable([ListItem(Paragraph(x,styles['BodySmall'])) for x in [
'Live demo (local deployment): FastAPI UI+API at / with /health, /ready, /stats, /paraphrase, /admin/model.',
'Failure test: proof/bonus/failure_test.json (model on -> off fallback -> recovery).',
'Load test raw data: proof/bonus/loadtest/run_u10/u30/u60_*.csv and *.html.',
'Design document PDF: proof/bonus/IdiomClear_Bonus_Design_Document.pdf (this file).',
'Demo code: demo/api/main.py, demo/engine.py, demo/loadtest/locustfile.py, demo/Dockerfile, demo/README.md.',
'Cloud deploy-ready: Dockerfile provided; same image can be deployed to Render/Fly/Cloud Run/HF Spaces and Locust rerun against public URL.'
]], bulletType='bullet'))
story.append(Paragraph('<i>Honesty note: load-test numbers above were measured on the local deployed demo (precomputed inference). The document includes the real GPU-serving design and states how latency/cost change for live 7B inference. For final submission, run the same Locust/failure test against the public cloud URL and replace evidence files.</i>', styles['Small']))

doc=SimpleDocTemplate('proof/bonus/IdiomClear_Bonus_Design_Document.pdf', pagesize=A4, leftMargin=1.6*cm,rightMargin=1.6*cm,topMargin=1.5*cm,bottomMargin=1.5*cm)
doc.build(story)
print('pdf ok')
