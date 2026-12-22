"""Chatterbox Turbo voice worker (Resemble AI, MIT license, free, runs on CPU).

Runs in its OWN Python environment (CHATTERBOX_PYTHON), because chatterbox-tts pins torch, transformers and
diffusers versions that clash with the app's own packages. storyforge/tts.py starts it once per narration and
talks to it over stdin/stdout, one JSON object per line:
  in:  {"text": "...", "out": "/path/line.npy"}     out: "@@SF {"ok": true, "sec": 4.2, "gen": 9.1}"
The model is loaded once (built-in voice, or a reference clip in CHATTERBOX_VOICE_WAV, at least 5 seconds).
Only lines starting with "@@SF " are replies; anything else on stdout is the library's own printing.
"""
import json
import os
import sys
import time


def main():
    import numpy as np
    import torch
    from chatterbox.tts_turbo import ChatterboxTurboTTS

    torch.set_num_threads(max(1, os.cpu_count() or 1))
    model = ChatterboxTurboTTS.from_pretrained(device="cpu")
    ref = os.environ.get("CHATTERBOX_VOICE_WAV") or None
    if ref:
        model.prepare_conditionals(ref)
    print("@@SF " + json.dumps({"ready": True, "sr": model.sr}), flush=True)
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            req = json.loads(line)
            t0 = time.time()
            with torch.inference_mode():
                wav = model.generate(req["text"])
            a = wav.squeeze(0).numpy().astype(np.float32)
            np.save(req["out"], a)
            print("@@SF " + json.dumps({"ok": True, "sec": len(a) / model.sr, "gen": time.time() - t0}), flush=True)
        except Exception as e:  # report and keep serving
            print("@@SF " + json.dumps({"ok": False, "error": f"{type(e).__name__}: {e}"[:400]}), flush=True)


if __name__ == "__main__":
    main()
