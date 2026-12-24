import json
import time

import pytest

from storyforge import config, jobs, planner, related, research
from storyforge.errors import QuotaExhausted


def test_defaults_and_validation():
    o = jobs.clean_options({"topic": "  The Story of Joseph <script> "})
    assert o["topic"] == "The Story of Joseph script"
    assert (o["profile"], o["long_minutes"], o["shorts"], o["language"]) == ("bible", 10, 3, "en-US")
    assert o["passage"] == "Genesis 37-50"  # from the Joseph seed
    o = jobs.clean_options({"topic": "Roman Empire", "profile": "nope", "shorts": "99", "long_minutes": "1", "publish": "x"})
    assert (o["profile"], o["shorts"], o["long_minutes"], o["publish"]) == ("bible", 10, 3, "auto")
    with pytest.raises(ValueError):
        jobs.clean_options({"topic": "a"})


def test_requests_create_cancel_retry():
    jobs.write_request("start", {"options": {"topic": "History of Rome", "profile": "history"}})
    out = jobs.process_requests()
    assert out[0].startswith("started")
    job = jobs.all_jobs()[0]
    assert job["status"] == "queued" and job["stage"] == "plan"
    jobs.write_request("cancel", {"id": job["id"]})
    jobs.process_requests()
    assert jobs.load(job["id"])["status"] == "cancelled"
    jobs.write_request("retry", {"id": job["id"]})
    jobs.process_requests()
    assert jobs.load(job["id"])["status"] == "queued"
    idx = json.loads((config.STATE_DIR / "jobs" / "index.json").read_text())
    assert idx["jobs"][0]["id"] == job["id"]
    assert not list((config.STATE_DIR / "requests").glob("*.json"))


def test_scripture_is_never_invented():
    assert research.normalize_ref("genesis 45:4 - 5") == "Genesis 45:4-5"
    assert research.normalize_ref("not a ref") is None
    w = []
    s = planner._clean_scene({"scripture": "Genesis 50:20", "intro": "He said:", "text": "INVENTED"}, set(), w)
    assert s["text"].startswith("He said: As for you, you meant evil against me") and "INVENTED" not in s["text"]
    assert s["ref"] == "Genesis 50:20"
    assert planner._clean_scene({"scripture": "Genesis 99:99", "text": ""}, set(), w) is None
    assert any("could not fetch" in x for x in w)


def test_ai_plan_steps_and_resume(fake_llm):
    job = jobs.create({"topic": "Joseph in Egypt test", "profile": "bible", "shorts": 2, "long_minutes": 4,
                       "use_seed": False, "passage": "Genesis 37-50"})
    saved = []

    def save_step(name, value):
        job["plan_steps"][name] = value
        saved.append(name)
    plan = planner.make_plan(job, save_step)
    assert saved[:2] == ["research", "outline"] and "metadata" in saved
    assert len(plan["shorts"]) == 2 and plan["yt"]["title"] == "Long Video Title"
    sc = planner.all_scenes(plan)
    assert sc[0]["text"].startswith("A better opening line")  # editorial fix applied
    assert sum(1 for s in sc if s.get("ref") == "Genesis 50:20") == 4  # one valid quote per chapter, exact text
    assert not any("99:99" in (s.get("ref") or "") for s in sc)
    # resuming re-uses the saved steps and makes no new model calls
    n = len(fake_llm.CALLS)
    planner.make_plan(job, save_step)
    assert len(fake_llm.CALLS) == n


def test_joseph_seed_plan():
    job = jobs.create({"topic": "The Story of Joseph"})
    jobs.stage_plan(job, time.time() + 600)
    plan = job["plan"]
    words = sum(len(s["text"].split()) for s in planner.all_scenes(plan))
    assert 1300 <= words <= 1900
    assert [s["n"] for s in plan["shorts"]] == [1, 2, 3]
    refs = [s["ref"] for s in planner.all_scenes(plan) if s.get("ref")]
    assert refs == ["Genesis 37:3", "Genesis 39:2", "Genesis 41:16", "Genesis 45:4-5", "Genesis 50:20"]
    titles = {s["yt"]["title"] for s in plan["shorts"]}
    assert len(titles) == 3  # distinct Shorts
    assert plan["label_start"].startswith("A dramatized retelling of Genesis")


