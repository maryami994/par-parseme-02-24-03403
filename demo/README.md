# IdiomClear demo (M3: Mohamed Ghonien)

Copy of the code deployed on the Hugging Face Space
[12412mohamed/idiomclear_demo](https://huggingface.co/spaces/12412mohamed/idiomclear_demo), taken from the
Space on 11 Dec 2026 so the repository holds the demo the bonus work tests. The demo serves stored predictions
for the development sentences; it runs no live model.

| Path | What it is |
|---|---|
| `engine.py` | Looks up the stored prediction for a dev sentence, response cache, fallback when the model is switched off, request stats |
| `api/main.py` | FastAPI service (`/paraphrase`, `/health`, `/admin/model`) |
| `ui/app.py` | Gradio interface, including the model on/off switch used by the failure test |
| `loadtest/locustfile.py` | The team's local Locust test of the FastAPI service |
| `hf_space/` | The Space's own `app.py`, `requirements.txt` and README (the Space runs `app.py` from its root) |

The engine reads `data/splits/` and `results/preds/` from the repository root. Both folders are git-ignored
(`run_all.sh` regenerates them), and the M3 prediction folders (`results/preds/m3_*`) come from M3's Kaggle
runs, so download them from the Space before running the demo locally.

## Run (local, fastest)

From repo root:

```powershell
python -m uvicorn demo.api.main:app --host 127.0.0.1 --port 8000
```

Open: http://127.0.0.1:8000

Gradio UI (local):

```bash
pip install -r demo/requirements.txt
python -c "from demo.ui.app import build_demo; build_demo().launch()"
```

## What this demo shows
- M2-first paraphrase output (best available precomputed variant auto-selected)
- idiom hint (predicted span / manual)
- gate status (heuristic) + latency + source (live-precomputed/cache/fallback)
- **Model ON/OFF toggle** for failure test (fallback path)
- `/stats` evidence (requests, cache hit rate, p95 latency)

## Failure test (bonus evidence)
1. Paraphrase a sentence with Model enabled = true (`source=live-precomputed`).
2. Click "Toggle model ON/OFF" to OFF.
3. Paraphrase same sentence -> banner shows fallback (`source=fallback`).
4. Toggle ON and run again -> live response returns.
Save screenshots + `/stats` JSON into `proof/bonus/`.

## Load test

```powershell
python -m pip install locust
locust -f demo/loadtest/locustfile.py --host http://127.0.0.1:8000
```

The cloud load test and failure test of the public Space are in `proof/bonus/cloud_loadtest/`.

## Notes
- This v1 uses precomputed dev predictions for speed/reliability (no GPU needed).
- Real GPU worker can replace `DemoEngine.paraphrase` behind the same API.
- M3 remains experimental (lower dev score than M2).
