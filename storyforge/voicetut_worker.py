"""VoiceTut-TTS voice worker (Egyptian Arabic, Apache-2.0, free, runs on CPU).

Runs in its OWN Python environment (VOICETUT_PYTHON), like chatterbox_worker.py, and speaks the same protocol:
  in:  {"text": "...", "speaker": "Mohammed", "out": "/path/line.npy"}     out: "@@SF {"ok": true, "sec": 4.2, "gen": 9.1}"
Only lines starting with "@@SF " are replies; anything else on stdout is the library's own printing.
"""
import json
import os
import sys
import time


def main():
    import numpy as np
    import torch
    from voicetut_tts import VoiceTutTTS

    torch.set_num_threads(max(1, os.cpu_count() or 1))
    steps = int(os.environ.get("VOICETUT_STEPS") or 16)
    # float32: half precision is slow or unsupported on CPUs
    model = VoiceTutTTS.from_pretrained(os.environ.get("VOICETUT_MODEL") or "mohammedaly22/VoiceTut-TTS",
                                        device="cpu", dtype="float32")
    sr = model.sampling_rate
    if sr != 24000:
        raise RuntimeError(f"expected 24000 Hz audio, got {sr}")
    print("@@SF " + json.dumps({"ready": True, "sr": sr}), flush=True)
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            req = json.loads(line)
            t0 = time.time()
            torch.manual_seed(int(req.get("seed", 0)))  # a new seed gives a new take of the same line
            with torch.inference_mode():
                a = np.asarray(model.synthesize(req["text"], speaker=req["speaker"], num_step=steps), dtype=np.float32)
            np.save(req["out"], a.reshape(-1))
            print("@@SF " + json.dumps({"ok": True, "sec": a.size / sr, "gen": time.time() - t0}), flush=True)
        except Exception as e:  # report and keep serving
            print("@@SF " + json.dumps({"ok": False, "error": f"{type(e).__name__}: {e}"[:400]}), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # tell the app why it could not start
        print("@@SF " + json.dumps({"ready": False, "error": f"{type(e).__name__}: {e}"[:400]}), flush=True)
        sys.exit(1)