def test_related_video_is_reported_honestly():
    cap = related.capability()
    assert cap["api_supported"] is False
    rec = related.link("SHORT123", "LONG456", "My Video")
    assert rec["status"] == "manual_required"
    assert "SHORT123" in rec["instructions"] and "LONG456" in rec["instructions"]
    assert related.mark_done(rec)["status"] == "linked_manually"


def _ready_job(tmp_path):
    """A job that is ready to publish, with tiny local files standing in for the rendered videos."""
    job = jobs.create({"topic": "The Story of Joseph", "publish": "public"})
    jobs.stage_plan(job, time.time() + 600)
    from storyforge import storage
    long_f = config.WORK_DIR / "long.mp4"
    long_f.write_bytes(b"long")
    job["assets"]["long"] = {**jobs.store_video(job, long_f), "duration": 600}
    for n in (1, 2, 3):
        f = config.WORK_DIR / f"s{n}.mp4"
        f.write_bytes(f"s{n}".encode())
        job["assets"]["shorts"].append({**jobs.store_video(job, f), "n": n, "duration": 50})
    th = config.STATE_DIR / "jobs" / job["id"] / "thumb.jpg"
    th.parent.mkdir(parents=True, exist_ok=True)
    th.write_bytes(b"jpg")
    job["thumb_path"] = f"state/jobs/{job['id']}/thumb.jpg"
    job["chapters"] = [[0, "One"], [30, "Two"], [90, "Three"]]
    job["stage"] = "publish"
    assert storage.enabled() is False
    return job


class FakeYT:
    def __init__(self, privacy="public", existing=None, channel_id="UCtiIRJT_o16Gx9X5DYckWfw"):
        self.privacy, self.existing, self.uploads = privacy, existing or {}, []
        self.channel_id, self.comments, self.playlist_adds = channel_id, [], []

    def install(self, mp, suffix=""):
        from storyforge import youtube
        mp.setattr(config, "YT_CLIENT_ID", "x")
        mp.setattr(config, "YT_REFRESH_TOKEN", "y")
        for k, v in (("YT_CLIENT_ID", "x"), ("YT_CLIENT_SECRET", "z"), ("YT_REFRESH_TOKEN", "y")):
            mp.setenv(k + suffix, v)
        mp.setattr(youtube, "channel_info", lambda: {"id": self.channel_id, "title": "My Channel", "uploads": "UU1"})
        mp.setattr(youtube, "ensure_playlist", lambda title, desc="": "PL1")
        mp.setattr(youtube, "add_to_playlist", lambda pid, vid: self.playlist_adds.append((pid, vid)) or True)
        mp.setattr(youtube, "post_comment", lambda vid, text: self.comments.append((vid, text)) or f"C{vid}")
        mp.setattr(youtube, "find_by_ref", lambda tag, pl: self.existing.get(tag))
        mp.setattr(youtube, "set_thumbnail", lambda vid, p: (True, "set"))

        def upload(path, story, privacy, body=None, progress=None):
            vid = f"VID{len(self.uploads) + 1}"
            self.uploads.append((vid, body))
            return vid, self.privacy
        mp.setattr(youtube, "upload", upload)


def test_publish_links_shorts_and_prevents_duplicates(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "ROOT", config.STATE_DIR.parent)
    job = _ready_job(tmp_path)
    yt = FakeYT(existing={jobs.ref_tag(job, "long"): "OLDLONG"})  # long video was uploaded by a killed run
    yt.install(monkeypatch)
    jobs.stage_publish(job, time.time() + 3600)
    assert job["youtube"]["long"]["video_id"] == "OLDLONG"
    assert len(yt.uploads) == 3  # only the Shorts were uploaded
    for vid, body in yt.uploads:
        assert "https://youtu.be/OLDLONG" in body["snippet"]["description"]
        assert body["status"]["containsSyntheticMedia"] is True
        assert body["snippet"]["tags"][0].startswith("sf")  # hidden duplicate-detection tag
    assert all(s["related"]["status"] == "manual_required" for s in job["youtube"]["shorts"])
    # running publish again uploads nothing new
    jobs.stage_publish(job, time.time() + 3600)
    assert len(yt.uploads) == 3


