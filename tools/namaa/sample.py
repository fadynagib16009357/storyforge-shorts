"""NAMAA-Egyptian-TTS test (MIT; a Chatterbox Multilingual fine-tune for Egyptian Arabic).
Speaks tools/namaa/lines.json twice: with NAMAA's own voice, and with a VoiceTut Mohammed line as the voice
reference. Writes WAVs and timing notes to the folder given. Publishes nothing."""
import json
import os
import sys
import time

import torch
import torchaudio as ta
from huggingface_hub import snapshot_download
from safetensors.torch import load_file
from chatterbox import mtl_tts

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
here = os.path.dirname(os.path.abspath(__file__))
lines = json.load(open(os.path.join(here, "lines.json"), encoding="utf-8"))
torch.set_num_threads(max(1, os.cpu_count() or 1))
ckpt = snapshot_download(repo_id="NAMAA-Space/NAMAA-Egyptian-TTS", repo_type="model",
                         allow_patterns=["t3_mtl23ls_v2.safetensors", "conds.pt", "README.md"])
model = mtl_tts.ChatterboxMultilingualTTS.from_pretrained(device="cpu")
model.t3.load_state_dict(load_file(os.path.join(ckpt, "t3_mtl23ls_v2.safetensors")))
model.t3.to("cpu").eval()
notes = {"sr": model.sr, "runs": []}
own = os.path.join(ckpt, "conds.pt")
for tag, ref in (("namaa-voice", None), ("namaa-mohammed", os.path.join(here, "mohammed-ref.wav"))):
    if ref is None and os.path.exists(own):
        try:
            model.conds = mtl_tts.Conditionals.load(own, map_location="cpu").to("cpu")
        except Exception as e:
            notes["conds_error"] = repr(e)[:300]
    for i, text in enumerate(lines):
        t0 = time.time()
        try:
            with torch.inference_mode():
                if ref:
                    wav = model.generate(text, language_id="ar", audio_prompt_path=ref)
                else:
                    wav = model.generate(text, language_id="ar")
            ta.save(os.path.join(out, f"{tag}-{i:02d}.wav"), wav, model.sr)
            notes["runs"].append({"tag": tag, "i": i, "sec": wav.shape[-1] / model.sr, "gen": time.time() - t0})
        except Exception as e:
            notes["runs"].append({"tag": tag, "i": i, "error": repr(e)[:300]})
        print(notes["runs"][-1], flush=True)
        json.dump(notes, open(os.path.join(out, "notes.json"), "w"), indent=1)
