# OnceIn: scan once, you're in

[![tests](https://github.com/Malak1601/I2SE-Ex2/actions/workflows/tests.yml/badge.svg)](https://github.com/Malak1601/I2SE-Ex2/actions/workflows/tests.yml)

A simple web-based teaching tool built around a **one-time QR check-in**.

Introduction to Software Engineering (OOP/OOD), Ariel University, **Ex2: Vibe Coding & Deep Designing**.

**Authors:** <bdi>מלאק חטיב</bdi>, <bdi>דוחא גבאלי</bdi>

## Documents (Ex2 deliverables)

| To-Do | Document |
|---|---|
| 1 | Problem and scope: this README |
| 3 | [Tools report](docs/tools_report.md): tools tested on the lecturer's real data |
| 4 | [Statement of Work](docs/SoW.md) |
| 5 | [SRS](docs/SRS.md), including the **happy case and edge cases** |
| 6 | [Use cases and client stories](docs/use_cases.md) |
| 7–8 | [Design](docs/design.md): components, class diagrams, sequence diagrams, data model, design decisions |
| 9 | [Testing strategy](docs/testing_strategy.md): tests per class, coverage, traceability |
| 10 | The app: `app/` (see "Running it" below) |
| 11 | [Demo script](docs/demo_script.md) (10 minutes, as the assignment asks) and likely questions |
| 12 | [Conclusion](docs/conclusion.md) |
| | [Field test with real phones](docs/field_test.md): Android + iPhone on mobile data; 3 problems found and fixed |

## Problem

Online teaching tools (Moodle, Zoom, …) are heavy and not built for what happens *inside*
a lecture. Taking attendance by hand wastes class time, quick feedback from students is
hard to collect, and none of the tools are "LLM-ready".

OnceIn is a KISS web app: students use only their phone's browser (no install), and the
lecturer uses a laptop connected to the projector.

## Scope

| # | Feature | Status |
|---|---------|--------|
| 1 | **Attendance** (main feature): one-time QR *or* rotating QR, live counter, Excel/CSV export | ✅ Done |
| 1b | **Photo check**: count the people in a class photo and compare with the check-ins | ✅ Done |
| 2 | **Anonymous comments & suggestions** (live, and after class) + **"I'm lost" button** | ✅ Done |
| 3 | **On-the-spot polls**: one click for common questions, or write your own | ✅ Done |
| 4 | **Lecture report** for the lecturer: pace, filler words, stutters, silences, student participation + AI summary and 3 tips | ✅ Done |
| 5 | **Homework review**: Ex1 checklist, anonymous comparison with the class, **copy detection**, AI feedback | ✅ Done |

**Out of scope** (per the assignment guidelines): integration with Moodle or Zoom, and storing
personal information. Students are identified only by the name on the class list.

## How attendance works

The lecturer logs in with a PIN, chooses a **check-in mode**, and clicks **Start**.

### One-time QR (default, our main idea)

The projector, or a tablet at the classroom entrance, shows a QR code. **Each code works for
exactly one scan.** The moment a student scans it, it is used up and the screen shows a new
one (it flashes "✔ Code used. Next student!").

- A photo of a code that someone already scanned is useless.
- An unscanned code is replaced on the screen every 20 seconds, but a phone that read it is
  still accepted for up to 60 seconds after it appeared (a real phone needs a few seconds to
  open the page; found in the field test).
- To cheat, someone in the room must photograph a code **before anyone scans it**, send it, and
  the friend must scan it **before the next student does** (in a class, seconds; at most
  60 seconds after the code appeared). Even then the cheat is **visible**: the student in
  class who was about to scan sees "This code was already used", and the photo check shows
  more check-ins than people.
- If two phones scan the same code at the same instant, the database lets exactly one
  succeed (load test: 100 simultaneous scans of one code → 1 accepted, 99 refused).

### Rotating QR

The QR code is shown on the projector and **changes every 30 seconds**. Everyone scans from
their seat at the same time. This is faster for large halls, but a photo of the code works
until it rotates.

The lecturer can **switch modes during a lecture**, e.g. one-time QR for a few students,
then rotating QR so a big group checks in at once. See [docs/demo_script.md](docs/demo_script.md)
for the in-class demo.

### Photo check: how many people are really here?

The lecturer takes a photo of the class (on a phone the button opens the camera) and taps
**Count people**. A local AI model (YOLO) finds every person, and the app compares that with
the number of check-ins:

- ✔ **The numbers match** (small differences are normal: people hidden behind others).
- ⚠ **More check-ins than people**: some students may have checked in for absent friends.
- ℹ **More people than check-ins**: some students have not checked in yet.

The lecturer sees the photo with a numbered box around each person found. **The photo is never
saved** (only the two numbers are), and it never leaves the computer. The result is only a hint:
nobody is removed automatically. Checked box by box on 142 people in the lecturer's photos:
98.6 % of boxes are real people, 97.9 % of people are found, and the count is off by at most one
per photo. How we chose the model and settings: [docs/tools_report.md](docs/tools_report.md).

### In both modes

1. After scanning, the student finds their name and taps **I'm here** (they have 5 minutes,
   so nobody has to rush at the door).
2. Each phone can check in **one** student per lecture, and each student only once.
3. The lecturer's screen shows a live counter and the list of names.
4. The lecturer closes check-in and downloads the attendance as **Excel** or **CSV**,
   with every student marked Present or Absent.

### Design decision: why the one-time QR is the default

| | One-time QR | Rotating QR |
|---|---|---|
| A photo of the code sent to a friend | Works for **one** person, only before the next student scans (max 60 s), and the student in class notices | Works for anyone until the code rotates (up to 60 s), unnoticed |
| Speed (~50 students attend, of 104 enrolled) | ~5 min (one at a time) | ~1 min (everyone at once) |
| Best for | Students arriving one by one (screen at the door) | A full hall checking in together |

Most check-in tools use a rotating code. We made the one-time code the default because it
shrinks the "photo sent to a friend" window from up to a minute to a few seconds and makes the
attempt visible, and kept the rotating code as a fast alternative for large halls. No QR scheme
can make cheating impossible (a student could also hand over their own phone), which is why the
photo check exists.

## The live class channel (features 2 & 3)

After checking in, the student's phone shows a link to the **class page**. Only phones that
checked in to the lecture can use it, so people outside the room cannot vote or post, and
every phone has one voice.

**😕 "I'm lost" button.** The lecturer sees *how many* students pressed it in the last
5 minutes, never *who*. Pressing it again ("I understand now") removes it.

**Anonymous questions & suggestions.** The lecturer sees the text, not the name, so shy
students ask too. Comments are also accepted after the lecture ("offline"). One comment per
phone every 15 seconds stops flooding.

**Polls.** One click for common questions ("Did you understand this part?", "How is the pace?",
"Can we move on?"), or write your own with 2–4 answers. One poll at a time, one vote per phone.
The lecturer sees the votes live; **students see the results only after the poll closes**, so
early votes don't sway the others. A poll **closes by itself after 2 minutes**: the lecturer
asked us not to waste class time on phones.

Updates use simple polling (the page asks the server every 0.5–3 seconds) rather than
WebSockets: easier to build, test and explain, and fast enough for a classroom.

## Lecture report (feature 4)

In class the lecturer asked for a tool that helps lecturers **improve their teaching** (pace,
language, stuttering) with a **short** report, and called Zoom's automatic summary "nothing to
write home about". The lecturer uploads the recording's transcript (Zoom exports a `.vtt`;
`.srt` and `.txt` work too) and gets:

