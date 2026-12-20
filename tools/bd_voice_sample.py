"""Records the lines in bd_voice_sample.json with the channel voice (Edge Andrew, free) and word timings."""
import json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, ".")
from storyforge import tts
out = Path("bd_voice_sample"); out.mkdir(parents=True, exist_ok=True)
for n, text, mood in json.loads(Path("tools/bd_voice_sample.json").read_text()):
    if (out / f"{n}.npz").exists():
        continue
    r = tts._narrate({"voice": "en-US-AndrewNeural", "scenes": [{"text": text, "delivery": mood}]}, 1.0, "edge")
    np.savez_compressed(out / f"{n}.npz", audio=(r["audio"] * 32767).astype(np.int16))
    (out / f"{n}.json").write_text(json.dumps({"text": text, "sr": r["sr"], "speech_end": r["scenes"][0]["speech_end"], "end": r["scenes"][0]["end"], "words": [list(w) for w in r["words"]]}))
    print("voice ok", n, r["duration"])
