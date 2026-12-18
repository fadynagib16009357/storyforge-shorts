import subprocess

import numpy as np
from PIL import Image

from storyforge import jobs, render_long


def test_clip_scene_plays_and_other_scenes_keep_their_picture(tmp_path):
    clip = tmp_path / "c.mp4"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=lime:s=320x180:d=1:r=10", "-pix_fmt",
                    "yuv420p", str(clip)], check=True)
    pics = []
    for i in range(3):
        pics.append(tmp_path / f"{i}.jpg")
        Image.new("RGB", (1920, 1080), (200, 20, 20)).save(pics[-1])
    wav, ass, out = tmp_path / "a.wav", tmp_path / "a.ass", tmp_path / "o.mp4"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "sine=d=9", str(wav)], check=True)
    timing = {"scenes": [{"start": 0.0}, {"start": 3.0}, {"start": 6.0}]}
    render_long.build_ass({}, [], [], [], 9, ass)
    render_long.render_long({"fast_cuts": True}, pics, timing, wav, ass, out, 9.0, motion=True, fps=10, clips={1: clip})
    for t, green in ((1.5, False), (5.5, True), (7.5, False)):  # 5.5 s: past the clip's end, its last frame holds
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(t), "-i", str(out), "-frames:v", "1", "-f",
                              "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
        r, g, _b = np.frombuffer(raw, np.uint8).reshape(-1, 3).mean(axis=0)
        assert (g > r) == green


def test_only_library_clips_are_used():
    assert jobs.scene_clips([{"text": "a"}, {"clip": "../x.mp4"}, {"clip": "assets/characters/mascot/nope.mp4"}]) == {}
