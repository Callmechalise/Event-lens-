# Event Lens

A voice review booth for college events. Visitors speak a short review into a laptop. ElevenLabs turns it into text, and Google Gemini then writes a report on how the event went, with links to the reviews behind every point.

**Status, 29 December 2026:** the booth, the organiser page and the Gemini report work. Speech to text with ElevenLabs is built but has not run successfully yet, because the project's key still lacks the right permission.

It was built for a tech fest on 13 and 14 January 2027. Reviews are in English.

## What you need

- A Windows laptop with a microphone. A handheld microphone works best in a loud hall.
- Python 3.14. Other versions are not tested.
- ffmpeg, which prepares recordings for speech to text.
- Internet. Recording works without it, but speech to text and the report wait until it is back.
- An ElevenLabs API key with credit, for speech to text.
- A Gemini API key, for the AI report and questions.

## Set up, once per laptop

Type the commands in PowerShell.

1. Get the project and open its folder:

   ```powershell
   git clone https://github.com/Callmechalise/Event-lens-.git
   cd Event-lens-
   ```

2. Install ffmpeg, then close PowerShell and open it again in the project folder:

   ```powershell
   winget install Gyan.FFmpeg
   ```

   Create a virtual environment, a private place for this project's packages, and install them into it:

   ```powershell
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   ```

3. Create your private settings file and open it:

   ```powershell
   Copy-Item .env.example .env
   notepad .env
   ```

   - `ELEVENLABS_API_KEY`: a key from https://elevenlabs.io/app/settings/api-keys. Allow **Speech to Text** in the key's permissions. Without that, reviews are saved but not turned into text.
   - `GEMINI_API_KEY`: a key from https://aistudio.google.com/apikey. The booth works without it. Google may use what is sent with a free key to improve its products, so use a paid key for real reviews.
   - `ORGANISER_PASSWORD`: a password for the organiser and report pages. Without one, anyone at the laptop can open them.

   Never share `.env` or upload it. Git ignores it.

4. Open `settings.json` and set the event name, the activities and the longest recording in seconds. "The fest overall" is always added to the activities. Names of up to 5 words and 50 characters also help speech to text recognise them.

Restart the app after you change `.env` or `settings.json`.

## Start and stop

- Start: run `.venv\Scripts\python app.py` in the project folder. The booth opens in the browser. Keep the PowerShell window open.
- Stop: press Ctrl+C in that window.

If the app or the laptop stops, start it again the same way. Sent reviews are kept, and unfinished speech to text continues.

### With Docker instead

Docker Desktop replaces Python and setup step 2. Do the other setup steps first: `.env` must exist.

- Start: run `docker compose up -d --build` in the project folder, then open http://localhost:8000 yourself.
- Stop: `docker compose down`. The reviews stay in the `data` folder.
- After you change `.env` or `settings.json`: `docker compose up -d --force-recreate`.
- Messages, such as a refused key: `docker compose logs`.

Both ways use the same `data` folder, so never run them at the same time. Stop one before you start the other. Days are counted in Nepal time; change `TZ` in `compose.yaml` for another place.

| Page | Address |
|---|---|
| Booth, for visitors | http://localhost:8000 |
| Reviews, for organisers | http://localhost:8000/organiser |
| AI report and questions | http://localhost:8000/report |

If a page asks for a login, leave the user name empty and type the password. The browser remembers it until you close the browser, so open the organiser pages in a private window and close that window when you finish.

## During the event

**Visitors** choose an activity, add a rating or name if they like, press **Start recording**, speak, and press **Stop**. They can listen back, then send, record again or cancel. The page then resets for the next person.

**Organisers** check the reviews page from time to time:

- **Unclear speech:** the computer was not sure of the words and may have invented them. Listen, correct the text and press **Save text**. Until then the review stays out of the report.
- **No speech heard:** nothing to do. It stays out of the report.
- **Speech to text failed:** press **Try speech to text again**, or type the text yourself.
- **Rude or private comments:** correct or delete them before you make the report. Deleting also removes the recording and cannot be undone.

## Make the report

