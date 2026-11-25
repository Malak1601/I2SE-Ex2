# OnceIn: scan once, you're in

A simple web-based teaching tool built around a **one-time QR check-in**.

Introduction to Software Engineering (OOP/OOD), Ariel University, **Ex2: Vibe Coding & Deep Designing**.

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
| 4 | ML summary of a recorded lecture (from its transcript) | ⏳ Planned |
| 5 | LLM review of homework repos, with comparison to other submissions | ⏳ Planned |

**Out of scope** (per the assignment guidelines): integration with Moodle or Zoom, and storing
personal information. Students are identified only by the name on the class list.

## How attendance works

The lecturer logs in with a PIN, chooses a **check-in mode**, and clicks **Start**.

### One-time QR (default, our main idea)

The projector, or a tablet at the classroom entrance, shows a QR code. **Each code works for
exactly one scan.** The moment a student scans it, it is used up and the screen shows a new
one (it flashes "✔ Code used. Next student!").

- A photo of the code sent to an absent friend is useless, because by the time the friend
  opens it, it has already been used.
- A code that nobody scans is replaced after 20 seconds, so a photo of an idle screen
  also stops working.
- If two phones scan the same code at the same instant, the database lets exactly one
  succeed (verified with 10 simultaneous scans: 1 accepted, 9 refused).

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
nobody is removed automatically. How we chose the model and settings, with measurements on the
lecturer's 21 photos: [docs/tools_report.md](docs/tools_report.md).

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
| Sending the code to a friend | Impossible: used after one scan | Works until the code rotates (≤ 60 s) |
| Speed (~50 students attend, of 104 enrolled) | ~5 min (one at a time) | ~1 min (everyone at once) |
| Best for | Students arriving one by one (screen at the door) | A full hall checking in together |

Most check-in tools use a rotating code. We made the one-time code the default because it
closes the "photo sent to a friend" loophole completely, and kept the rotating code as a
fast alternative for large halls.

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

Updates use simple polling (the page asks the server every 1–3 seconds) rather than
WebSockets: easier to build, test and explain, and fast enough for a classroom.

## Running it

Requires Python 3.10+.

```bash
python3 -m venv .venv
.venv/bin/pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
.venv/bin/pip install -r requirements.txt
.venv/bin/python run.py
```

The second line installs the small CPU-only version of PyTorch, needed only for the photo check.
The first photo check downloads the YOLO model (~20 MB) into `models/`.

Open <http://localhost:5000> and log in with PIN **1234** (the default for development).

### Letting phones in the classroom connect

Phones must be able to reach the server. Either:

- **Same Wi-Fi:** run `run.py` on a laptop and open the lecturer page via the laptop's network
  address (e.g. `http://192.168.1.20:5000`), not `localhost`, because the QR code uses that address.
  You can also set it explicitly with `PUBLIC_BASE_URL`. University Wi-Fi often blocks
  device-to-device traffic, so a phone hotspot is a good backup.
- **Deployed (recommended for the class demo):** host it on a service such as Render or
  PythonAnywhere, which gives an `https://` address any phone can open.

### Settings (environment variables)

| Variable | Default | Meaning |
|----------|---------|---------|
| `LECTURER_PIN` | `1234` | PIN for the lecturer pages, **change it** |
| `SECRET_KEY` | dev value | Signs cookies and QR tokens, **change it when deployed** |
| `PUBLIC_BASE_URL` | (address in the browser) | Address put inside the QR code |
| `QR_ROTATION_SECONDS` | `30` | Rotating QR: how often the QR code changes |
| `DOOR_TICKET_SECONDS` | `20` | One-time QR: an unscanned code is replaced after this time |
| `CHECKIN_PASS_SECONDS` | `300` | Time a student has to submit after scanning |
| `DATABASE` | `instance/classroom.sqlite3` | SQLite file |
| `STUDENTS_FILE` | `private/class_list.xlsx` if present, else `data/students.csv` | Class list (.xlsx or .csv) loaded into an empty database |
| `EXTRA_STUDENTS` | `Lecturer (demo)` | Names always added to the list (separate with `;`) |
| `YOLO_MODEL` | `models/yolo26s.pt` | People-detection model for the photo check |
| `YOLO_IMAGE_SIZE` | `1920` | Size the photo is analysed at (640 misses the back rows) |
| `PHOTO_TOLERANCE_PERCENT` | `10` | Photo vs. check-ins difference treated as normal (min. 2 people) |
| `POLL_SECONDS` | `120` | A poll closes by itself after this time |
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
  check-ins, and the report lists absent students too.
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
                       polls, poll_options, votes, comments, lost_signals
  models.py            Student, ClassSession, CheckIn, AttendanceRow (data classes)
  repositories.py      the only place with SQL (Repository pattern)
  services/
    ticket_service.py      OneTimeTicketService: one-time QR codes
    token_service.py       QRTokenService: rotating signed QR codes
    attendance_service.py  AttendanceService: attendance business rules
    export_service.py      AttendanceExporter: CSV / Excel files
    headcount_service.py   HeadcountService + PeopleDetector (YOLO): photo check
    live_class_service.py  PollService, FeedbackService: polls, comments, "I'm lost"
  routes/
    lecturer.py        login, lectures, live QR page, mode switch, status JSON, exports
    student.py         scan → choose name → checked in; class page (poll, comments, lost)
  templates/           HTML pages (Jinja2)
  static/style.css     mobile-friendly styling, no external CDN
data/students.csv      placeholder class list (used when the real one is absent)
private/               real course data: class list, photos (git-ignored, never pushed)
docs/demo_script.md    step-by-step plan for the in-class demo
docs/tools_report.md   tools we tested on real data, and what we chose
scripts/benchmark_headcount.py   the photo-count experiment
models/                downloaded AI model files (git-ignored)
tests/                 pytest test suite
run.py                 starts the development server
```

**Layers:** `routes` (HTTP) → `services` (rules) → `repositories` (SQL) → SQLite.
Each layer only talks to the one below it, which keeps the business rules testable
without a browser or a real database file.

## Known limitations (for now)

- With the one-time QR, a student could scan and then hand their phone to someone outside.
  A student with two phones, or who clears cookies, could check in a friend. The
  **photo check** catches this: the check-in count is then higher than the people in the photo.
- Lecturer login is a single shared PIN (KISS). Forms have no CSRF tokens; cookies are
  `SameSite=Lax`, which stops other websites from posting with a student's or lecturer's cookies.
- SQLite on a free hosting tier may be reset on redeploy. Download the attendance export
  after each lecture.