def test_audit_lock_stops_shorts(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "ROOT", config.STATE_DIR.parent)
    job = _ready_job(tmp_path)
    yt = FakeYT(privacy="private")
    yt.install(monkeypatch)
    with pytest.raises(jobs._Hold):
        jobs.stage_publish(job, time.time() + 3600)
    assert job["status"] == "blocked" and len(yt.uploads) == 1
    from storyforge import state
    assert state.load("flags", {}).get("audit_lock") is True


def test_hold_mode_and_auto_mode(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "ROOT", config.STATE_DIR.parent)
    job = _ready_job(tmp_path)
    job["publish"] = "auto"
    monkeypatch.setattr(config, "AUDIT_PASSED", False)
    assert jobs.publish_mode(job) == "public"  # owner 2026-12-09: Bible stories publish without waiting for the audit
    job["profile"] = "history"  # other topics on the default channel still wait for the audit
    assert jobs.publish_mode(job) == "hold"
    with pytest.raises(jobs._Hold):
        jobs.stage_publish(job, time.time() + 3600)
    assert job["status"] == "held"
    monkeypatch.setattr(config, "AUDIT_PASSED", True)
    assert jobs.publish_mode(job) == "public"


def test_long_description_has_chapters_sources_disclosure():
    job = jobs.create({"topic": "The Story of Joseph"})
    jobs.stage_plan(job, time.time() + 600)
    job["chapters"] = [[0, "The Favorite Son"], [65.2, "The Pit"], [3700, "Late"]]
    d = jobs.long_description(job)
    assert "00:00 The Favorite Son" in d and "01:05 The Pit" in d and "1:01:40 Late" in d
    assert "World English Bible" in d and "AI-generated" in d


def test_quota_pause_resumes_from_same_step(monkeypatch):
    job = jobs.create({"topic": "The Story of Joseph", "publish": "hold"})

    def boom(j, d):
        raise QuotaExhausted("cloudflare", jobs.state.now(), "test")
    monkeypatch.setitem(jobs.RUNNERS, "images", boom)
    jobs.run_one(job, time.time() + 3600)
    j = jobs.load(job["id"])
    assert j["status"] == "waiting" and j["stage"] == "images" and j["plan"]  # plan kept, resumes at images
    assert "quota" in j["detail"]


def test_failures_retry_then_fail(monkeypatch):
    job = jobs.create({"topic": "The Story of Joseph", "publish": "hold"})

    def bad(j, d):
        raise RuntimeError("disk exploded")
    monkeypatch.setitem(jobs.RUNNERS, "images", bad)
    for _ in range(3):
        job = jobs.load(job["id"])
        jobs.run_one(job, time.time() + 3600)
    j = jobs.load(job["id"])
    assert j["status"] == "failed" and j["attempts"]["images"] == 3 and "Retry" in j["detail"]
    jobs.write_request("retry", {"id": j["id"]})
    jobs.process_requests()
    assert jobs.load(j["id"])["status"] == "queued"


def test_deadline_saves_and_continues(monkeypatch):
    job = jobs.create({"topic": "The Story of Joseph", "publish": "hold"})
    jobs.run_one(job, time.time() + 100)  # too little time for images: plan finishes, then pauses
    j = jobs.load(job["id"])
    assert j["stage"] == "images" and j["status"] == "waiting" and "next run" in j["detail"]


def test_text_provider_chain(monkeypatch):
    from storyforge import llm
    monkeypatch.setattr(config, "OFFLINE", False)
    calls = []

    def g(*a):
        calls.append("gemini")
        raise llm.ProviderUnavailable("503 high demand")

    def c(*a):
        calls.append("cf")
        return {"ok": 1}
    monkeypatch.setattr(llm, "_gemini", g)
    monkeypatch.setattr(llm, "_cloudflare", c)
    assert llm.generate_json("x") == {"ok": 1} and calls == ["gemini", "cf"]
    assert llm.parse_json('Sure! Here it is: {"a": [1, 2]} hope that helps') == {"a": [1, 2]}


