import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import make
import upload

SCRIPT = str(next((Path(__file__).parent / "scripts").glob("*.json")))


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

    def test_posts_only_to_youtube(self):
        self.assertEqual([p["channelId"] for p in self.run_upload()], ["yt"])

    def test_does_not_post_twice(self):
        title = make.load(SCRIPT)["title"]
        self.assertEqual(self.run_upload([{"text": title + "\n\n본문", "status": "scheduled"}]), [])

    def test_failure_is_reported(self):
        with self.assertRaises(SystemExit):
            self.run_upload(broken="yt")

    def test_only_makes_drafts(self):
        for payload in self.run_upload():
            self.assertIs(payload["saveToDraft"], True)
            self.assertNotEqual(payload["mode"], "shareNow")
            self.assertNotIn("dueAt", payload)

    def run_publish(self, *statuses, note="바로 공개", by_hand=False):
        title, edits = make.load(SCRIPT)["title"], []
        posts = {c: [{"id": f"{c}{i}", "text": title + "\n\n본문", "status": st, "externalLink": "https://example.com"}
                     for i, st in enumerate(statuses)] for c in ("yt", "ig")}

        def fake(*args, payload=None):
            if args[0] == "account":
                return {"organizations": [{"id": "org"}]}
            if args[:2] == ("channels", "list"):
                return {"items": [{"id": "yt", "service": "youtube"}, {"id": "ig", "service": "instagram"}]}
            if args[:2] == ("posts", "list") and payload["filter"]["status"] == ["sent"]:
                text = make.load(SCRIPT)["description"]
                return {"items": [{"text": text, "via": "network" if by_hand else "buffer"}]}
            if args[:2] == ("posts", "list"):
                return {"items": posts[payload["filter"]["channelIds"][0]]}
            if args[:2] == ("assets", "upload"):
                return [{"id": "asset"}]
            if args[:2] == ("posts", "create"):
                edits.append(payload)
                posts[payload["channelId"]].append({"id": "new", "text": payload["text"], "status": "scheduled" if "dueAt" in payload else "sent",
                                                    "externalLink": "https://example.com"})
                return {"id": "new"}
            if args[:2] == ("posts", "edit"):
                edits.append(payload)
                next(p for ps in posts.values() for p in ps if p["id"] == payload["id"])["status"] = "draft" if payload["saveToDraft"] else "scheduled" if "dueAt" in payload else "sent"
                return {"id": payload["id"]}
            self.assertEqual(args[0], "config")

        with tempfile.TemporaryDirectory() as home, mock.patch.object(upload, "HERE", Path(home)), \
                mock.patch.object(upload, "buffer", fake), mock.patch.object(upload.time, "sleep"):
            (Path(home) / "publish").mkdir()
            (Path(home) / "publish" / Path(SCRIPT).stem).write_text(note, encoding="utf-8")
            try:
                upload.publish(SCRIPT)
            except SystemExit:
                return "멈춤", edits
        return "게시", edits

    def test_publishes_the_existing_draft_once(self):
        result, edits = self.run_publish("draft")
        self.assertEqual((result, [(e["id"], e["mode"]) for e in edits]), ("게시", [("yt0", "shareNow")]))
        self.assertEqual(self.run_publish("sent"), ("게시", []))
        self.assertEqual(len(self.run_publish("error")[1]), 1)

    def test_schedules_when_a_time_is_given(self):
        result, (edit,) = self.run_publish("draft", note="2099-01-01T19:00:00+09:00")
        self.assertEqual((result, edit["mode"], edit["dueAt"]), ("게시", "customScheduled", "2099-01-01T19:00:00+09:00"))
        self.assertEqual(self.run_publish("draft", note="2020-01-01T19:00:00+09:00"), ("멈춤", []))

    def test_puts_a_scheduled_post_back_to_draft(self):
        result, (edit,) = self.run_publish("scheduled", note="초안으로 되돌리기")
        self.assertEqual((result, edit), ("게시", {"id": "yt0", "saveToDraft": True}))
        self.assertEqual(self.run_publish("sent", note="초안으로 되돌리기"), ("게시", []))

    def test_does_not_repeat_a_video_uploaded_by_hand(self):
        self.assertEqual(self.run_publish("draft", by_hand=True), ("멈춤", []))

    def test_creates_the_post_when_the_draft_was_deleted(self):
        result, edits = self.run_publish()
        self.assertEqual((result, [e["channelId"] for e in edits]), ("게시", ["yt"]))

    def test_does_not_publish_when_unsure_which(self):
        self.assertEqual(self.run_publish("draft", "draft"), ("멈춤", []))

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