- **Measured by OnceIn** (exact, free, offline): words per minute overall and per 10 minutes,
  filler words (אממ, כאילו, בעצם, um, you know…), repeated words ("בעצם בעצם"), long silences,
  and, when the transcript names speakers, how much of the time the lecturer talked and how
  many questions students asked.
- **Written by AI** (if an OpenAI key is set): a summary for students with chapters, **3 concrete
  tips**, and language notes.

Working from the transcript rather than the video keeps it simple: a 90-minute video is ~1 GB,
its transcript ~100 KB. The transcript is analysed and discarded; only the report is stored.
A synthetic sample is in `data/samples/lecture_sample.vtt`.

## Homework review (feature 5)

Students (at `/homework`, linked from the class page) and the lecturer paste a GitHub link
and get:

- **An Ex1 checklist** (README, SRS, algorithm, NRRD data, tests, demo command, results video,
  FPS), with the share of the class that has each item.
- **An anonymous comparison with the class**: "README longer than 58% of the class", tests, code size.
- **Copy detection**: code is compared after replacing every name, number and text with a
  placeholder, so renaming variables does not hide a copy. Students only see a warning;
  **the lecturer sees which submissions are similar**, and a list of all similar pairs.
- **AI feedback** (if a key is set): strengths, issues with the file and a fix, next steps.

