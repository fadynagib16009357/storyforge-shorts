"""Speak sample Arabic lines with VoiceTut through storyforge.tts: python tools/voicetut_sample.py OUT_DIR"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import soundfile as sf  # noqa: E402

from storyforge import tts  # noqa: E402

LINES = {
    "egyptian": "تخيل إنك صحيت الصبح ولقيت كل حاجة حواليك اتغيرت. ده بالظبط اللي حصل ليوسف.",
    "fusha": "كان يوسف أحب أبناء يعقوب إلى قلبه، فصنع له قميصا ملونا، فغار منه إخوته.",
}
out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
for speaker in ("Mohammed", "Yasmin"):
    for name, text in LINES.items():
        t0 = time.time()
        nar = tts.narrate({"voice": f"ar-VoiceTut-{speaker}", "engine": "voicetut", "scenes": [{"text": text}]})
        assert nar["engine"] == "voicetut", f"fell back to {nar['engine']}"
        assert nar["duration"] > 3, "audio too short"
        sf.write(out / f"{speaker}-{name}.wav", nar["audio"], nar["sr"])
        print(f"{speaker} {name}: {nar['duration']:.1f} s of audio in {time.time() - t0:.0f} s, {len(nar['words'])} words")
from faster_whisper import WhisperModel  # noqa: E402

w = WhisperModel("small", device="cpu", compute_type="int8")
for f in sorted(out.glob("*.wav")):  # what a listener (Whisper) hears, to compare with LINES
    print(f"{f.stem} heard: " + " ".join(s.text.strip() for s in w.transcribe(str(f), language="ar")[0]))
print(f"speed: {tts._vt['gen'] / tts._vt['sec']:.1f} s of work per second of speech")
