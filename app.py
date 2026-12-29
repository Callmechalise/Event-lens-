import csv
import io
import json
import logging
import os
import secrets
import shutil
import sqlite3
import threading
import webbrowser
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime
from pathlib import Path
from uuid import UUID

import httpx2
import uvicorn
from fastapi import APIRouter, Depends, FastAPI, Form, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, Field
from pydub import AudioSegment

from report import ReportError, answer_question, is_real_quote, make_report

ROOT = Path(__file__).parent
DATA = ROOT / "data"
HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
log = logging.getLogger("uvicorn.error")
wake = threading.Event()
report_lock = threading.Lock()


def load_settings(path):
    # utf-8-sig: Notepad may add a BOM when an organiser edits the file.
    settings = json.loads(path.read_text(encoding="utf-8-sig"))
    settings["activities"] = ["The fest overall", *settings["activities"]]
    return settings


def load_env(path):
    """Read NAME=value lines. A variable that is already set in the environment wins."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        name, _, value = line.partition("=")
        value = value.strip().strip("\"'")
        if value and not name.lstrip().startswith("#"):
            os.environ.setdefault(name.strip(), value)


SETTINGS = load_settings(ROOT / "settings.json")
load_env(ROOT / ".env")
PASSWORD = os.environ.get("ORGANISER_PASSWORD", "")


@contextmanager
def db():
    con = sqlite3.connect(DATA / "reviews.db")
    con.row_factory = sqlite3.Row
    try:
        with con:
            yield con
    finally:
        con.close()


def init_storage():
    (DATA / "audio").mkdir(parents=True, exist_ok=True)
    with db() as con:
        # AUTOINCREMENT: saved reports cite review IDs, so a deleted ID must not be reused.
        con.execute("""
            CREATE TABLE IF NOT EXISTS reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                activity TEXT NOT NULL,
                rating INTEGER,
                name TEXT,
                created_at TEXT NOT NULL,
                audio_file TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL DEFAULT 'pending',
                text TEXT
            )""")
        con.execute("""
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY,
                created_at TEXT NOT NULL,
                used INTEGER NOT NULL,
                left_out INTEGER NOT NULL,
                content TEXT NOT NULL
            )""")


def elevenlabs_key():
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        raise RuntimeError("No ElevenLabs API key is set. Add ELEVENLABS_API_KEY to the .env file, then restart the app.")
    return key


def prepare_audio(path):
    """Return a small, evenly loud copy for speech to text, or None if it is silent. The saved file stays as it is."""
    sound = AudioSegment.from_file(path).set_channels(1).set_frame_rate(16000)
    # shortcut: -45 dBFS is a guess, check it with the real microphone
    if sound.max_dBFS < -45:
        return None
    # At most 20 dB louder, so that background noise does not become as loud as speech.
    return sound.apply_gain(min(20, -1 - sound.max_dBFS)).export(io.BytesIO(), format="flac")


def transcribe(path):
    """Return the text and the review's new status. Only the audio and the activity names leave the laptop."""
    # ElevenLabs refuses the whole request if one hint breaks its limits.
    hints = [a for a in SETTINGS["activities"] if len(a) <= 50 and len(a.split()) <= 5 and not set(a) & set("<>{}[]\\")]
    audio = prepare_audio(path)
    if not audio:
        return "", "silent"
    with audio:
        reply = httpx2.post(
            "https://api.elevenlabs.io/v1/speech-to-text",
            headers={"xi-api-key": elevenlabs_key()},
            data={"model_id": "scribe_v3", "language_code": "en", "tag_audio_events": "false", "keyterms": hints},
            files={"file": ("review.flac", audio)},
            timeout=120,
        )
    if reply.is_error:
        log.error("ElevenLabs returned %s: %s", reply.status_code, reply.text[:500])
    if reply.status_code in (400, 422):
        raise ValueError("ElevenLabs could not read this recording")
    reply.raise_for_status()
    result = reply.json()
    text = result["text"].strip()
    scores = [word["logprob"] for word in result["words"] if word["type"] == "word"]
    if not text or not scores:
        return "", "silent"
    # shortcut: -0.8 is a guess, check it with the noisy hall recordings
    return text, "unclear" if sum(scores) / len(scores) < -0.8 else "done"