def test_subtitle_words_keep_punctuation():
    from storyforge import tts
    toks = [("They", 0.0, 0.2), ("hated", 0.2, 0.5), ("him", 0.5, 0.7), ("They", 0.9, 1.1), ("could", 1.1, 1.3)]
    out = tts.align_to_text("They hated him. They could", toks)
    assert [w for w, *_ in out] == ["They", "hated", "him.", "They", "could"] and out[2][2] == 0.7
    out = tts.align_to_text("In thirty-seven years, yes.", [("In", 0, .2), ("thirty", .2, .5), ("seven", .5, .8), ("years", .8, 1.1), ("yes", 1.2, 1.4)])
    assert [w for w, *_ in out] == ["In", "thirty-seven", "years,", "yes."] and out[0][1] == 0 and abs(out[-1][2] - 1.4) < 1e-9


def test_redo_request_keeps_script_and_images():
    job = jobs.create({"topic": "The Story of Joseph"})
    jobs.stage_plan(job, time.time() + 600)
    job.update({"stage": "publish", "status": "held", "assets": {"long": {"file": "x"}, "shorts": [{"n": 1}]}, "qa": {"passed": True}})
    jobs.save(job)
    jobs.write_request("redo", {"id": job["id"], "stage": "narrate"})
    jobs.process_requests()
    j = jobs.load(job["id"])
    assert (j["stage"], j["status"]) == ("narrate", "queued") and j["plan"] and "long" not in j["assets"]
    assert j["assets"]["shorts"] == [] and j["redo_narration"] is True


def test_planner_accepts_other_json_shapes():
    assert planner._obj([{"text": "a"}], "scenes") == [{"text": "a"}]
    assert planner._obj({"chapter": {"scenes": [{"text": "b"}]}}, "scenes") == [{"text": "b"}]
    assert planner._obj({"items": [{"text": "c"}]}, "scenes") == [{"text": "c"}]
    assert planner._obj([{"title": "x"}]) == {"title": "x"}
    assert planner._obj("nonsense", "scenes") == [] and planner._obj("nonsense") == {}


