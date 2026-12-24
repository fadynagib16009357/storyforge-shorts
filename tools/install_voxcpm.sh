#!/bin/bash
# Installs VoxCPM2 (OpenBMB, Apache-2.0) and downloads its model into ~/.cache/sf-voxcpm, which the workflow caches.
set -euo pipefail
H="${VOXCPM_HOME:-$HOME/.cache/sf-voxcpm}"
if [ -f "$H/ready" ] && "$H/bin/python" -c "" 2>/dev/null; then exit 0; fi
python -m venv --clear "$H"
"$H/bin/pip" install -q --no-cache-dir torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cpu
"$H/bin/pip" install -q --no-cache-dir -r requirements-voxcpm.txt
HF_HOME="$H/hf" "$H/bin/python" -c "from huggingface_hub import snapshot_download; snapshot_download('openbmb/VoxCPM2')"
touch "$H/ready"
