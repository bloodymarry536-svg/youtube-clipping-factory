#!/usr/bin/env bash
# Shared production and clean-runner CI dependency setup.
set -euo pipefail

python -m pip install --quiet -r requirements.txt

# Keep the TorchScript API used by spaCy's curated transformer imports.
# Constrain the later resolver too, so Kokoro or spaCy cannot upgrade Torch.
torch_version="2.8.0"
constraint_file="$(mktemp)"
trap 'rm -f "$constraint_file"' EXIT
printf 'torch==%s\nspacy==3.8.7\n' "$torch_version" > "$constraint_file"

python -m pip install --quiet "torch==${torch_version}" --index-url https://download.pytorch.org/whl/cpu
python -m pip install --quiet --constraint "$constraint_file" kokoro soundfile edge-tts \
  "spacy==3.8.7" \
  "https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl"

# Reproduce the exact failure path before reserving render resources.
python - <<'PY'
import torch
import spacy
import kokoro
import soundfile
import edge_tts

assert callable(torch.jit.script), "PyTorch TorchScript API is unavailable"
assert torch.version.cuda is None, "Expected the CPU-only PyTorch wheel"
nlp = spacy.load("en_core_web_sm")
assert len(nlp("The train carried a garden.")) > 0
print(f"Niche runtime smoke passed: torch={torch.__version__}, spacy={spacy.__version__}")
PY
