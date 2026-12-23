#!/bin/bash
# Installs VoiceTut-TTS and downloads its model (about 3.3 GB) into ~/.cache/sf-voicetut, which the workflow caches.
set -euo pipefail
H="${VOICETUT_HOME:-$HOME/.cache/sf-voicetut}"
if [ -f "$H/ready" ] && "$H/bin/python" -c "" 2>/dev/null; then exit 0; fi
python -m venv --clear "$H"
"$H/bin/pip" install -q --no-cache-dir torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cpu
"$H/bin/pip" install -q --no-cache-dir -r requirements-voicetut.txt
HF_HOME="$H/hf" "$H/bin/python" - "$H/model" <<'PY'
import sys
from huggingface_hub import snapshot_download
snapshot_download("mohammedaly22/VoiceTut-TTS", revision="b36bdf4416864d84f47ca77ce3decf34f6ab16cc", local_dir=sys.argv[1])
snapshot_download("bosonai/higgs-audio-v2-tokenizer")
PY
touch "$H/ready"