def transcribe_pending(stop):
    last = 0
    while not stop.is_set():
        with db() as con:
            row = con.execute(
                "SELECT id, audio_file FROM reviews WHERE status = 'pending' AND id > ? ORDER BY id", (last,)
            ).fetchone()
        if not row:
            return
        try:
            text, status = transcribe(DATA / "audio" / row["audio_file"])
        except httpx2.HTTPError as e:
            server_error = isinstance(e, httpx2.HTTPStatusError) and e.response.is_server_error
            if not server_error and not isinstance(e, httpx2.ReadTimeout):
                raise  # No internet, key or credit: every review would fail the same way, so all stay pending.
            log.error("Review %s stays pending: %s", row["id"], e)
            last = row["id"]  # Maybe only this recording: go on, and try it again in the next round.
            continue
        except Exception:
            log.exception("Could not transcribe review %s", row["id"])
            text, status = None, "failed"
        with db() as con:
            # Still pending? An organiser may have typed the text in the meantime.
            con.execute(
                "UPDATE reviews SET text = ?, status = ? WHERE id = ? AND status = 'pending'",
                (text, status, row["id"]),
            )


def transcription_worker(stop):
    while not stop.is_set():
        wake.clear()
        try:
            # Check first: a missing key or program must leave reviews pending, not failed.
            elevenlabs_key()
            if not HAS_FFMPEG:
                raise RuntimeError("ffmpeg is not installed. See the setup steps in README.md, then restart the app.")
            transcribe_pending(stop)
        except Exception:
            log.exception("Transcription stopped. Trying again in a minute.")
        wake.wait(60)


@asynccontextmanager
async def lifespan(app):
    init_storage()
    stop = threading.Event()
    worker = threading.Thread(target=transcription_worker, args=(stop,), daemon=True)
    worker.start()
    yield
    stop.set()
    wake.set()
    worker.join(5)  # An unfinished review stays pending and is redone at the next start.


app = FastAPI(lifespan=lifespan)


def require_password(login: HTTPBasicCredentials | None = Depends(HTTPBasic(auto_error=False))):
    if PASSWORD and not (login and secrets.compare_digest(login.password.encode(), PASSWORD.encode())):
        raise HTTPException(401, "Password needed", {"WWW-Authenticate": 'Basic realm="Organiser"'})


# Everything except the booth goes on this router, so the password covers it.
private = APIRouter(dependencies=[Depends(require_password)])


@app.get("/")
def booth():
    return FileResponse(ROOT / "static" / "booth.html")


@app.get("/api/settings")
def get_settings():
    return SETTINGS


@app.post("/api/reviews", status_code=201)
def add_review(
    key: UUID = Form(),
    activity: str = Form(),
    audio: UploadFile = Form(),
    rating: int | None = Form(None, ge=1, le=5),
    name: str = Form("", max_length=80),
):
    if activity not in SETTINGS["activities"]:
        raise HTTPException(422, "Unknown activity")
    content = audio.file.read()
    if not content:
        raise HTTPException(422, "Empty recording")
    audio_file = f"{key}.webm"
    with open(DATA / "audio" / audio_file, "wb") as f:
        f.write(content)
        f.flush()
        os.fsync(f.fileno())
    with db() as con:
        # The booth resends with the same key if the reply was lost, so a repeat is not a new review.
        con.execute(
            "INSERT INTO reviews (activity, rating, name, created_at, audio_file) VALUES (?, ?, ?, ?, ?)"
            " ON CONFLICT (audio_file) DO NOTHING",
            (activity, rating, name.strip() or None, datetime.now().isoformat(timespec="seconds"), audio_file),
        )
    wake.set()
    return {"saved": True}


class Correction(BaseModel):
    text: str