The class profile is built once from the list of links (e.g. the form export):

```bash
.venv/bin/flask --app app build-class-profile private/ex1_repos.txt
```

Repositories are downloaded and **read in memory only; their code is never run**. Repos that
are too large (students commit NRRD volumes and videos) fall back to downloading only their
text files. The same repo within an hour reuses its review, and each person can request
5 new reviews per hour, which keeps the AI cost small. On the real Ex1 class (54 repositories):
all 54 measured; no pair shares more than 16% of its code, while a renamed copy scores ~80%.

## The AI key (features 4 and 5)

Everything works without a key; only the AI-written parts are skipped. To turn them on:

```bash
cp .env.example .env
```

Put your OpenAI key in `.env` (`OPENAI_API_KEY=sk-...`). The file is git-ignored, so the key is
never pushed to GitHub. Never paste the key into code or chat. Then check it with one tiny request:

```bash
.venv/bin/flask --app app check-ai
```

## Running it

Requires Python 3.10+.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python run.py
```

That is enough for every feature except the photo check. For the photo check, also install the
AI model's library (the first command gets PyTorch's small CPU-only build):

```bash
.venv/bin/pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
.venv/bin/pip install -r requirements-photo.txt
```

The first photo check downloads the YOLO model (~20 MB) into `models/`.
`run.py` uses Waitress, a production web server (set `FLASK_DEBUG=1` for the development server).

Open <http://localhost:5000> and log in with PIN **1234** (the default for development).

### Letting phones in the classroom connect

Phones must be able to reach the server. Either:

- **Same Wi-Fi:** run `run.py` on a laptop and open the lecturer page via the laptop's network
  address (e.g. `http://192.168.1.20:5000`), not `localhost`, because the QR code uses that address.
  You can also set it explicitly with `PUBLIC_BASE_URL`. University Wi-Fi often blocks
  device-to-device traffic, so a phone hotspot is a good backup.
