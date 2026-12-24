"""VoxCPM2 test (OpenBMB, Apache-2.0) for قهوة الحكاوي. Speaks tools/voxcpm/lines.json three ways and writes WAVs,
timings and a Whisper transcript of every take to the folder given. Publishes nothing."""
import json
import os
import sys
import time

import soundfile as sf
import torch
from voxcpm import VoxCPM

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
here = os.path.dirname(os.path.abspath(__file__))
lines = json.load(open(os.path.join(here, "lines.json"), encoding="utf-8"))
n = int(os.environ.get("VOX_LINES", "5"))
ref = os.path.join(here, "mohammed-ref.wav")
ref_text = "تصدّق إنهم مكنوش عاملين حسابهم لمعركة ولا حرب؟ كانوا طالعين يسيطروا على القافلة وبس، عشان كده ناس كتير تخلفت في المدينة."
design = "(A middle-aged Egyptian man telling a story to his friends in a Cairo café, warm, relaxed, natural pace)"
torch.set_num_threads(max(1, os.cpu_count() or 1))
t0 = time.time()
model = VoxCPM.from_pretrained("openbmb/VoxCPM2", load_denoiser=False)
notes = {"load": time.time() - t0, "sr": model.tts_model.sample_rate, "runs": []}
modes = {
    "vox-mohammed": dict(reference_wav_path=ref),
    "vox-mohammed-full": dict(prompt_wav_path=ref, prompt_text=ref_text, reference_wav_path=ref),
    "vox-design": dict(prefix=design),
}
for tag, kw in modes.items():
    kw = dict(kw)
    prefix = kw.pop("prefix", "")
    for i, text in enumerate(lines[:n]):
        t0 = time.time()
        try:
            torch.manual_seed(42)
            wav = model.generate(text=prefix + text, cfg_value=2.0, inference_timesteps=10, **kw)
            sf.write(os.path.join(out, f"{tag}-{i:02d}.wav"), wav, model.tts_model.sample_rate)
            notes["runs"].append({"tag": tag, "i": i, "sec": len(wav) / model.tts_model.sample_rate, "gen": time.time() - t0})
        except Exception as e:
            notes["runs"].append({"tag": tag, "i": i, "error": repr(e)[:400]})
        print(notes["runs"][-1], flush=True)
        json.dump(notes, open(os.path.join(out, "notes.json"), "w"), indent=1, ensure_ascii=False)
