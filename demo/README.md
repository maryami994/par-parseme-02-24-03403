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
| `hf_space/` | The Space's own `app.py`, `requirements.txt` and `README.md` (the Space runs `app.py` from its root) |

The engine reads `data/splits/` and `results/preds/` from the repository root. Both folders are git-ignored
(`run_all.sh` regenerates them), and the M3 prediction folders (`results/preds/m3_*`) come from M3's Kaggle
runs, so download them from the Space before running the demo locally.

Run locally from the repository root:

```bash
pip install -r demo/requirements.txt
python -c "from demo.ui.app import build_demo; build_demo().launch()"
python -m uvicorn demo.api.main:app --host 127.0.0.1 --port 8000   # FastAPI version
```

The cloud load test and failure test of the public Space are in `proof/bonus/cloud_loadtest/`.
