import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import make
import upload

SCRIPT = str(next((Path(__file__).parent / "scripts").glob("*.json")))
MORNING = datetime(2026, 12, 28, 0, 0, tzinfo=timezone.utc)  # 한국 시간 오전 9시


class UploadTest(unittest.TestCase):
    def run_upload(self, recent=(), broken=None):
        created = []

        def fake(*args, payload=None):
            if args[0] == "account":
                return {"organizations": [{"id": "org"}]}
            if args[:2] == ("channels", "list"):
                return {"items": [{"id": "yt", "service": "youtube"}, {"id": "ig", "service": "instagram"}]}
            if args[:2] == ("posts", "list"):
                return {"items": list(recent)}
            if args[:2] == ("assets", "upload"):
                return [{"id": "asset"}]
            if args[:2] == ("posts", "create"):
                if payload["channelId"] == broken:
                    raise RuntimeError("거절됨")
                created.append(payload)
                return {"id": "post"}
            return {}

        with mock.patch.object(upload, "buffer", fake):
            upload.main(SCRIPT)
        return created

    def test_posts_to_both_channels(self):
        self.assertEqual([p["channelId"] for p in self.run_upload()], ["yt", "ig"])

    def test_does_not_post_twice(self):
        title = make.load(SCRIPT)["title"]
        self.assertEqual(self.run_upload([{"text": title + "\n\n본문", "status": "scheduled"}]), [])

    def test_one_failed_channel_does_not_stop_the_other(self):
        with self.assertRaises(SystemExit):
            self.run_upload(broken="yt")

    def test_schedules_for_evening_or_posts_now(self):
        script = make.load(SCRIPT)
        self.assertEqual(upload.post_payload("youtube", "yt", script, "a", MORNING)["dueAt"], "2026-12-28T18:00:00+09:00")
        self.assertEqual(upload.post_payload("youtube", "yt", script, "a", MORNING + timedelta(hours=10))["mode"], "shareNow")

    def test_rejects_numbers_missing_from_the_post(self):
        script = json.loads(Path(SCRIPT).read_text(encoding="utf-8"))
        script["scenes"][0]["value"] = "99,999원"
        with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8") as f:
            json.dump(script, f)
            f.flush()
            with self.assertRaisesRegex(SystemExit, "99999"):
                make.load(f.name)


if __name__ == "__main__":
    unittest.main()
