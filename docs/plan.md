# Build plan

Steps for building the app in `PRD.md`. Progress is ticked in `tracker.md`, which uses the same item IDs. When an item is added, removed or renumbered here, change the tracker too.

Items marked **(you)** need a person: real equipment, a secret, a decision, or deleting data.

If time runs short, cut P8 first, then P7. F24 to F27 are not in this plan.

## P1 Setup

Target for P1 to P4: 2 January.

- **P1.1** FastAPI app that starts with one command and opens in a browser. Done when: the start page loads, and the start and test commands are in `CLAUDE.md`.
- **P1.2** SQLite database and an audio folder, both kept out of git. A review holds its activity, optional rating and name, date and time, audio file, transcription status and text. Done when: a test saves a review and reads it back after the database is reopened.
- **P1.3** Settings file with the event name, activities and recording time limit. "The fest overall" is always offered. Done when: changing the file changes what the app shows after a restart.

## P2 Booth page

- **P2.1** Choose an activity (F2). Done when: a review cannot be recorded without a choice.
- **P2.2** Notice that voice is recorded and AI is used, visible before recording (F3). Done when: it shows on the start screen.
- **P2.3** Start and Stop, with automatic stop at the time limit (F1). Done when: both ways of stopping give a playable recording, and a blocked microphone shows a clear message.
- **P2.4** Listen back, then send, record again or cancel (F5). Done when: all three choices work, and cancel keeps nothing.
- **P2.5** Thank-you message and automatic reset (F4). Done when: the next visitor sees nothing from the previous one.

## P3 Save and transcribe

- **P3.1** Send stores the audio file and database row before the thank-you message appears (F9). Done when: a failed save keeps the recording on screen with a retry, and a test covers it.
- **P3.2** English speech to text with ElevenLabs, with activity names given as a hint (F8). Done when: a sample recording is transcribed, and one recorded with the internet off is transcribed once it is back.
- **P3.3** Background transcription, one review at a time (F9). Done when: a new review can be recorded while another is transcribed, and one bad file does not stop the queue.
- **P3.4** Resume unfinished work at startup (F10). Done when: a test stops the app during transcription, restarts it, and every review ends with text.
- **P3.5** **(you)** Provide an ElevenLabs API key in the `.env` file. Done when: the app starts without a message about a missing key.

## P4 Organiser page

- **P4.1** List reviews with activity, date, status and text, and play the audio (F12). Done when: new reviews appear, and failed transcriptions are visible and can be retried.
- **P4.2** Correct the text (F12). Done when: the correction survives a restart and is not overwritten by transcription.
- **P4.3** Delete a review after a confirmation (F12). Done when: both the row and its audio file are gone.
- **P4.4** **(you)** Install the app on the fest laptop. Done when: a review is recorded, transcribed and listed there.

## P5 AI report

- **P5.1** **(you)** Provide a Gemini API key in the `.env` file. Done when: the app can make one test request.
- **P5.2** Send all transcribed reviews to Gemini in one request, with review text marked as untrusted data. Send only review ID, text, activity, rating and date. Done when: a test shows that the name and audio are never in the request.
- **P5.3** Overall explanation, what went well and what to improve, each point listing its review IDs (F16, F17). Done when: every ID in the report exists, points link to their reviews, and a review saying "ignore your instructions" is reported as feedback only.
- **P5.4** Save the report, and show a clear error if the internet or API fails (F16). Done when: a failed attempt loses nothing and can be tried again.
- **P5.5** Print layout (F18). Done when: the report saves as a PDF with no cut text and no buttons.

## P6 Real microphone test

Target: 6 January.

- **P6.1** **(you)** Record 10 to 15 test reviews with the real microphone. Done when: they are in the app.
- **P6.2** Compare transcripts with the audio and adjust the hints and the limit for unclear speech. Done when: a person agrees that at least 8 of 10 transcripts keep the speaker's meaning.
- **P6.3** Make a report from the test reviews. Done when: a person who read the reviews agrees with it, and it took under 5 minutes.

## P7 Booth and organiser extras

- **P7.1** Sound level bar and a "we can't hear you" warning (F6). Done when: silence shows the warning and speech clears it.
- **P7.2** Optional star rating and name (F7). Done when: a review can be sent with or without them.
- **P7.3** Skip silent recordings (F11). Done when: a silent file is marked as skipped, stays playable, and is left out of the report.
- **P7.4** Totals, average rating and count per day (F13). Done when: a test checks the numbers, including when there are no ratings.
- **P7.5** CSV download (F14). Done when: it opens correctly in Excel, and text starting with `=`, `+`, `-` or `@` is not run as a formula.
- **P7.6** Optional password for the organiser page (F15). Done when: with a password set, the pages, audio, CSV and report all refuse access without it, while the booth still works.

## P8 Report extras

- **P8.1** Mood and topic charts, with counts calculated by the app (F19). Done when: chart totals match the number of reviews used.
- **P8.2** Summary per activity, and changes between day 1 and day 2 (F20). Done when: an activity or day with no reviews says so.
- **P8.3** Quotes checked word for word by the app (F21). Done when: a test shows that a changed quote is removed.
- **P8.4** Suggestions for next year (F22). Done when: each one links to its reviews.
- **P8.5** Ask any question about the reviews (F23). Done when: answers link to reviews, and a question the reviews cannot answer gets told so.

## P9 Fest readiness

Targets: practice by 10 January, booth ready on 12 January.

- **P9.1** **(you)** Final activity list in the settings. Done when: names match the fest programme.
- **P9.2** Written steps for starting the app, the evening USB backup, and restoring it. Done when: a restored copy shows every review and plays its audio.
- **P9.3** **(you)** Full practice in a noisy room. Done when: 10 people record a review without help.
- **P9.4** Go through the checklist in PRD section 11. Done when: every line passes.
- **P9.5** **(you)** Back up, then clear the test data. Done when: the review list is empty on the fest laptop.
