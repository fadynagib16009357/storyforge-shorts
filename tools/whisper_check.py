"""Transcribe every WAV in a folder with faster-whisper (Arabic) and write transcripts.json next to them."""
import glob
import json
import os
import sys

from faster_whisper import WhisperModel

d = sys.argv[1]
m = WhisperModel(os.environ.get("WHISPER_MODEL", "small"), device="cpu", compute_type="int8")
res = {}
for f in sorted(glob.glob(os.path.join(d, "*.wav"))):
    segs, _ = m.transcribe(f, language="ar", beam_size=5)
    res[os.path.basename(f)] = " ".join(s.text.strip() for s in segs)
    print(os.path.basename(f), res[os.path.basename(f)], flush=True)
json.dump(res, open(os.path.join(d, "transcripts.json"), "w"), ensure_ascii=False, indent=1)
