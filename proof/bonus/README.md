# IdiomClear — Bonus quick run

## 1) Run demo (local deployed service)
From repo root:
```powershell
python -m uvicorn demo.api.main:app --host 127.0.0.1 --port 8000
```
Open http://127.0.0.1:8000

## 2) Failure test (model switched off)
- In UI: click **Toggle model ON/OFF** to OFF, then **Paraphrase** -> fallback banner (`source=fallback*`).
- Or API:
```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/admin/model -Headers @{"x-admin-token"="demo-token"} -ContentType "application/json" -Body '{"enabled":false}'
```
Evidence saved: `proof/bonus/failure_test.json`.

## 3) Load test (real)
```powershell
python -m locust -f demo/loadtest/locustfile.py --host http://127.0.0.1:8000 --headless -u 10 -r 2 -t 30s --csv proof/bonus/loadtest/run_u10 --html proof/bonus/loadtest/run_u10.html
python -m locust -f demo/loadtest/locustfile.py --host http://127.0.0.1:8000 --headless -u 30 -r 5 -t 30s --csv proof/bonus/loadtest/run_u30 --html proof/bonus/loadtest/run_u30.html
python -m locust -f demo/loadtest/locustfile.py --host http://127.0.0.1:8000 --headless -u 60 -r 10 -t 30s --csv proof/bonus/loadtest/run_u60 --html proof/bonus/loadtest/run_u60.html
```
Raw data: `proof/bonus/loadtest/`.

## 4) Design document PDF
```powershell
python scripts/make_bonus_pdf.py
```
Output: `proof/bonus/IdiomClear_Bonus_Design_Document.pdf`

## 5) Cloud deploy (to make it fully "cloud")
- Build container: `docker build -f demo/Dockerfile -t idiomclear-demo .`
- Deploy same image to Render/Fly.io/Cloud Run/HF Docker Space (free tier).
- Re-run the same Locust + failure test against the public URL and replace evidence.
- Set budget alerts; shut down after demo.

## Notes
- v1 uses precomputed dev predictions (fast, no GPU). Production design in PDF uses Qwen2.5-7B-Instruct 4-bit GPU worker + queue/cache/fallback.
- M2 is the best reported system (76.02 dev); M3 is experimental.