def test_short_chapters_are_expanded(fake_llm, monkeypatch):
    from storyforge import llm
    orig = fake_llm.respond
    calls = {"expand": 0}

    def respond(prompt, system):
        if prompt.startswith("Write chapter"):
            return {"scenes": [fake_llm._scene(i, 20) for i in range(3)]}  # far too short
        if prompt.startswith("This draft of chapter"):
            calls["expand"] += 1
            words = int(prompt.split("must be about ")[1].split()[0])
            return {"scenes": [fake_llm._scene(i, 21) for i in range(max(3, words // 21))]}
        return orig(prompt, system)
    monkeypatch.setitem(llm.OFFLINE_HANDLER, "fn", respond)
    job = jobs.create({"topic": "Short writer test", "profile": "history", "shorts": 1, "long_minutes": 4, "use_seed": False})
    plan = planner.make_plan(job, lambda k, v: job["plan_steps"].__setitem__(k, v))
    assert calls["expand"] == 4
    words = sum(len(s["text"].split()) for s in planner.all_scenes(plan))
    assert words >= 4 * 150 * 0.72


def test_cloudflare_text_cap_protects_image_budget(monkeypatch):
    from storyforge import llm, state
    monkeypatch.setattr(config, "CF_API_TOKEN", "t")
    monkeypatch.setattr(config, "CF_ACCOUNT_ID", "a")
    state.count_usage("cloudflare_text", config.CF_TEXT_MAX_CALLS)
    with pytest.raises(QuotaExhausted):
        llm._cloudflare("x", None, 0.5, 1, 100)


def test_jobs_wait_for_flux_instead_of_local_images(monkeypatch):
    from storyforge import images, state
    monkeypatch.setattr(config, "OFFLINE", False)
    monkeypatch.setattr(config, "CF_API_TOKEN", "t")
    state.pause("cloudflare", state.now().replace(year=2099), "used")
    called = []
    monkeypatch.setattr(images, "_local", lambda *a: called.append(1))
    with pytest.raises(QuotaExhausted):
        images.generate({"scenes": [{"visual": "v"}]}, 0, config.WORK_DIR / "x.jpg", allow_local=False)
    assert not called


def test_manual_upload_records_links_and_finishes_job():
    job = jobs.create({"topic": "The Story of Joseph"})
    jobs.stage_plan(job, time.time() + 600)
    job.update({"stage": "publish", "status": "held", "assets": {"long": {"file": "l"}, "shorts": [{"n": 1}, {"n": 2}]}})
    jobs.save(job)
    for n, url in [(0, "https://youtu.be/AAAAAAAAAAA"), (1, "https://youtube.com/shorts/BBBBBBBBBBB?feature=share"),
                   (2, "https://studio.youtube.com/video/CCCCCCCCCCC/edit")]:
        jobs.write_request("manual_uploaded", {"id": job["id"], "n": n, "url": url})
        jobs.process_requests()
    j = jobs.load(job["id"])
    assert j["youtube"]["long"]["video_id"] == "AAAAAAAAAAA"
    assert [s["video_id"] for s in j["youtube"]["shorts"]] == ["BBBBBBBBBBB", "CCCCCCCCCCC"]
    assert j["youtube"]["shorts"][0]["related"]["status"] == "manual_required"
    assert j["status"] == "done" and j["progress"] == 100
    assert jobs.video_id_from("not a link") is None


def test_redo_after_videos_deleted_on_youtube():
    job = jobs.create({"topic": "The Story of Joseph"})
    jobs.stage_plan(job, time.time() + 600)
    job.update({"stage": "done", "status": "done", "allow_local_images": True,
                "assets": {"long": {"file": "x"}, "shorts": [{"n": 1}]},
                "youtube": {"long": {"video_id": "AAAAAAAAAAA"}, "shorts": [{"n": 1, "video_id": "BBBBBBBBBBB"}]}})
    jobs.save(job)
    jobs.write_request("redo", {"id": job["id"], "stage": "images", "forget_uploads": True})
    jobs.process_requests()
    j = jobs.load(job["id"])
    assert (j["stage"], j["status"]) == ("images", "queued") and j["youtube"] == {"shorts": []}
    assert j.get("wipe_images") and "allow_local_images" not in j and "long" not in j["assets"]


def test_wrong_channel_never_uploads(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "ROOT", config.STATE_DIR.parent)
    job = _ready_job(tmp_path)
    job["publish"] = "public"
    yt = FakeYT(channel_id="UCsomeoneelse")
    yt.install(monkeypatch)
    with pytest.raises(jobs._Hold):
        jobs.stage_publish(job, time.time() + 3600)
    assert job["status"] == "blocked" and "Wrong channel" in job["detail"] and yt.uploads == []


def test_business_job_needs_its_own_token(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "ROOT", config.STATE_DIR.parent)
    job = _ready_job(tmp_path)
    job["channel"], job["profile"] = "money-mechanics", "business"
    yt = FakeYT(channel_id="UCqzlj0m_r7MSnxF4XdxbqmQ")
    yt.install(monkeypatch)  # only the Bible Chronicles token is set
    with pytest.raises(jobs._Hold):
        jobs.stage_publish(job, time.time() + 3600)
    assert "not connected" in job["detail"] and yt.uploads == []


def test_business_publish_adds_playlist_and_comment(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "ROOT", config.STATE_DIR.parent)
    job = _ready_job(tmp_path)
    job["channel"], job["profile"], job["publish"] = "money-mechanics", "business", "auto"
    job["plan"]["yt"].update({"playlist": "Company Stories", "pinned_comment": "Which company next?"})
    yt = FakeYT(channel_id="UCqzlj0m_r7MSnxF4XdxbqmQ")
    yt.install(monkeypatch, suffix="_MM")
    jobs.stage_publish(job, time.time() + 3600)
    assert len(yt.uploads) == 4  # auto = public right after QA on this channel
    assert job["youtube"]["long"]["playlist"] == "Company Stories"
    assert yt.comments and yt.comments[0][1] == "Which company next?"


def test_channel_options():
    o = jobs.clean_options({"channel": "money-mechanics", "long_minutes": 0, "shorts": 3})
    assert (o["profile"], o["topic"], o["long_minutes"], o["shorts"]) == ("arab_history", "auto", 0, 3)
    o = jobs.clean_options({"channel": "money-mechanics", "profile": "bible", "topic": "Black holes"})
    assert o["profile"] == "arab_history"  # a niche never leaks into the other channel
    o = jobs.clean_options({"channel": "money-mechanics", "profile": "business", "topic": "auto"})
    assert o["profile"] == "arab_history"  # owner 2026-12-17: no more business videos on this channel
    o = jobs.clean_options({"topic": "Ruth"})
    assert o["channel"] == "bible-chronicles" and o["profile"] == "bible"
    o = jobs.clean_options({"channel": "bible-chronicles", "profile": "english_lessons", "topic": "auto"})
    assert o["profile"] == "english_lessons" and o["topic"] == "auto"  # owner 2026-12-22: English lessons


def test_chart_values_must_come_from_research():
    from storyforge import planner
    notes = "Revenue fell from $11.06 billion in 1995 to $7.1 billion in 1997, after $9.8 billion in 1996."
    ok, why = planner._verify_chart({"kind": "bar", "labels": ["1995", "1996", "1997"], "values": [11.06, 9.8, 7.1]}, notes)
    assert ok and why is None
    bad, why = planner._verify_chart({"labels": ["1995", "1996"], "values": [11.06, 12.5]}, notes)
    assert bad is None and "12.5" in why


def test_schedule_creates_business_jobs(monkeypatch):
    from datetime import datetime, timezone
    from storyforge import discover
    for k, v in (("YT_CLIENT_ID", "x"), ("YT_CLIENT_SECRET", "z"), ("YT_REFRESH_TOKEN", "y")):
        monkeypatch.setenv(k + "_MM", v)
    monday = datetime(2026, 12, 7, 9, tzinfo=timezone.utc)
    assert discover.due_jobs(monday) == []  # auto is off until turned on
    discover.set_schedule("money-mechanics", auto=True)
    assert discover.any_due(monday)
    due = discover.due_jobs(monday)
    assert due[0][1]["long_minutes"] == 10 and due[0][1]["shorts"] == 2
    assert discover.due_jobs(monday) == []  # once per day
    sat = datetime(2026, 12, 12, 9, tzinfo=timezone.utc)
    assert discover.due_jobs(sat)[0][1]["long_minutes"] == 10  # History Decoded: a video every day
    discover.set_schedule("money-mechanics", paused=True)
    assert discover.due_jobs(datetime(2026, 12, 9, 9, tzinfo=timezone.utc)) == []


def test_topic_discovery_avoids_repeats(monkeypatch):
    from storyforge import discover, llm
    monkeypatch.setattr(discover, "past_topics", lambda ch: ["Why the Titanic really sank"])
    monkeypatch.setattr(llm, "generate_json", lambda *a, **k: {"topics": [
        {"topic": "Why the Titanic sank"}, {"topic": "The mystery of the Mary Celeste"}]})
    assert discover.pick_topic("money-mechanics") == "The mystery of the Mary Celeste"


def test_cloudflare_response_shapes():
    from storyforge import llm
    assert llm._cf_text({"response": '{"a": 1}'}) == '{"a": 1}'
    assert llm._cf_text({"choices": [{"message": {"content": "x"}}]}) == "x"
    assert llm._cf_text({"output": [{"type": "reasoning", "content": [{"text": "think"}]},
                                     {"type": "message", "content": [{"type": "output_text", "text": "y"}]}]}) == "y"


def test_ready_script_becomes_a_job(monkeypatch):
    import json as _j
    q = config.STATE_DIR / "scripts" / "queue" / "money-mechanics"
    q.mkdir(parents=True, exist_ok=True)
    (q / "costco.json").write_text(_j.dumps({"topic": "How Costco makes money", "long_minutes": 10,
                                            "plan": {"title": "Costco", "shorts": [{}, {}, {}]}}))
    (q / "broken.json").write_text("{not json")
    made = jobs.take_ready_scripts()
    assert len(made) == 1 and made[0]["channel"] == "money-mechanics" and made[0]["script"].startswith("used/")
    assert made[0]["shorts"] == 3 and jobs.find_seed(made[0])["topic"] == "How Costco makes money"
    assert (config.STATE_DIR / "scripts" / "rejected" / "broken.json").exists()
    assert not list(q.glob("*.json"))


def test_body_decoded_long_video_every_8_hours(monkeypatch):
    from datetime import datetime, timezone
    from storyforge import discover
    for k, v in (("YT_CLIENT_ID", "x"), ("YT_CLIENT_SECRET", "z"), ("YT_REFRESH_TOKEN", "y")):
        monkeypatch.setenv(k + "_BD", v)
    discover.set_schedule("body-decoded", auto=True)
    t = lambda h, m=17: datetime(2026, 12, 19, h, m, tzinfo=timezone.utc)
    first = discover.due_jobs(t(0))
    assert first and first[0][1]["shorts"] == 2           # the first long video of the day carries the Shorts
    assert discover.due_jobs(t(3)) == []                   # too soon
    second = discover.due_jobs(t(8))
    assert second and second[0][1]["shorts"] == 0 and second[0][1]["long_minutes"] == 8
    assert discover.due_jobs(t(12)) == []
    assert discover.due_jobs(t(16)) and discover.due_jobs(t(20)) == [] # three a day at most
    assert discover.due_jobs(datetime(2026, 12, 20, 0, 17, tzinfo=timezone.utc))  # next day starts again


def test_shorts_first_runs_shorts_then_returns_to_narrate(monkeypatch, tmp_path):
    from storyforge import jobs
    calls = []
    job = {"id": "x", "long_minutes": 8, "shorts_first": True, "stage": "narrate", "log": [], "plan": {}}
    monkeypatch.setattr(jobs, "work_dir", lambda j: tmp_path)
    monkeypatch.setattr(jobs, "stage_shorts", lambda j, d: (calls.append("shorts"), jobs._set(j, "shorts", "x")))
    monkeypatch.setattr(jobs, "stage_publish", lambda j, d, shorts_only=False: calls.append(("publish", shorts_only)))
    monkeypatch.setattr(jobs, "save", lambda *a, **k: None)

    class Stop(Exception):
        pass

    def need(*a):
        raise Stop()
    monkeypatch.setattr(jobs, "_need", need)
    try:
        jobs.stage_narrate(job, 0)
    except Stop:
        pass
    assert calls == ["shorts", ("publish", True)]
    assert job["stage"] == "narrate" and job["shorts_first"] == "done"


def test_voxcpm_for_new_arabic_jobs_voicetut_jobs_keep_voicetut(monkeypatch, tmp_path):
    from storyforge import jobs
    monkeypatch.setattr(jobs, "work_dir", lambda j: tmp_path)
    for engine, want in ((None, "voxcpm"), ("voxcpm", "voxcpm"), ("voicetut", "voicetut")):
        job = {"id": "x", "channel": "money-mechanics", "language": "ar", "tts_engine": engine}
        story = {"voice": "ar-VoiceTut-Mohammed", "edge_only": True}
        jobs._voice_engine(job, story, 0)
        assert story["engine"] == want, engine


def test_voxcpm_reference_clip_exists():
    from storyforge import tts
    wav, txt = tts.voxcpm_ref("Mohammed")
    assert wav.endswith("mohammed.wav") and txt


def test_plan_patch_texts_accepts_paths_ending_in_text():
    from storyforge import jobs
    job = {"id": "x", "log": [], "plan": {"chapters": [{"scenes": [{"text": "old", "visual": "v"}]}], "shorts": []}}
    jobs.apply_plan_patch(job, {"texts": {"/chapters/0/scenes/0/text": "new", "/chapters/0/scenes/0": "newer"}})
    assert job["plan"]["chapters"][0]["scenes"][0]["text"] == "newer"
    jobs.apply_plan_patch(job, {"texts": {"/chapters/0/scenes/0/text": "fixed"}})
    assert job["plan"]["chapters"][0]["scenes"][0]["text"] == "fixed"
