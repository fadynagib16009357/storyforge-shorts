"""Owner 2026-12-22: delete_videos request removes our own long videos only, and keeps the job's record."""
from storyforge import jobs, youtube


class _Del:
    def __init__(self, calls):
        self.calls = calls

    def videos(self):
        return self

    def delete(self, id):
        self.calls.append(id)
        return self

    def execute(self):
        return None


def test_delete_only_own_long_videos(monkeypatch):
    calls = []
    monkeypatch.setattr(youtube, "client", lambda creds=None: _Del(calls))
    job = jobs.create({"channel": "body-decoded", "topic": "Overtraining", "long_minutes": 4, "shorts": 1})
    job["youtube"] = {"long": {"video_id": "ayChyOVj2f0", "privacy": "public"},
                      "shorts": [{"n": 1, "video_id": "HwmLxTHl5Pk", "privacy": "public"}]}
    jobs.save(job)
    jobs.write_request("delete_videos", {"channel": "body-decoded", "ids": ["ayChyOVj2f0", "HwmLxTHl5Pk", "bad id"]})
    out = " ".join(jobs.process_requests())
    assert calls == ["ayChyOVj2f0"]  # the Short and the malformed id are never deleted
    assert "HwmLxTHl5Pk: not a long video" in out
    j = jobs.load(job["id"])
    assert j["youtube"]["long"]["deleted"] and j["youtube"]["long"]["privacy"] == "deleted"
    assert j["youtube"]["shorts"][0]["privacy"] == "public"
    assert "ayChyOVj2f0" in j["replaced_uploads"]
