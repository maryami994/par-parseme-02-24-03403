FROM python:3.12-slim

WORKDIR /app

# Install only runtime deps (demo uses precomputed predictions; no GPU/model download).
RUN pip install --no-cache-dir fastapi "uvicorn[standard]" python-multipart

# Copy the repo (needs demo/, data/splits, results/preds, results/spans).
COPY . /app

# HF Docker Spaces provide PORT (default 7860). Local default also 7860.
ENV PORT=7860
EXPOSE 7860

# Use shell form so $PORT is expanded.
CMD ["sh", "-c", "python -m uvicorn demo.api.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
