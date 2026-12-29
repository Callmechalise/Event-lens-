# PRD: Tech Fest Voice Review App

| | |
|---|---|
| Event | College tech fest, 13 and 14 January 2027 |
| Owner | Chalise |
| Version | 1.0, 29 December 2026 |
| Language | English |

Items marked *(assumed)* are guesses to confirm.

## 1. Summary

Visitors walk up to a laptop, speak a short review into a microphone, and leave. The app stores the recording and turns it into text. After the fest, AI reads every review and explains how the event went: what people enjoyed, what went wrong, and what to change next year. Organisers can also ask their own questions.

## 2. Problem

Paper and online forms get few, short answers. People say more when they talk, but nobody has time to listen to hundreds of recordings and combine them fairly.

## 3. Goals and measures

| Goal | Measure *(assumed targets)* |
|---|---|
| Make reviewing quick | A visitor finishes in under 2 minutes without help |
| Collect enough opinions | 150 or more reviews over two days |
| Never lose a review | No sent recording is lost, even after a restart |
| Give a trustworthy summary | Every point links to the reviews behind it |
| Be fast at the end | The report is ready within 5 minutes of pressing the button |

### Not in version 1

- Nepali or mixed-language reviews
- Recording from visitors' own phones, or several booths at once
- Identifying people by voice, or video
- Live results on a public screen

## 4. Users

- **Visitor:** a student, teacher or guest who wants to say something quickly.
- **Organiser:** runs the booth, checks reviews and makes the report.
- **Report reader:** faculty and next year's team, who read the printed or PDF report.

## 5. User flows

**Visitor**

1. Picks an activity or "The fest overall". Rating and name are optional.
2. Presses Start recording, speaks for up to 2 minutes, presses Stop.
3. Listens back, then sends, records again or cancels.
4. Sees a thank-you message. The screen resets for the next person.

**Organiser**

1. Before the fest: sets the event name and activities, and tests the microphone.
2. During the fest: watches reviews arrive, and corrects or deletes bad ones.
3. After day 2: makes the report, asks questions and saves a PDF.

## 6. Feature list

**Must** = needed for the fest. **Should** = valuable. **Later** = after this fest.

### Recording booth

| # | Feature | Priority |
|---|---|---|
| F1 | Record with Start and Stop, up to a time limit | Must |
| F2 | Choose which activity the review is about | Must |
| F3 | Notice that voice is recorded and AI is used | Must |
| F4 | Automatic reset for the next visitor | Must |
| F5 | Listen back, record again or cancel before sending | Should |
| F6 | Sound level bar and a "we can't hear you" warning | Should |
| F7 | Optional star rating and name | Should |

### Speech to text and storage

| # | Feature | Priority |
|---|---|---|
| F8 | English speech to text with ElevenLabs. Without internet, recordings wait and are done later | Must |
| F9 | Save the audio first, then turn it into text in the background | Must |
| F10 | Carry on after a restart, and from day 1 to day 2 | Must |
| F11 | Skip silent recordings | Should |

### Organiser page

| # | Feature | Priority |
|---|---|---|
| F12 | List, play, correct and delete reviews | Must |
| F13 | Totals, average rating and count per day | Should |
| F14 | Download all reviews as a spreadsheet (CSV) | Should |
| F15 | Optional password | Should |

### AI report

| # | Feature | Priority |
|---|---|---|
| F16 | Overall explanation of how the event went and why | Must |
| F17 | What went well and what to improve, linked to the reviews | Must |
| F18 | Print or save as PDF | Must |
| F19 | Charts of mood and topics | Should |
| F20 | Summary per activity, and changes between day 1 and day 2 | Should |
| F21 | Real quotes, checked word for word against the review | Should |
| F22 | Suggestions for next year | Should |
| F23 | Ask any question about the reviews | Should |

### Later

| # | Feature | Priority |
|---|---|---|
| F24 | Nepali and mixed Nepali-English reviews | Later |
| F25 | QR code so visitors can review from their phones | Later |
| F26 | Several booths feeding one report | Later |
| F27 | Compare this year with earlier fests (RAG fits here) | Later |

## 7. How it works

```
Microphone -> Booth page -> Audio saved on laptop -> ElevenLabs (speech to text)
                                                           |
                                                           v
              Report and answers <- Gemini <- All review texts in a database
```

| Part | Choice | Why |
|---|---|---|
| App | Python with FastAPI, opened in a browser | One laptop, simple to run |
| Speech to text | ElevenLabs Scribe | No model to download or run on the laptop. Needs internet and sends the audio out |
| Storage | SQLite and audio files | No server needed |
| Summary and questions | Google Gemini | Can read all the reviews in one go |

### Why not RAG?

RAG searches for a few matching pieces of text and shows only those to the AI. That suits a huge library. The question here is "how was the *whole* event?", so leaving reviews out would skew the answer. A few hundred short reviews fit into one request, so the AI can read all of them. RAG becomes useful with many thousands of reviews or several years of fests.

The app calculates counts and percentages itself, because AI can miscount.

## 8. Other requirements

- **Privacy:** the name field stays on the laptop. Audio and the list of activity names go to ElevenLabs for speech to text. Review text, activity, rating and date go to Gemini for the report. A name spoken aloud is part of the audio and the text. Visitors are told before they record.
- **Reliability:** recording works without internet. Speech to text waits for the internet and then catches up.
- **Safety:** instructions spoken in a review are treated as feedback, not as commands.
- **Cost:** ElevenLabs charges by length of audio, silence included. Gemini charges by amount of text, or has a free tier with limits.
- **Equipment:** a Windows laptop with 8 GB of memory *(assumed)*, a handheld microphone, power, and internet for setup and the report.

## 9. Risks

| Risk | Plan |
|---|---|
| A loud hall makes speech unclear | Handheld microphone close to the mouth, booth away from speakers |
| Accents or project names are misheard | Give activity names to the speech model, let organisers correct text, test early |
| Few people take part | A volunteer at the booth, a small prize or sticker |
| The laptop fails | Copy the data to a USB drive each evening |
| Internet is down | Recordings are safe. Speech to text and the report are done later |
| Rude or private comments | Check and delete before making the report |

## 10. Plan

| When | What |
|---|---|
| By 2 January | App installed on the fest laptop |
| By 6 January | 10 to 15 test reviews recorded with the real microphone |
| By 10 January | Final activity list, full practice in a noisy room |
| 12 January | Booth set up, test data cleared |
| 13 January | Day 1, backup in the evening |
| 14 January | Day 2, then the report |

## 11. Ready for the fest when

- [ ] 10 people record a review without help
- [ ] At least 8 of 10 transcripts keep the speaker's meaning
- [x] Restarting the app loses no reviews
- [ ] A report on test reviews matches what a person reading them would say
- [ ] The report prints cleanly

## 12. Open questions

1. What are the final activity names?
2. Which laptop and microphone will be used?
3. Who will read the report, and by when?
4. How long should recordings be kept?