- **Online through a tunnel (recommended for the class demo):**

  ```bash
  bash scripts/demo_online.sh
  ```

  It runs the app on the laptop and opens a free Cloudflare quick tunnel: a random
  `https://….trycloudflare.com` address that any phone can open, on any Wi-Fi or mobile data,
  with no account. Open the lecturer page through that address. Ctrl+C closes it.
  It needs [`cloudflared`](https://github.com/cloudflare/cloudflared/releases) and refuses to go
  online with the default `SECRET_KEY` or a guessable `LECTURER_PIN` (set both in `.env`).

  Why not a hosting service such as Render? Their free plans have 512 MB of memory, less than
  the photo check's AI model needs; on the laptop every feature works.

### Settings (environment variables)

| Variable | Default | Meaning |
|----------|---------|---------|
| `LECTURER_PIN` | `1234` | PIN for the lecturer pages, **change it** |
| `SECRET_KEY` | dev value | Signs cookies and QR tokens, **change it when deployed** |
| `PUBLIC_BASE_URL` | (address in the browser) | Address put inside the QR code |
| `QR_ROTATION_SECONDS` | `30` | Rotating QR: how often the QR code changes |
| `DOOR_TICKET_SECONDS` | `20` | One-time QR: an unscanned code is replaced on the screen after this time |
| `DOOR_TICKET_ACCEPT_SECONDS` | `60` | One-time QR: a code a phone already read is still accepted this long after it appeared (if nobody used it) |
| `CHECKIN_PASS_SECONDS` | `300` | Time a student has to submit after scanning |
| `DATABASE` | `instance/classroom.sqlite3` | SQLite file |
| `STUDENTS_FILE` | `private/class_list.xlsx` if present, else `data/students.csv` | Class list (.xlsx or .csv) loaded into an empty database |
| `EXTRA_STUDENTS` | `Lecturer (demo)` | Names always added to the list (separate with `;`) |
| `YOLO_MODEL` | `models/yolo26s.pt` | People-detection model for the photo check |
| `YOLO_IMAGE_SIZE` | `1920` | Size the photo is analysed at (640 misses the back rows) |
| `PHOTO_TOLERANCE_PERCENT` | `10` | Photo vs. check-ins difference treated as normal (min. 2 people) |
| `POLL_SECONDS` | `120` | A poll closes by itself after this time |
| `OPENAI_API_KEY` | (none) | Turns on the AI-written parts of features 4 and 5 (put it in `.env`) |
| `OPENAI_MODEL` | `gpt-5.4-mini` | OpenAI model for features 4 and 5 |
| `TRUST_PROXY` | off | `1` behind a tunnel/proxy, so the app knows the original `https` address (set by `demo_online.sh`) |
| `PORT` | `5000` | Port for `run.py` |

### Class list

The app reads the **Moodle participants export** the lecturer provides, as is (`.xlsx` or `.csv`,
with Hebrew columns שם פרטי / שם משפחה or English First name / Last name). A simple CSV with a
`name` column also works.

- **Only names are stored.** The export also contains emails and groups, which are ignored.
  The assignment asks us not to handle personal information, so we keep the minimum
  needed for check-in.
- The real list (104 students) lives in `private/class_list.xlsx`. The `private/` folder is in
  `.gitignore`, so real names, emails and class photos are **never pushed to GitHub**.
- Without it (e.g. on a fresh clone), `data/students.csv` is used: 40 placeholder names.
- A `Lecturer (demo)` entry is always added so the lecturer can try check-in during the demo.
  It is not a student: it is left out of the class size and of the Excel/CSV attendance file.

The list is loaded automatically the first time the app starts with an empty database.
To add names to an existing database:

```bash
.venv/bin/flask --app app import-students path/to/participants.xlsx
```

## Testing

```bash
.venv/bin/python -m pytest
```

The tests use a fresh temporary database for every test and cover:

- **`OneTimeTicketService`** (one-time QR): a code works exactly once, a new code appears after
  each scan, idle codes expire, and there is never more than one unused code per lecture.
- **`QRTokenService`** (rotating QR): tokens are valid in the current and previous 30 s window,
  expire after that, are bound to one lecture and to the secret key.
- **`AttendanceService`**: no double check-ins, one phone = one student, closed lectures refuse
  check-ins, the report lists absent students too, and the demo entry is left out of it.
- **`AttendanceExporter`**: CSV and Excel content, including non-English (Hebrew) names.
- **`HeadcountService`** + `compare()`: counting with a fake detector (so tests don't need the
  AI library), phone photo rotation, non-photos and huge images refused, the three verdicts
  and their margins, the photo is never written to disk, only lecturers can upload.
  The real model is measured separately by `scripts/benchmark_headcount.py`.
- **`PollService`** / **`FeedbackService`**: one vote per phone, only checked-in phones take
  part, polls close by themselves and when a new one starts, invalid polls refused (no question,
  1 or 5 answers, duplicates, too long), comments stored without the student, spam limit,
  comments after class, "I'm lost" counts each phone once and fades after 5 minutes, and the
  full flow through the web pages (results hidden from students until the poll closes).
- **`TranscriptParser`** / **`LectureAnalyzer`** / **`LectureReportService`**: Zoom VTT with speakers,
  SRT, plain text, old Hebrew encoding, bad files; pace, the 3 planted stutters, Hebrew filler
  words (without matching inside longer words), long silences, lecturer vs. students; the AI
  answer is trimmed to the expected shape; without a key or when the AI fails the report still
  has its measurements; the transcript is not stored.
- **`HomeworkReviewService`** and friends (with a fake GitHub and a fake AI, so tests are offline):
  real messy links from the Ex1 form, zip limits (no binaries, skipped folders, huge files), the
  text-only fallback for large repos, a renamed copy is detected and different code is not,
  the Ex1 checklist, class comparison excludes the repo itself, the AI never sees who is similar,
  reviews are reused for an hour, 5 per hour per person, students never see other students' links.
- **`ClassListReader`**: the Moodle export with Hebrew or English columns, simple name CSVs,
  rows with missing cells, extra spaces and repeats; emails are never kept; unknown columns
  and other file types give a clear error; the list loads once and never duplicates.
- **HTTP routes**: login protection, the full scan → check-in → live status → export flow,
  a friend reusing a one-time code, switching modes, expired/invalid QR codes, closed lectures,
  and unknown lectures.

## Project structure

```
app/
  __init__.py          create_app(): builds the Flask app, creates tables, loads the class list
  config.py            all settings (overridable by environment variables)
  class_list.py        ClassListReader: reads the lecturer's class list (names only)
  db.py                SQLite connection per request + import-students command
  schema.sql           tables: students, sessions, checkins, qr_tickets, photo_checks,
                       polls, poll_options, votes, comments, lost_signals,
                       lecture_reports, class_repos, homework_reviews
  models.py            Student, ClassSession, CheckIn, AttendanceRow (data classes)
  repositories.py      the SQL for features 1–3 (Repository pattern); features 4–5 keep their
                       few queries inside their own service
  services/
    ticket_service.py      OneTimeTicketService: one-time QR codes
    token_service.py       QRTokenService: rotating signed QR codes
    attendance_service.py  AttendanceService: attendance business rules
    export_service.py      AttendanceExporter: CSV / Excel files
    headcount_service.py   HeadcountService + PeopleDetector (YOLO): photo check
    live_class_service.py  PollService, FeedbackService: polls, comments, "I'm lost"
    lecture_report_service.py  TranscriptParser, LectureAnalyzer, LectureReportService (feature 4)
    homework_service.py    links, RepoFetcher, RepoAnalyzer, ClassProfile, HomeworkReviewService (feature 5)
    llm.py                 LLMClient: OpenAIClient / NoLLM (the AI text model)
  routes/
    lecturer.py        login, lectures, live QR page, mode switch, status JSON, exports
    student.py         scan → choose name → checked in; class page (poll, comments, lost)
  templates/           HTML pages (Jinja2)
  static/style.css     mobile-friendly styling, no external CDN
data/students.csv      placeholder class list (used when the real one is absent)
data/samples/          a synthetic lecture transcript for trying feature 4
scripts/demo_online.sh puts the app online for the demo (Cloudflare quick tunnel)
scripts/load_test_checkin.py  100 phones checking in at the same moment
.github/workflows/     runs all tests on GitHub after every push
.env.example           template for the git-ignored .env (OpenAI key, PIN, secret)
private/               real course data: class list, photos (git-ignored, never pushed)
docs/                  SoW, SRS, use cases, design (UML), testing strategy, tools report,
                       demo script, conclusion
scripts/benchmark_headcount.py   the photo-count experiment
models/                downloaded AI model files (git-ignored)
tests/                 pytest test suite
run.py                 starts the app (Waitress server; FLASK_DEBUG=1 for Flask's dev server)
```

**Layers:** `routes` (HTTP) → `services` (rules) → `repositories` (SQL) → SQLite.
Each layer only talks to the one below it, which keeps the business rules testable
without a browser or a real database file. (The lecture report and homework review services
are small and self-contained, so they run their few queries themselves.)

## Known limitations (for now)

- With the one-time QR, a student could scan and then hand their phone to someone outside.
  A student with two phones, or who clears cookies, could check in a friend. The
  **photo check** catches this: the check-in count is then higher than the people in the photo.
- Lecturer login is a single shared PIN (KISS). Forms have no CSRF tokens; cookies are
  `SameSite=Lax`, which stops other websites from posting with a student's or lecturer's cookies.
- SQLite on a free hosting tier may be reset on redeploy. Download the attendance export
  after each lecture.
