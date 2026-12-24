"""Owner 2026-12-17: Money Mechanics became History Decoded (disasters, mysteries, turning points)."""
from storyforge import channels, discover, jobs, lang, planner, profiles, state


def test_channel_is_history_only():
    c = channels.get("money-mechanics")
    assert c["name"] == "قهوة الحكاوي" and c["default_profile"] == "arab_history"  # owner 2026-12-23: Arabic
    assert c["profiles"] == ["arab_history", "history_docs"] and c["language"] == "ar"
    assert c["secret_suffix"] == "_MM" and c["state_suffix"] == "_money-mechanics"  # nothing set up breaks
    assert c["edge_only"] and c["schedule"]["shorts_per_long"] <= c["schedule"]["shorts_per_day"]
    # Bible Chronicles' own "history" profile still goes to Bible Chronicles
    assert jobs.clean_options({"topic": "Rome", "profile": "history"})["channel"] == "bible-chronicles"


def test_history_profile_is_advertiser_friendly():
    p = profiles.get("history_docs")
    assert p["category_id"] == "27" and p["charts"] and p["quick_shorts"] and p["playlists"]
    assert "gore" in p["rules"] and "last 30 years" in p["rules"] and "Subscribe for more history." in p["rules"]
    assert len(p["formats"]) >= 4


def test_formats_rotate(monkeypatch):
    seen = []
    done = []
    for i in range(6):
        monkeypatch.setattr(jobs, "all_jobs", lambda: list(done))
        f = planner.pick_format({"id": f"j{i}", "channel": "money-mechanics", "profile": "history_docs", "topic": "x"})
        seen.append(f)
        done.append({"id": f"j{i}", "channel": "money-mechanics", "plan": {"format": f}})
    n = len(profiles.get("history_docs")["formats"])
    assert len(set(seen[:n])) == n  # every format once before any repeats
    assert seen[n] == seen[0]
    assert planner.pick_format({"id": "b", "channel": "body-decoded", "profile": "fitness", "topic": "x"}) is None


def test_topic_learning_ignores_business_videos():
    state.save("analytics_money-mechanics", {"videos": [
        {"title": "The Pack-In Gamble That Beat Nintendo", "published": "2026-12-15T01:00:00Z", "views": 276},
        {"title": "Why the Titanic Really Sank", "published": "2026-12-18T01:00:00Z", "views": 40},
        {"title": "سقوط غرناطة", "published": "2026-12-24T01:00:00Z", "views": 40}]})
    assert discover.best_kinds("money-mechanics") == ["سقوط غرناطة"]  # owner 2026-12-23: Arabic since then
    assert discover.BRIEFS["money-mechanics"][2] is discover.ARAB_HISTORY_SEEDS


def test_descriptions_say_ai_reconstructions():
    job = {"profile": "history_docs", "language": "en-US",
           "plan": {"yt": {"description_intro": "Intro.", "hashtags": ["#history"]}, "sources": []}}
    assert "not historical photos" in jobs.long_description(job)
    sh = {"yt": {"hook_line": "Hook.", "hashtags": ["#Shorts"]}}
    assert "not historical photos" in jobs.short_description(job, sh, None)
    assert lang.s("ar", "about_history_docs")


class _Exec:
    def __init__(self, v):
        self.v = v

    def execute(self):
        return self.v


class _FakeYT:
    def __init__(self, cid):
        self.cid, self.updates, self.pl_updates, self.title = cid, [], [], "Money Mechanics"

    def channels(self):
        yt = self

        class C:
            def list(self, **k):
                return _Exec({"items": [{"id": yt.cid, "snippet": {"title": yt.title},
                                         "brandingSettings": {"channel": {"description": "old"}}}]})

            def update(self, part, body):
                yt.updates.append(body)
                yt.title = body["brandingSettings"]["channel"].get("title", yt.title)
                return _Exec({})
        return C()

    def channelBanners(self):
        class B:
            def insert(self, media_body):
                return _Exec({"url": "https://banner/x"})
        return B()

    def playlists(self):
        yt = self

        class P:
            def list(self, **k):
                return _Exec({"items": [
                    {"id": "P1", "snippet": {"title": "Company Origins"}, "status": {"privacyStatus": "public"}},
                    {"id": "P2", "snippet": {"title": "History's Mysteries"}, "status": {"privacyStatus": "public"}}]})

            def update(self, part, body):
                yt.pl_updates.append(body)
                return _Exec({})
        return P()


def test_branding_request(monkeypatch):
    from storyforge import youtube
    fake = _FakeYT("UCqzlj0m_r7MSnxF4XdxbqmQ")
    monkeypatch.setattr(youtube, "client", lambda creds=None: fake)
    jobs.write_request("branding", {"channel": "money-mechanics"})
    out = jobs.process_requests()
    assert "description and keywords updated" in out[0] and "banner uploaded" in out[0]
    bs = fake.updates[-1]["brandingSettings"]
    assert bs["channel"]["description"].startswith("قهوة الحكاوي") and "تاريخ العرب" in bs["channel"]["keywords"]
    assert bs["image"]["bannerExternalUrl"] == "https://banner/x"
    assert "name is now 'قهوة الحكاوي'" in out[0]
    assert [b["id"] for b in fake.pl_updates] == ["P1"] and fake.pl_updates[0]["status"]["privacyStatus"] == "private"
    wrong = _FakeYT("UCother")
    monkeypatch.setattr(youtube, "client", lambda creds=None: wrong)
    from storyforge import branding
    assert "different channel" in branding.apply("money-mechanics") and not wrong.updates


def test_arab_history_is_arabic_and_never_depicts_the_prophet():
    o = jobs.clean_options({"channel": "money-mechanics", "topic": "غزوة بدر"})
    assert (o["profile"], o["language"]) == ("arab_history", "ar") and o["voice"] == "ar-VoiceTut-Mohammed"
    r = profiles.get("arab_history")["rules"]
    assert "NEVER depict the Prophet" in r and "ﷺ" in r
    p = profiles.get("arab_history")
    assert "صلّوا على النبي" in p["open_line"] and "اشتراك" in p["close_line"] and "فصحى" in p["ar_rule"] and p["dialect"] == "msa"  # owner 2026-12-24: فصحى
