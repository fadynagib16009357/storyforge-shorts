"""VoxCPM2 voice worker (OpenBMB, Apache-2.0, free, runs on CPU) for Arabic narration (owner 2026-12-24).

Runs in its OWN Python environment (VOXCPM_PYTHON), like the Chatterbox and VoiceTut workers. storyforge/tts.py starts
it once per narration and talks to it over stdin/stdout, one JSON object per line:
  in:  {"text": "...", "out": "/path/line.npy", "seed": 0}     out: "@@SF {"ok": true, "sec": 4.2, "gen": 9.1}"
The voice comes from a reference clip (VOXCPM_REF_WAV); with VOXCPM_REF_TEXT (its exact words) the model continues
from the clip, which copies the voice most closely. Audio is returned at 24 kHz (the app's rate).
Only lines starting with "@@SF " are replies; anything else on stdout is the library's own printing.
"""
import json
import os
import sys
import time


def main():
    import numpy as np
    import torch
    from voxcpm import VoxCPM

    torch.set_num_threads(max(1, os.cpu_count() or 1))
    try:  # speed check: the app's runs were ~5x slower per step than the test runs (2026-12-24)
        cpu = next((l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")), "?")
        mem = next((l.split()[1] for l in open("/proc/meminfo") if l.startswith("MemAvailable")), "?")
        print(f"voxcpm machine: {cpu}, {os.cpu_count()} cpus, torch threads {torch.get_num_threads()}, "
              f"available memory {int(mem) // 1024 if mem != '?' else '?'} MB", flush=True)
    except Exception:
        pass
    model = VoxCPM.from_pretrained(os.environ.get("VOXCPM_MODEL") or "openbmb/VoxCPM2", load_denoiser=False)
    sr = model.tts_model.sample_rate
    ref = os.environ.get("VOXCPM_REF_WAV") or None
    ref_text = os.environ.get("VOXCPM_REF_TEXT") or None
    steps = int(os.environ.get("VOXCPM_STEPS") or 10)
    cfg = float(os.environ.get("VOXCPM_CFG") or 2.0)
    print("@@SF " + json.dumps({"ready": True, "sr": 24000}), flush=True)
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            req = json.loads(line)
            t0 = time.time()
            kw = {}
            if ref:
                kw["reference_wav_path"] = ref
                if ref_text:
                    kw.update(prompt_wav_path=ref, prompt_text=ref_text)
            torch.manual_seed(int(req.get("seed", 0)) + 42)  # this voxcpm version has no seed argument
            with torch.inference_mode():
                # a take that runs on far past the text (normal: ~0.5 frames per text token) is cut and made again;
                # the library's default allows 6x and once spent an hour on one line
                wav = model.generate(text=req["text"], cfg_value=cfg, inference_timesteps=steps, retry_badcase=True,
                                     retry_badcase_max_times=int(os.environ.get("VOXCPM_RETRIES") or 2),
                                     retry_badcase_ratio_threshold=float(os.environ.get("VOXCPM_MAX_RATIO") or 1.2),
                                     **kw)
            a = np.asarray(wav, dtype=np.float32).reshape(-1)
            if sr != 24000:  # the app works at 24 kHz
                import torchaudio.functional as F
                a = F.resample(torch.from_numpy(a), sr, 24000).numpy().astype(np.float32)
            np.save(req["out"], a)
            print("@@SF " + json.dumps({"ok": True, "sec": len(a) / 24000, "gen": time.time() - t0}), flush=True)
        except Exception as e:  # report and keep serving
            print("@@SF " + json.dumps({"ok": False, "error": f"{type(e).__name__}: {e}"[:400]}), flush=True)


if __name__ == "__main__":
    main()