def find_review(con, review_id):
    row = con.execute("SELECT * FROM reviews WHERE id = ?", (review_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Review not found")
    return row


@private.get("/organiser")
def organiser():
    return FileResponse(ROOT / "static" / "organiser.html")


@private.get("/api/reviews")
def list_reviews():
    with db() as con:
        return [dict(row) for row in con.execute("SELECT * FROM reviews ORDER BY id DESC")]


@private.get("/api/stats")
def get_stats():
    with db() as con:
        total, average = con.execute("SELECT count(*), avg(rating) FROM reviews").fetchone()
        days = con.execute("SELECT substr(created_at, 1, 10) AS date, count(*) AS count FROM reviews GROUP BY 1")
        return {"total": total, "average_rating": average, "days": [dict(day) for day in days]}


def csv_safe(value):
    # Excel runs cells that start like this as formulas, and visitors control this text.
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


@private.get("/api/reviews.csv")
def download_csv():
    columns = ["id", "activity", "rating", "name", "created_at", "status", "text"]
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    writer.writerow(columns)
    with db() as con:
        for row in con.execute("SELECT * FROM reviews ORDER BY id"):
            writer.writerow([csv_safe(row[column]) for column in columns])
    # utf-8-sig: without the BOM, Excel garbles accented letters.
    return Response(
        out.getvalue().encode("utf-8-sig"),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="reviews.csv"'},
    )


@private.get("/api/reviews/{review_id}/audio")
def get_audio(review_id: int):
    with db() as con:
        path = DATA / "audio" / find_review(con, review_id)["audio_file"]
    if not path.exists():
        raise HTTPException(404, "Audio file is missing")
    return FileResponse(path, media_type="audio/webm")


@private.put("/api/reviews/{review_id}")
def correct_review(review_id: int, correction: Correction):
    text = correction.text.strip()
    if not text:
        raise HTTPException(422, "Text is empty")
    with db() as con:
        find_review(con, review_id)
        con.execute("UPDATE reviews SET text = ?, status = 'done' WHERE id = ?", (text, review_id))
    return {"saved": True}


@private.post("/api/reviews/{review_id}/retry")
def retry_review(review_id: int):
    with db() as con:
        find_review(con, review_id)
        con.execute("UPDATE reviews SET status = 'pending' WHERE id = ? AND status = 'failed'", (review_id,))
    wake.set()
    return {"queued": True}


@private.delete("/api/reviews/{review_id}")
def delete_review(review_id: int):
    with db() as con:
        row = find_review(con, review_id)
        try:
            # Audio first: if Windows has the file locked, the review stays listed and can be deleted again.
            (DATA / "audio" / row["audio_file"]).unlink(missing_ok=True)
        except PermissionError:
            raise HTTPException(409, "The recording is in use. Try again in a moment.")
        con.execute("DELETE FROM reviews WHERE id = ?", (review_id,))
    return {"deleted": True}


@private.get("/report")
def report_page():
    return FileResponse(ROOT / "static" / "report.html")


def usable_reviews(con):
    rows = con.execute("SELECT * FROM reviews WHERE status = 'done' AND text != '' ORDER BY id").fetchall()
    if not rows:
        raise HTTPException(409, "There are no reviews with text yet.")
    return rows


def cited_reviews(con, points):
    # Read live, so a review deleted later also disappears from the report.
    cited = {i for point in points for i in point["review_ids"]}
    reviews = con.execute("SELECT id, activity, created_at, text FROM reviews ORDER BY id")
    return [dict(r) for r in reviews if r["id"] in cited]


@app.exception_handler(ReportError)
def report_failed(request, error):
    log.error("AI request failed: %s", error)
    return JSONResponse({"detail": str(error)}, 502)


@private.get("/api/report")
def latest_report():
    with db() as con:
        row = con.execute("SELECT * FROM reports ORDER BY id DESC LIMIT 1").fetchone()
        if not row:
            return None
        content = json.loads(row["content"])
        # Checked against the current text, so quotes from deleted or corrected reviews go too.
        texts = {r["id"]: r["text"] or "" for r in con.execute("SELECT id, text FROM reviews")}
        content["quotes"] = [q for q in content["quotes"] if is_real_quote(q["quote"], texts.get(q["review_id"], ""))]
        sections = ("overall", "went_well", "to_improve", "suggestions", "day_changes")
        points = [point for section in sections for point in content[section]]
        points += [a["summary"] for a in content["activities"] if a["summary"]]
        points += [{"review_ids": [q["review_id"]]} for q in content["quotes"]]
        return dict(row) | {"content": content, "reviews": cited_reviews(con, points)}


@private.post("/api/report", status_code=201)
def create_report():
    if not report_lock.acquire(blocking=False):
        raise HTTPException(409, "A report is already being made.")
    try:
        with db() as con:
            reviews = usable_reviews(con)
            total = con.execute("SELECT count(*) FROM reviews").fetchone()[0]
        content = make_report(SETTINGS, reviews)
        with db() as con:
            con.execute(
                "INSERT INTO reports (created_at, used, left_out, content) VALUES (?, ?, ?, ?)",
                (
                    datetime.now().isoformat(timespec="seconds"),
                    len(reviews),
                    total - len(reviews),
                    json.dumps(content),
                ),
            )
    finally:
        report_lock.release()
    return {"saved": True}


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=500)


@private.post("/api/ask")
def ask_question(body: Question):
    with db() as con:
        reviews = usable_reviews(con)
    points = answer_question(SETTINGS, reviews, body.question)
    with db() as con:
        return {"points": points, "reviews": cited_reviews(con, points)}


app.include_router(private)

if __name__ == "__main__":
    threading.Timer(1, webbrowser.open, ["http://localhost:8000"]).start()
    uvicorn.run(app, host="127.0.0.1", port=8000)
