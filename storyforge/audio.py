"""Original, procedurally generated background music and sound effects.

Everything is synthesized from scratch with numpy, so there are no third-party copyrights
and no Content ID matches. Music adapts to the story mood; voice ducks the music automatically.
"""
import wave

import numpy as np

SR = 44100
rng = np.random.default_rng()

# mood -> (root MIDI note, chord progression as semitone triads, tempo bpm, brightness 0..1, pulse)
MOODS = {
    "mystery": (50, [(0, 3, 7), (-4, 0, 3), (-2, 2, 5), (-5, -2, 2)], 72, 0.45, "pluck"),
    "horror": (45, [(0, 1, 7), (0, 3, 6), (-1, 3, 6), (0, 1, 6)], 60, 0.20, "heartbeat"),
    "emotional": (55, [(0, 4, 7), (-3, 0, 4), (-7, -3, 0), (-5, -1, 2)], 70, 0.65, "piano"),
    "psychological": (48, [(0, 3, 7), (1, 4, 8), (0, 3, 6), (-1, 3, 6)], 84, 0.35, "tick"),
    "scifi": (52, [(0, 7, 14), (-3, 4, 9), (-5, 2, 7), (-7, 0, 5)], 66, 0.55, "arp"),
    "lesson": (57, [(0, 4, 7), (-5, -1, 2), (-3, 0, 4), (-7, -3, 0)], 76, 0.70, "piano"),
    "energy": (50, [(0, 7, 12), (-4, 3, 8), (-2, 5, 10), (-5, 2, 7)], 96, 0.60, "arp"),
    # owner 2026-12-23 (History Decoded, Arabic): calm desert music in maqam Hijaz, a soft oud-like melody
    "desert": (50, [(0, 4, 7), (1, 5, 8), (0, 4, 7), (-2, 1, 5)], 58, 0.35, "oud"),
}
HIJAZ = (0, 1, 4, 5, 7, 8, 10, 12)  # D Eb F# G A Bb C D


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def _fft_lowpass(x, cutoff):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1 / (1 + (f / cutoff) ** 4)
    return np.fft.irfft(X, n=len(x))


def _pad(freqs, dur, bright):
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for f in freqs:
        for det in (-0.12, 0.0, 0.11):
            ff = f * 2 ** (det / 12)
            ph = rng.uniform(0, 2 * np.pi)
            saw = 2 * ((ff * t + ph / (2 * np.pi)) % 1) - 1
            out += 0.5 * np.sin(2 * np.pi * ff * t + ph) + 0.18 * bright * saw
    env = np.minimum(1, np.minimum(t / 1.2, (dur - t) / 1.2).clip(0))
    return out * env / (len(freqs) * 3)


def _pluck(f, dur=1.6, bright=0.5):
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = sum((0.6 ** k) * np.sin(2 * np.pi * f * (k + 1) * t) for k in range(5))
    return s * np.exp(-t * (3.2 - bright)) * 0.5


def _piano(f, dur=2.4):
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = sum((0.5 ** k) * np.sin(2 * np.pi * f * (k + 1) * 1.0007 ** k * t) for k in range(6))
    return s * (np.exp(-t * 2.2) * 0.8 + 0.2 * np.exp(-t * 0.6)) * 0.45


def _thump(f=55, dur=0.35):
    n = int(dur * SR)
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * (f + 40 * np.exp(-t * 30)) * t) * np.exp(-t * 14)


