import csv
import json
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx2
from fastapi.testclient import TestClient
from pydub import AudioSegment
from pydub.generators import Sine

import app

REAL_TRANSCRIBE = app.transcribe


class AppTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        old = app.DATA
        self.addCleanup(setattr, app, "DATA", old)
        app.DATA = Path(tmp.name)
        self.enterContext(patch.object(app, "PASSWORD", ""))
        self.enterContext(patch.dict(os.environ, {"ELEVENLABS_API_KEY": "test"}))
        self.transcribe = self.enterContext(patch.object(app, "transcribe", return_value=("hello", "done")))
        self.client = self.enterContext(TestClient(app.app, raise_server_exceptions=False))

    def send(self, key=None, activity="The fest overall", audio=b"sound", **extra):
        return self.client.post(
            "/api/reviews",
            data={"key": str(key or uuid4()), "activity": activity, **extra},
            files={"audio": ("review.webm", audio)},
        )

    def rows(self):
        with app.db() as con:
            return con.execute("SELECT * FROM reviews").fetchall()

    def wait_for(self, *statuses):
        end = time.monotonic() + 5
        while (found := tuple(row["status"] for row in self.rows())) != statuses:
            self.assertLess(time.monotonic(), end, found)
            time.sleep(0.01)

    def test_review_survives_reopening(self):
        self.assertEqual(self.send().status_code, 201)
        app.init_storage()
        [row] = self.rows()
        self.assertEqual(row["activity"], "The fest overall")
        self.assertEqual((app.DATA / "audio" / row["audio_file"]).read_bytes(), b"sound")

    def test_failed_save_reports_error_and_retry_saves_once(self):
        key = uuid4()
        audio = app.DATA / "audio"
        audio.rmdir()
        self.assertEqual(self.send(key).status_code, 500)
        self.assertEqual(self.rows(), [])
        audio.mkdir()
        self.assertEqual(self.send(key).status_code, 201)
        self.assertEqual(self.send(key).status_code, 201)
        self.assertEqual(len(self.rows()), 1)

    def test_bad_input_is_refused(self):
        self.assertEqual(self.send(activity="Nope").status_code, 422)
        self.assertEqual(self.send(audio=b"").status_code, 422)
        self.assertEqual(self.send(key="../../evil").status_code, 422)
        self.assertEqual(self.rows(), [])

    def test_settings_file_controls_activities(self):
        path = app.DATA / "settings.json"
        path.write_text(json.dumps({"event_name": "X", "activities": ["Chess"], "max_seconds": 5}), "utf-8-sig")
        self.assertEqual(app.load_settings(path)["activities"], ["The fest overall", "Chess"])

    def test_one_bad_file_does_not_stop_the_queue(self):
        self.transcribe.side_effect = [ValueError("bad audio"), ("fine", "done")]
        with self.assertLogs("uvicorn.error"):
            self.send()
            self.send()
            self.wait_for("failed", "done")
        self.transcribe.side_effect = None
        self.client.post("/api/reviews/1/retry")
        self.wait_for("done", "done")

    def test_stop_during_transcription_resumes_at_next_start(self):
        self.transcribe.side_effect = SystemExit  # Ends the worker thread mid-review, like a crash.
        self.send()
        self.send()
        self.wait_for("pending", "pending")
        self.transcribe.side_effect = None
        with TestClient(app.app):
            self.wait_for("done", "done")
        self.assertEqual([row["text"] for row in self.rows()], ["hello", "hello"])

    def test_missing_key_leaves_reviews_pending(self):
        del os.environ["ELEVENLABS_API_KEY"]
        with self.assertLogs("uvicorn.error") as logs:
            self.send()
            end = time.monotonic() + 5
            while not logs.output:
                self.assertLess(time.monotonic(), end)
                time.sleep(0.01)
        self.wait_for("pending")
        self.transcribe.assert_not_called()

    def test_correction_is_not_overwritten_by_transcription(self):
        def correct_meanwhile(path):
            self.assertEqual(self.client.put("/api/reviews/1", json={"text": " typed "}).status_code, 200)
            return "heard", "done"

        self.transcribe.side_effect = correct_meanwhile
        self.send()
        self.wait_for("done")
        self.send()
        self.wait_for("done", "done")
        self.assertEqual(self.rows()[0]["text"], "typed")
        self.assertEqual(self.client.put("/api/reviews/1", json={"text": " "}).status_code, 422)

    def test_delete_removes_row_and_audio(self):
        self.send()
        self.wait_for("done")
        self.assertEqual(self.client.get("/api/reviews/1/audio").content, b"sound")
        self.assertEqual(self.client.delete("/api/reviews/1").status_code, 200)
        self.assertEqual(self.client.get("/api/reviews").json(), [])
        self.assertEqual(list((app.DATA / "audio").iterdir()), [])
        self.assertEqual(self.client.delete("/api/reviews/1").status_code, 404)

    def test_service_problems_leave_reviews_pending(self):
        request = httpx2.Request("POST", "http://x")

        def refused(status):
            return httpx2.HTTPStatusError("no", request=request, response=httpx2.Response(status, request=request))

        with app.db() as con:
            for name in "ab":
                con.execute("INSERT INTO reviews (activity, created_at, audio_file) VALUES ('A', '', ?)", (name,))
        stop = threading.Event()
        for error in (httpx2.ConnectError("offline"), refused(401), refused(402), refused(429)):
            self.transcribe.side_effect = error
            with self.subTest(error), self.assertRaises(httpx2.HTTPError):
                app.transcribe_pending(stop)
            self.wait_for("pending", "pending")
        # One recording that breaks the service must not hold up the next one.
        self.transcribe.side_effect = [refused(500), ("fine", "done")]
        with self.assertLogs("uvicorn.error"):
            app.transcribe_pending(stop)
        self.wait_for("pending", "done")

    def test_report_is_saved_and_a_failure_keeps_the_old_one(self):
        self.assertEqual(self.client.post("/api/report").status_code, 409)
        self.send()
        self.send()
        self.wait_for("done", "done")
        self.client.put("/api/reviews/1", json={"text": "fixed"})
        sections = ["went_well", "to_improve", "suggestions", "day_changes", "activities"]
        good = {"review_id": 1, "quote": "fixed"}
        content = {"overall": [{"text": "Good", "review_ids": [1, 2]}], **dict.fromkeys(sections, [])}
        content["quotes"] = [good, {"review_id": 1, "quote": "changed"}, {"review_id": 2, "quote": "hello"}]
        with patch.object(app, "make_report", return_value=content):
            self.assertEqual(self.client.post("/api/report").status_code, 201)
        with (
            patch.object(app, "make_report", side_effect=app.ReportError("no internet")),
            self.assertLogs("uvicorn.error"),
        ):
            reply = self.client.post("/api/report")
        self.assertEqual((reply.status_code, reply.json()["detail"]), (502, "no internet"))
        self.client.delete("/api/reviews/2")
        saved = self.client.get("/api/report").json()
        self.assertEqual((saved["used"], saved["left_out"]), (2, 0))
        self.assertEqual(saved["content"], content | {"quotes": [good]})
        self.assertEqual([(r["id"], r["text"]) for r in saved["reviews"]], [(1, "fixed")])

    def test_rating_and_name_are_optional(self):
        self.assertEqual(self.send(rating="", name=" ").status_code, 201)
        self.assertEqual(self.send(rating="4", name="Asha").status_code, 201)
        self.assertEqual(self.send(rating="6").status_code, 422)
        self.assertEqual([(r["rating"], r["name"]) for r in self.rows()], [(None, None), (4, "Asha")])

    def test_silent_recording_is_kept_but_left_out_of_report(self):
        self.transcribe.return_value = ("", "silent")
        self.send()
        self.wait_for("silent")
        self.assertEqual(self.client.get("/api/reviews/1/audio").status_code, 200)
        self.assertEqual(self.client.post("/api/report").status_code, 409)

    def test_unclear_review_joins_the_report_only_after_a_person_saves_it(self):
        self.transcribe.return_value = ("Thank you for watching!", "unclear")
        self.send()
        self.wait_for("unclear")
        self.assertEqual(self.client.post("/api/report").status_code, 409)
        self.client.put("/api/reviews/1", json={"text": "Thank you for watching!"})
        self.wait_for("done")

    def test_transcribe(self):
        path = app.DATA / "visitor.webm"
        Sine(440).to_audio_segment(500, volume=-30).set_channels(2).export(path, format="webm")
        saved = path.read_bytes()

        def run(reply):
            def handle(request):
                self.request = request
                self.body = request.read()
                return reply

            with httpx2.Client(transport=httpx2.MockTransport(handle)) as client:
                with patch.object(app.httpx2, "post", client.post):
                    return REAL_TRANSCRIBE(path)

        def heard(text, *scores):
            words = [{"type": "word", "logprob": s} for s in scores] + [{"type": "spacing", "logprob": -9}]
            return httpx2.Response(200, json={"text": text, "words": words})

        activities = ["Robotics", "Gaming", "x" * 51, "one two three four five six", "a[b"]
        with patch.dict(app.SETTINGS, activities=activities):
            self.assertEqual(run(heard(" Good. ", -0.1, -0.3)), ("Good.", "done"))
        self.assertEqual(self.request.headers["xi-api-key"], "test")
        self.assertEqual(self.body.count(b'name="keyterms"'), 2)
        self.assertIn(b"fLaC", self.body)
        self.assertEqual(path.read_bytes(), saved)
        self.assertNotIn(b"visitor", self.body)
        self.assertEqual(run(heard("Bye", -0.9)), ("Bye", "unclear"))
        self.assertEqual(run(heard("")), ("", "silent"))
        with self.assertLogs("uvicorn.error"):
            for status, error in [(400, ValueError), (422, ValueError), (401, httpx2.HTTPStatusError)]:
                with self.assertRaises(error):
                    run(httpx2.Response(status, json={"detail": "x"}))

    def test_prepare_audio(self):
        def prepared(sound):
            path = app.DATA / "x.webm"
            sound.export(path, format="webm")
            return app.prepare_audio(path)

        for volume, expected in [(-10, -1), (-40, -20)]:  # Quiet sound gets at most 20 dB louder.
            result = AudioSegment.from_file(prepared(Sine(440).to_audio_segment(1000, volume=volume).set_channels(2)))
            self.assertEqual((result.channels, result.frame_rate), (1, 16000))
            self.assertAlmostEqual(result.max_dBFS, expected, delta=1.5)
        self.assertIsNone(prepared(AudioSegment.silent(1000, 48000)))
        with patch.object(app.httpx2, "post") as post:
            self.assertEqual(REAL_TRANSCRIBE(app.DATA / "x.webm"), ("", "silent"))
            post.assert_not_called()

    def test_missing_ffmpeg_leaves_reviews_pending(self):
        with patch.object(app, "HAS_FFMPEG", False), self.assertLogs("uvicorn.error") as logs:
            self.send()
            end = time.monotonic() + 5
            while not logs.output:
                self.assertLess(time.monotonic(), end)
                time.sleep(0.01)
        self.wait_for("pending")
        self.transcribe.assert_not_called()

    def test_stats(self):
        self.assertEqual(self.client.get("/api/stats").json(), {"total": 0, "average_rating": None, "days": []})
        with app.db() as con:
            for i, (day, rating) in enumerate([("13", 5), ("13", None), ("14", 2)]):
                con.execute(
                    "INSERT INTO reviews (activity, rating, created_at, audio_file, status) VALUES ('A', ?, ?, ?, 'done')",
                    (rating, f"2027-01-{day}T23:59:00", str(i)),
                )
        days = [{"date": "2027-01-13", "count": 2}, {"date": "2027-01-14", "count": 1}]
        self.assertEqual(self.client.get("/api/stats").json(), {"total": 3, "average_rating": 3.5, "days": days})

    def test_csv_has_all_reviews_and_no_formulas(self):
        self.transcribe.side_effect = [('=HYPERLINK("x")', "done"), ('said "hi", caf\u00e9\nbye', "done")]
        self.send(name="@SUM(A1)")
        self.send()
        self.wait_for("done", "done")
        text = self.client.get("/api/reviews.csv").content.decode("utf-8-sig")
        first, second = csv.DictReader(text.splitlines(keepends=True))
        self.assertEqual((first["name"], first["text"]), ("'@SUM(A1)", "'=HYPERLINK(\"x\")"))
        self.assertEqual(second["text"], 'said "hi", caf\u00e9\nbye')

    def test_password_covers_everything_but_the_booth(self):
        with patch.object(app, "PASSWORD", "secret"):
            for route in app.private.routes:
                for method in route.methods:
                    path = route.path.replace("{review_id}", "1")
                    with self.subTest(f"{method} {path}"):
                        self.assertEqual(self.client.request(method, path).status_code, 401)
                        self.assertEqual(self.client.request(method, path, auth=("", "wrong")).status_code, 401)
            self.assertEqual(self.client.get("/organiser", auth=("", "secret")).status_code, 200)
            self.assertEqual(self.client.get("/").status_code, 200)
            self.assertEqual(self.client.get("/api/settings").status_code, 200)
            self.assertEqual(self.send().status_code, 201)
        self.assertTrue(app.private.routes)

    def test_env_file(self):
        path = app.DATA / ".env"
        path.write_text("# A=no\nA = one=1 \nB=\"two\"\nC=\nD=file\nnonsense\n", "utf-8-sig")
        with patch.dict(os.environ, {"D": "already set"}, clear=True):
            app.load_env(path)
            self.assertEqual(dict(os.environ), {"A": "one=1", "B": "two", "D": "already set"})


if __name__ == "__main__":
    unittest.main()
