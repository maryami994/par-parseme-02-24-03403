# Prep a Hugging Face Gradio Space repo folder (free tier, no Docker).
# Usage:
#   powershell -ExecutionPolicy Bypass -File scripts/prep_hf_space.ps1 -Dest ..\hf-idiomclear-demo
param(
  [string]$Dest = "..\hf-idiomclear-demo",
  [string]$Src = (Get-Location).Path
)
$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path $Dest | Out-Null
$dirs = @("demo/api","demo/loadtest","demo/ui","data/splits","results/preds","results/spans")
foreach($d in $dirs){ New-Item -ItemType Directory -Force -Path (Join-Path $Dest $d) | Out-Null }

Copy-Item (Join-Path $Src "demo/hf_space/app.py") (Join-Path $Dest "app.py") -Force
Copy-Item (Join-Path $Src "demo/hf_space/requirements.txt") (Join-Path $Dest "requirements.txt") -Force
Copy-Item (Join-Path $Src "demo/hf_space/README_SPACE.md") (Join-Path $Dest "README.md") -Force

Copy-Item (Join-Path $Src "demo/__init__.py") (Join-Path $Dest "demo/__init__.py") -Force
Copy-Item (Join-Path $Src "demo/engine.py") (Join-Path $Dest "demo/engine.py") -Force
Copy-Item (Join-Path $Src "demo/api/main.py") (Join-Path $Dest "demo/api/main.py") -Force
Copy-Item (Join-Path $Src "demo/api/__init__.py") (Join-Path $Dest "demo/api/__init__.py") -Force
Copy-Item (Join-Path $Src "demo/loadtest/locustfile.py") (Join-Path $Dest "demo/loadtest/locustfile.py") -Force
Copy-Item (Join-Path $Src "demo/ui/app.py") (Join-Path $Dest "demo/ui/app.py") -Force
Copy-Item (Join-Path $Src "demo/ui/__init__.py") (Join-Path $Dest "demo/ui/__init__.py") -Force

Copy-Item (Join-Path $Src "data/splits/*") (Join-Path $Dest "data/splits/") -Recurse -Force
Copy-Item (Join-Path $Src "results/preds/*") (Join-Path $Dest "results/preds/") -Recurse -Force
Copy-Item (Join-Path $Src "results/spans/xlmr_base") (Join-Path $Dest "results/spans/xlmr_base") -Recurse -Force

Set-Content -Encoding UTF8 (Join-Path $Dest ".gitignore") "__pycache__/`n*.pyc`n.venv/`n"

Write-Host "Prepared HF Space repo at $Dest"
Write-Host "Next: cd into it, git add ., git commit -m Deploy, git push"