def music(mood, duration):
    root, prog, bpm, bright, pulse = MOODS.get(mood, MOODS["mystery"])
    n = int(duration * SR)
    out = np.zeros(n + SR * 3)
    beat = 60 / bpm
    bar = beat * 4
    chord_len = bar * 2
    t0, ci = 0.0, 0
    while t0 < duration:
        ch = prog[ci % len(prog)]
        freqs = [mtof(root + s) for s in ch] + [mtof(root - 12 + ch[0])]
        seg = _pad(freqs, chord_len + 1.2, bright)
        i = int(t0 * SR)
        out[i:i + len(seg)] += seg[: len(out) - i]
        # rhythmic layer
        steps = int(chord_len / beat)
        for k in range(steps):
            tt = t0 + k * beat
            j = int(tt * SR)
            if pulse == "heartbeat" and k % 2 == 0:
                for d in (0, 0.22):
                    s = _thump(48, 0.4) * 0.5
                    jj = j + int(d * SR)
                    out[jj:jj + len(s)] += s[: max(0, len(out) - jj)]
            elif pulse == "tick":
                s = rng.normal(0, 1, int(0.02 * SR)) * np.exp(-np.arange(int(0.02 * SR)) / 150) * 0.05
                out[j:j + len(s)] += s[: max(0, len(out) - j)]
            elif pulse in ("pluck", "arp"):
                note = ch[(k * (2 if pulse == "arp" else 1)) % 3] + (12 if pulse == "arp" else 0)
                if pulse == "arp" or k % 2 == 0:
                    s = _pluck(mtof(root + 12 + note), 1.4, bright) * (0.22 if pulse == "arp" else 0.3)
                    out[j:j + len(s)] += s[: max(0, len(out) - j)]
            elif pulse == "oud" and k % 2 == 0:  # slow melody walking on the Hijaz scale, sometimes resting
                if rng.random() < 0.75:
                    deg = HIJAZ[int(rng.integers(0, len(HIJAZ)))]
                    s = _pluck(mtof(root + 12 + deg), 1.8, bright) * 0.22
                    out[j:j + len(s)] += s[: max(0, len(out) - j)]
            elif pulse == "piano" and k % 2 == 0:
                s = _piano(mtof(root + 12 + ch[(k // 2) % 3]), 2.4) * 0.35
                out[j:j + len(s)] += s[: max(0, len(out) - j)]
        t0 += chord_len
        ci += 1
    out = out[:n]
    out = _fft_lowpass(out, 900 + 3500 * bright)
    # slow swell + fade out
    t = np.arange(n) / SR
    out *= np.clip(t / 2.0, 0, 1) * np.clip((duration - t) / 2.5, 0, 1)
    out /= np.max(np.abs(out)) or 1
    return out.astype(np.float32)


# ---------------- sound effects ----------------
def _noise(d):
    return rng.normal(0, 1, int(d * SR))


def sfx(name):
    if name in (None, "none"):
        return None
    t = lambda d: np.arange(int(d * SR)) / SR
    if name == "whoosh":
        d = 0.7; x = _noise(d); tt = t(d)
        env = np.sin(np.pi * tt / d) ** 2
        return _fft_lowpass(x, 2500) * env * 0.5
    if name == "boom":
        d = 2.2; tt = t(d)
        s = np.sin(2 * np.pi * (34 + 60 * np.exp(-tt * 6)) * tt) * np.exp(-tt * 1.6)
        s += _fft_lowpass(_noise(d), 300) * np.exp(-tt * 4) * 0.4
        return s * 0.9
    if name == "riser":
        d = 1.8; tt = t(d)
        s = _fft_lowpass(_noise(d), 5000) * (tt / d) ** 2 * 0.35
        s += np.sin(2 * np.pi * (200 * 2 ** (tt / d * 2)) * tt) * (tt / d) ** 2 * 0.2
        return s
    if name == "heartbeat":
        out = np.zeros(int(2.0 * SR))
        for st in (0.0, 0.25, 1.0, 1.25):
            th = _thump(50, 0.35)
            i = int(st * SR); out[i:i + len(th)] += th
        return out * 0.9
    if name == "tick":
        out = np.zeros(int(1.2 * SR))
        for st in (0.0, 0.6):
            c = _noise(0.015) * np.exp(-np.arange(int(0.015 * SR)) / 80)
            i = int(st * SR); out[i:i + len(c)] += _fft_lowpass(c, 6000)
        return out * 0.6
    if name == "chime":
        d = 3.0; tt = t(d)
        s = sum(np.sin(2 * np.pi * f * tt) * np.exp(-tt * (1.2 + k)) for k, f in enumerate((1318.5, 1975.5, 2637)))
        return s * 0.18
    if name in ("static", "radio"):
        d = 1.4; tt = t(d); x = _noise(d)
        x = x - _fft_lowpass(x, 800)
        s = x * (0.5 + 0.5 * (np.sin(2 * np.pi * 7 * tt) > 0)) * np.sin(np.pi * tt / d) * 0.25
        if name == "radio":
            s += np.sin(2 * np.pi * 1000 * tt) * (tt < 0.12) * 0.15
        return s
    if name == "drone":
        d = 4.0; tt = t(d)
        s = (np.sin(2 * np.pi * 41.2 * tt) + 0.6 * np.sin(2 * np.pi * 43.1 * tt) + 0.3 * np.sin(2 * np.pi * 82.4 * tt))
        return s * np.sin(np.pi * tt / d) * 0.35
    if name == "wind":
        d = 3.5; tt = t(d)
        x = _fft_lowpass(_noise(d), 700)
        return x * (0.6 + 0.4 * np.sin(2 * np.pi * 0.4 * tt)) * np.sin(np.pi * tt / d) * 0.4
    if name == "footsteps":
        out = np.zeros(int(2.4 * SR))
        for k in range(4):
            st = _fft_lowpass(_noise(0.09), 900) * np.exp(-np.arange(int(0.09 * SR)) / 900)
            st += _thump(90, 0.09) * 0.6
            i = int(k * 0.55 * SR); out[i:i + len(st)] += st
        return out * 0.55
    if name == "creak":
        d = 1.1; tt = t(d)
        f = 180 + 70 * np.sin(2 * np.pi * 1.3 * tt)
        saw = 2 * ((np.cumsum(f) / SR) % 1) - 1
        grain = (rng.random(len(tt)) < 0.04) * 1.0
        return _fft_lowpass(saw * (0.4 + grain), 1800) * np.sin(np.pi * tt / d) * 0.25
    if name == "door":
        out = sfx("creak") * 0.8
        th = _thump(70, 0.3) * 0.7
        out[-len(th):] += th
        return out
    if name == "phone":
        out = np.zeros(int(1.0 * SR))
        for st in (0.0, 0.3):
            tt = t(0.18)
            b = np.sin(2 * np.pi * 170 * tt) * (np.sin(2 * np.pi * 30 * tt) > 0) * 0.35
            i = int(st * SR); out[i:i + len(b)] += b
        return out
    if name == "flicker":
        d = 0.9; tt = t(d)
        hum = np.sin(2 * np.pi * 120 * tt) * 0.12
        gate = (rng.random(int(d * 25) + 1) > 0.4).repeat(int(SR / 25) + 1)[: len(tt)].astype(float)
        clicks = _noise(d) * (np.diff(np.concatenate([[0], gate])) != 0) * 0.6
        return hum * gate + clicks
    if name == "horses":  # galloping hooves on hard sand: three-beat gallop, slightly uneven, passing by
        d = 3.6; out = np.zeros(int(d * SR)); tt = t(d)
        cyc, st = 0.36, 0.05
        while st < d - 0.2:
            for off in (0.0, 0.07, 0.15):
                h = _thump(95 + rng.uniform(-10, 10), 0.08) * 0.7
                c = _fft_lowpass(_noise(0.03), 2500) * np.exp(-np.arange(int(0.03 * SR)) / 200) * 0.5
                i = int((st + off + rng.uniform(-0.01, 0.01)) * SR)
                out[i:i + len(h)] += h[: max(0, len(out) - i)]
                out[i:i + len(c)] += c[: max(0, len(out) - i)]
            st += cyc
        dust = _fft_lowpass(_noise(d), 1200) * 0.08
        return (out + dust) * np.sin(np.pi * tt / d) * 0.8
    if name == "sand":  # desert wind carrying sand: a high hiss in gusts over a low wind
        d = 4.0; tt = t(d)
        x = _noise(d)
        hiss = (x - _fft_lowpass(x, 2500))
        hiss = _fft_lowpass(hiss, 7000) * (0.4 + 0.6 * np.clip(np.sin(2 * np.pi * 0.35 * tt + rng.uniform(0, 6)), 0, 1))
        low = _fft_lowpass(_noise(d), 500) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.25 * tt))
        return (hiss * 0.25 + low * 0.35) * np.sin(np.pi * tt / d)
    if name in ("battle", "crowd"):  # many men shouting together (formant-shaped voices) over a low roar
        d = 3.2; tt = t(d); out = np.zeros(len(tt))
        voices = 18 if name == "battle" else 10
        for _ in range(voices):
            f0 = rng.uniform(95, 175)
            vib = 1 + 0.03 * np.sin(2 * np.pi * rng.uniform(4, 7) * tt)
            saw = 2 * ((np.cumsum(f0 * vib) / SR) % 1) - 1
            st, ln = rng.uniform(0, d * 0.5), rng.uniform(0.9, d * 0.9)
            env = np.clip((tt - st) / 0.15, 0, 1) * np.clip((st + ln - tt) / 0.4, 0, 1)
            out += saw * env * rng.uniform(0.5, 1.0)
        spec = np.fft.rfft(out); fr = np.fft.rfftfreq(len(out), 1 / SR)
        form = sum(np.exp(-((fr - fc) / bw) ** 2) * g for fc, bw, g in ((750, 160, 1.0), (1200, 200, 0.7), (2600, 300, 0.25)))
        out = np.fft.irfft(spec * form, len(out))
        out /= np.max(np.abs(out)) or 1
        roar = _fft_lowpass(_noise(d), 400) * 0.25
        return (out * (0.55 if name == "battle" else 0.4) + roar) * np.sin(np.pi * tt / d) ** 0.5
    if name == "swords":  # two metal blades clashing, then ringing
        d = 1.6; out = np.zeros(int(d * SR))
        for st in (0.0, 0.45):
            tt = t(d - st)
            ring = sum(np.sin(2 * np.pi * f * tt) * np.exp(-tt * k) for f, k in ((1180, 5), (2730, 7), (4150, 9), (5620, 12)))
            hit = _noise(0.02) * np.exp(-np.arange(int(0.02 * SR)) / 120)
            i = int(st * SR)
            out[i:] += ring[: len(out) - i] * 0.12
            out[i:i + len(hit)] += hit * 0.5
        return out / (np.max(np.abs(out)) or 1) * 0.8
    if name == "power_down":
        d = 1.6; tt = t(d)
        return np.sin(2 * np.pi * (220 * np.exp(-tt * 2.2)) * tt) * np.exp(-tt * 1.8) * 0.35
    return None


def mix(voice, voice_sr, mood, scene_times, scene_sfx, duration, twist_time=None, with_music=True):
    """Mix narration + music + sfx; returns stereo float32 @44.1k. with_music=False: narration and sfx only."""
    n = int(duration * SR)
    # resample voice to 44.1k (linear interpolation is fine for speech at this ratio)
    v = np.interp(np.arange(n) * voice_sr / SR, np.arange(len(voice)), voice, right=0.0)
    m = music(mood, duration)[:n] if with_music else np.zeros(n)
    m = np.pad(m, (0, n - len(m)))
    # sidechain ducking: music drops while narration is speaking
    win = int(0.05 * SR)
    env = np.sqrt(np.convolve(v ** 2, np.ones(win) / win, mode="same"))
    env = np.convolve((env > 0.02).astype(float), np.ones(int(0.25 * SR)) / int(0.25 * SR), mode="same")
    duck = 1.0 - 0.55 * np.clip(env, 0, 1)
    music_gain = 0.20
    fx = np.zeros(n)
    for (start, name) in zip([s["start"] for s in scene_times], scene_sfx):
        s = sfx(name)
        if s is None:
            continue
        i = max(0, int((start - 0.08) * SR))
        seg = s[: max(0, n - i)]
        fx[i:i + len(seg)] += seg * 0.55
    if twist_time is not None:  # music dips right before the twist for impact
        i = int(twist_time * SR)
        dip = np.ones(n)
        w = int(0.9 * SR)
        dip[max(0, i - w):i] = np.linspace(1, 0.15, min(w, i))
        dip[i:i + w] = np.linspace(0.15, 1, len(dip[i:i + w]))
        m = m * dip
    mono_music = m * music_gain * duck
    # light stereo widening for music, voice centered
    delay = int(0.012 * SR)
    left = v + mono_music + fx * 0.9
    right = v + np.concatenate([np.zeros(delay), mono_music[:-delay]]) + fx * 0.9
    out = np.stack([left, right], axis=1)
    out /= max(1.0, np.max(np.abs(out)) / 0.95)
    return out.astype(np.float32)


def write_wav(path, stereo, sr=SR):
    pcm = (np.clip(stereo, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