1. On the reviews page, wait until no review says "Waiting for speech to text", and check the unclear ones. Both kinds are left out of the report.
2. Connect to the internet and open the report page.
3. Press **Make report**. The page shows funny texts while you wait, usually for less than a minute. Many reviews can take longer.
4. Read it and check a few points against the linked reviews. AI can make mistakes.
5. Press **Print or save as PDF**. The PDF includes the text of the reviews it cites, so check them before you share it.

If you correct or delete reviews later, press **Make a new report**. The written summary does not update itself.

You can also type a question about the reviews on the same page.

If making a report fails, the reviews and the last report are kept, and the page says what to do.

## Back up every evening

1. Stop the app.
2. Copy the whole `data` folder to a USB drive, into a new folder named with the date. It holds the database and all recordings.
3. Start the app and check that the number of reviews is the same as before.

The `data` folder contains voices and names, so keep the USB drive safe.

To restore: stop the app, rename the current `data` folder to `data-old`, copy the `data` folder back from the USB drive, and start the app.

## Privacy

- The name field stays on the laptop.
- A cleaned copy of each recording is sent to ElevenLabs to be turned into text, together with the list of activity names. The booth page tells visitors this.
- Deleting a review here does not delete what ElevenLabs or Google keep. See their own settings and terms.
- When you make a report or ask a question, the text, activity, rating and date of the reviews go to Google Gemini. A name spoken aloud is part of the recording and the text.
- Nothing is sent to Gemini at any other time.

## Problems

| Problem | What to do |
|---|---|
| "The microphone is blocked" | Allow the microphone in the browser's address bar, then try again |
| "We can't hear you" | Hold the microphone closer, or choose the right one in Windows sound settings |
| Reviews stay on "Waiting for speech to text" | Check the internet, then look in the PowerShell window, or in `docker compose logs`. It says if ffmpeg or the ElevenLabs key is missing, if the key is refused, or the credit is used up. The app tries again every minute |
| The messages say `missing_permissions` | Allow **Speech to Text** for the key in the ElevenLabs settings. Waiting reviews then get their text by themselves |
| "Gemini did not accept the API key" | Create a new key, put it in `.env`, and restart the app |
| "Could not reach Gemini" | Check the internet, then try again. This also appears when Gemini takes too long to answer |
| "The Gemini limit is reached" | Wait a minute. A free key also has a daily limit, so try the next day or turn on billing |
| "The Gemini account has no credit left" | Add credit in Google AI Studio |
| "The app is not running" | Run `.venv\Scripts\python app.py` again, or `docker compose up -d` with Docker |

## For developers

Python with FastAPI, SQLite, ElevenLabs speech to text and the Gemini API (through the `openai` package). The pages are plain HTML.

- Run all tests: `.venv\Scripts\python -m unittest`. They need ffmpeg, but no key or internet.
- The funny texts are the `JOKES` list in `static/report.html`.
- With Docker, run `docker compose up -d --build` after any change to the code or pages.
- `docs/PRD.md` is the specification, `docs/plan.md` the build plan and `docs/tracker.md` the progress.

## What the software can do

**Booth**
- Record a review for a chosen activity, up to a time limit
- Take an optional star rating and name
- Show the sound level and warn when it cannot hear the visitor
- Let visitors listen back, record again or cancel
- Reset by itself, also when a visitor walks away

**Speech to text** (tested with a fake server, not yet with the real ElevenLabs service)
- Even out the loudness of each recording first, without changing the saved one
- Turn English speech into text with ElevenLabs, and catch up after the internet was down
- Save the recording first, so a crash or restart loses no sent review
- Skip silent recordings, and mark unclear ones for a person to check

**Organiser page**
- List, play, correct and delete reviews
- Show the total, the average rating and the count per day
- Download all reviews as a spreadsheet (CSV)
- Lock the organiser and report pages with a password

**AI report** (tested with the real Gemini service on a few reviews, not yet on hundreds)
- Explain how the event went and why, what went well and what to improve
- Suggest changes for next year
- Summarise each activity and compare the days
- Chart moods and topics, counted by the app and not by the AI
- Show visitor quotes, checked word for word
- Link every point to the reviews behind it
- Answer questions about the reviews
- Print or save as PDF
- Show funny texts while you wait

**Not included:** other languages, recording from visitors' phones, several booths at once, and comparing different years.
