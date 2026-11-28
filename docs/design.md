# Software design: OnceIn

Contents: 1 Architecture · 2 Components · 3 Class diagrams · 4 Sequence diagrams ·
5 Data model · 6 Design patterns · 7 Design decisions

## 1. Architecture

OnceIn is a **layered** web application. Each layer only talks to the one below it, so the
rules (services) can be tested without a browser. The SQL of features 1–3 lives in the
repositories; the two small, self-contained services of features 4–5 (lecture report, homework
review) run their few queries themselves (the `RS & WS --> DB` arrow below).

```mermaid
flowchart TB
    subgraph Clients
      P["Student phone (browser)"]
      LT["Lecturer laptop + projector (browser)"]
    end
    subgraph Web["Routes (Flask blueprints): HTTP only"]
      SR["student.py: check-in, class page, homework"]
      LR["lecturer.py: lectures, QR, status, export, photo, polls, reports, homework"]
    end
    subgraph Services["Services: the rules"]
      AS["AttendanceService"]
      QS["OneTimeTicketService / QRTokenService"]
      HS["HeadcountService"]
      LS["PollService / FeedbackService"]
      RS["LectureReportService"]
      WS["HomeworkReviewService"]
    end
    subgraph Data["Repositories: the SQL of features 1-3"]
      REPO["Student, Session, CheckIn, Ticket, PhotoCheck, Poll, Comment, LostSignal repositories"]
    end
    DB[("SQLite")]
    subgraph External["Behind interfaces"]
      YOLO["YOLO people detector (local)"]
      LLM["OpenAI (optional)"]
      GH["GitHub (public repositories)"]
    end
    P --> SR
    LT --> LR
    SR --> AS & QS & LS & WS
    LR --> AS & QS & HS & LS & RS & WS
    AS & QS & LS --> REPO
    REPO --> DB
    HS --> YOLO
    RS & WS --> LLM
    WS --> GH
    RS & WS --> DB
```

**Real-time updates use polling:** the lecturer's page asks `/status` every 0.5 s (one-time QR) or
2 s, and the class page asks `/state` every 3 s. It is simpler than WebSockets, easy to test,
and fast enough for a classroom (see decision D3). With the one-time QR, the status answer
includes the new QR picture when the code changed, so the screen needs one round trip, not two
(field test: through the tunnel each round trip costs ~0.2 s; the new code now appears in ~0.5 s).

## 2. Main software components

| Component | Files | Responsibility |
|---|---|---|
| App factory & config | `app/__init__.py`, `config.py` | Builds the app; settings from environment / `.env`; creates tables; loads the class list; chooses the people detector and the AI client |
| Database | `db.py`, `schema.sql` | One connection per request; schema; upgrade of old databases; command-line tools (`import-students`, `build-class-profile`, `check-ai`) |
| Domain model | `models.py` | Plain data classes: `Student`, `ClassSession`, `CheckIn`, `AttendanceRow`, `PhotoCheck`, `Poll`, `PollOption`, `Comment` |
| Repositories | `repositories.py` | The SQL of features 1–3; turns rows into model objects |
| Class list | `class_list.py` | `ClassListReader`: reads the Moodle export; keeps names only |
| Attendance | `services/attendance_service.py` | Check-in rules, sessions, report |
| QR codes | `services/ticket_service.py`, `token_service.py` | One-time tickets (stored); rotating tokens (HMAC, nothing stored) |
| Export | `services/export_service.py` | Excel and CSV files |
| Photo check | `services/headcount_service.py` | `PeopleDetector` interface, YOLO implementation, comparison verdict |
| Class channel | `services/live_class_service.py` | Polls, comments, "I'm lost"; who may take part |
| Lecture report | `services/lecture_report_service.py` | Transcript parsing, measurements, AI summary |
| Homework review | `services/homework_service.py` | Links, download, measurements, fingerprints, class comparison, AI review |
| AI client | `services/llm.py` | `LLMClient` interface: OpenAI or none |
| Web | `routes/lecturer.py`, `routes/student.py`, `templates/`, `static/` | Pages and JSON endpoints; no business rules |

## 3. Class diagrams

### 3.1 Attendance (feature 1)

```mermaid
classDiagram
    direction LR
    class AttendanceService {
      +start_session(title, mode) ClassSession
      +set_mode(session_id, mode)
      +close_session(session_id)
      +check_in(session_id, student_id, device_id) CheckIn
      +checkins(session_id) List~CheckIn~
      +class_students() List~Student~
      +report(session_id) List~AttendanceRow~
    }
    class OneTimeTicketService {
      +show_seconds int
      +accept_seconds int
      +current_token(session_id) str
      +scans(session_id) int
      +redeem(session_id, token) str
    }
    class QRTokenService {
      +rotation_seconds int
      +current_token(session_id) str
      +is_valid(session_id, token) bool
      -sign(session_id, window) str
    }
    class AttendanceExporter {
      +to_csv(rows) bytes
      +to_xlsx(session, rows) bytes
    }
    class ClassListReader {
      +read(path) List~str~
    }
    class StudentRepository {
      +list_all() List~Student~
      +get(student_id) Student
      +add_many(names) int
    }
    class SessionRepository {
      +create(title, created_at, mode) ClassSession
      +get(session_id) ClassSession
      +set_mode(session_id, mode)
      +close(session_id, closed_at)
    }
    class CheckInRepository {
      +add(session_id, student_id, device_id, time)
      +find_by_student(session_id, student_id) CheckIn
      +find_by_device(session_id, device_id) CheckIn
      +list_for_session(session_id) List~CheckIn~
    }
    class TicketRepository {
      +shown_ticket(session_id)
      +add(session_id, token, created_at)
      +retire(session_id, token, retired_at)
      +used_count(session_id) int
      +redeem(session_id, token, now, not_before) str
    }
    class ClassSession {
      +id int
      +title str
      +mode str
      +closed_at str
      +is_open() bool
      +is_door_mode() bool
    }
    class Student {
      +id int
      +name str
    }
    class CheckIn {
      +student_name str
      +device_id str
      +checked_in_at str
    }
    class AttendanceRow {
      +student Student
      +checked_in_at str
      +present() bool
    }
    AttendanceService --> StudentRepository
    AttendanceService --> SessionRepository
    AttendanceService --> CheckInRepository
    OneTimeTicketService --> TicketRepository
    AttendanceService ..> ClassSession
    AttendanceService ..> CheckIn
    AttendanceService ..> AttendanceRow
    AttendanceRow --> Student
    AttendanceExporter ..> AttendanceRow
    ClassListReader ..> StudentRepository : names to add
```

The two QR classes have the same job ("give me the current code; is this code valid?") but
different rules: a one-time ticket must be **stored** (to remember it was used), while a
rotating token is **computed** (HMAC of the lecture id and the 30-second window), so nothing
is stored.

`redeem` returns why a code was refused, not only yes/no: `"ok"`, `"used"` (someone was first),
`"expired"` (older than 60 s) or `"unknown"`, so the phone can show the right message.

### 3.2 Photo check (Strategy pattern)

```mermaid
classDiagram
    direction LR
    class HeadcountService {
      +MAX_PIXELS int
      +count(photo_bytes) HeadcountResult
      -open(photo_bytes) Image
      -annotate(image, boxes) bytes
    }
    class PeopleDetector {
      <<interface>>
      +detect(image) List~Box~
    }
    class YoloPeopleDetector {
      +model_path str
      +image_size int
      +confidence float
      +detect(image) List~Box~
    }
    class FakeDetector {
      +detect(image) List~Box~
    }
    class HeadcountResult {
      +count int
      +boxes List~Box~
      +seconds float
      +annotated_jpeg bytes
    }
    class PhotoComparison {
      +people_in_photo int
      +checked_in int
      +tolerance int
      +verdict str
    }
    class PhotoCheckRepository {
      +add(session_id, time, people, checked_in, verdict)
      +latest(session_id) PhotoCheck
    }
    HeadcountService --> PeopleDetector
    PeopleDetector <|.. YoloPeopleDetector
    PeopleDetector <|.. FakeDetector : tests only
    HeadcountService ..> HeadcountResult
    PhotoComparison <.. compare : creates
    class compare {
      <<function>>
      +compare(people, checked_in, tolerance_percent) PhotoComparison
    }
```

### 3.3 Class channel (features 2 and 3)

```mermaid
classDiagram
    direction LR
    class PollService {
      +duration_seconds int
      +create(session_id, question, options) Poll
      +create_preset(session_id, preset) Poll
      +close(poll_id)
      +current(session_id) Poll
      +vote(poll_id, option_id, device_id)
      +seconds_left(poll) int
    }
    class FeedbackService {
      +add_comment(session_id, device_id, text) Comment
      +comments(session_id) List~Comment~
      +press_lost(session_id, device_id)
      +clear_lost(session_id, device_id)
      +lost_count(session_id) int
      +can_take_part(session_id, device_id) bool
    }
    class Participants {
      +require(session_id, device_id, must_be_open)
    }
    class Poll {
      +question str
      +closes_at float
      +options List~PollOption~
      +is_open(now) bool
      +total_votes() int
    }
    class PollOption {
      +text str
      +votes int
    }
    class PollRepository
    class CommentRepository
    class LostSignalRepository
    PollService --> PollRepository
    PollService --> Participants
    FeedbackService --> Participants
    FeedbackService --> CommentRepository
    FeedbackService --> LostSignalRepository
    Participants --> CheckInRepository : checked-in phones only
    Poll *-- PollOption
```

### 3.4 Lecture report and homework review (features 4 and 5)

```mermaid
classDiagram
    direction LR
    class LLMClient {
      <<interface>>
      +complete_json(system, user) dict
    }
    class OpenAIClient {
      +model str
      +complete_json(system, user) dict
    }
    class NoLLM {
      +complete_json(system, user) dict
    }
    LLMClient <|.. OpenAIClient
    LLMClient <|.. NoLLM
    class LectureReportService {
      +create(title, filename, data) int
      +get(report_id) LectureReport
    }
    class TranscriptParser {
      +parse(filename, data) List~Cue~
    }
    class LectureAnalyzer {
      +analyze(cues) LectureMetrics
    }
    class LectureMetrics {
      +words_per_minute int
      +fillers_per_1000_words float
      +stutters int
      +long_pauses list
      +lecturer_share_percent int
    }
    LectureReportService --> TranscriptParser
    LectureReportService --> LectureAnalyzer
    LectureReportService --> LLMClient
    LectureAnalyzer ..> LectureMetrics
    class HomeworkReviewService {
      +review(link, requester) Review
    }
    class RepoFetcher {
      +fetch(ref) RepoFiles
      +read_zip(data) RepoFiles
    }
    class RepoAnalyzer {
      +analyze(files) tuple_stats_sketch_readme
    }
    class ClassProfile {
      +save(ref, stats, sketch, error)
      +compare(ref, stats, sketch) dict
      +similar_pairs(threshold) list
    }
    class RepoRef {
      +owner str
      +name str
      +key() str
    }
    HomeworkReviewService --> RepoFetcher
    HomeworkReviewService --> RepoAnalyzer
    HomeworkReviewService --> ClassProfile
    HomeworkReviewService --> LLMClient
    HomeworkReviewService ..> RepoRef : parse_repo_link()
```

## 4. Sequence diagrams

### 4.1 Check-in with a one-time QR (including the race)

```mermaid
sequenceDiagram
    autonumber
    participant Screen as Lecturer screen
    participant Phone as Student phone
    participant Web as student.py
    participant T as OneTimeTicketService
    participant A as AttendanceService
    participant DB as SQLite
    loop every 0.5 s
      Screen->>T: current_token(lecture)
      T->>DB: ticket on screen, younger than 20 s? (else retire it, create one)
      T-->>Screen: token (+ QR picture if it changed)
    end
    Phone->>Web: GET /checkin/7?t=TOKEN (scan)
    Web->>T: redeem(7, TOKEN)
    T->>DB: UPDATE ticket SET used_at=now WHERE token=TOKEN AND used_at IS NULL AND created less than 60 s ago
    Note over T,DB: One atomic statement: if two phones race, only one row changes
    DB-->>T: 1 row changed
    T-->>Web: "ok" (else "used" / "expired" / "unknown")
    Web-->>Phone: 5-minute pass (cookie) + list of names
    Note over Screen: next poll: the ticket is used, so a new QR appears
    Phone->>Web: POST /checkin/7 (student_id)
    Web->>A: check_in(7, student_id, device_id)
    A->>DB: lecture open? student exists? phone or student already checked in?
    A->>DB: INSERT check-in (UNIQUE rules guard against duplicates)
    A-->>Web: CheckIn
    Web-->>Phone: "You're checked in ✔" + link to the class page
```

### 4.2 Photo check

```mermaid
sequenceDiagram
    autonumber
    actor L as Lecturer
    participant Web as lecturer.py
    participant H as HeadcountService
    participant Y as YoloPeopleDetector
    participant A as AttendanceService
    participant R as PhotoCheckRepository
    L->>Web: POST photo (multipart, max 20 MB)
    Web->>H: count(bytes)
    H->>H: open, check size, apply phone rotation
    H->>Y: detect(image)
    Y->>Y: load the model once, run at 1920 px
    Y-->>H: boxes
    H-->>Web: count, boxes, photo with numbered boxes
    Web->>A: checkins(lecture)
    Web->>Web: compare(count, check-ins, 10 %)
    Web->>R: add(count, check-ins, verdict)
    Web-->>L: verdict + marked photo (in memory, never saved)
```

### 4.3 Poll

```mermaid
sequenceDiagram
    autonumber
    actor L as Lecturer
    participant P as PollService
    participant Phone as Student phone
    participant DB as SQLite
    L->>P: create_preset("understood")
    P->>DB: close any open poll, insert poll (closes in 120 s)
    loop every 3 s
      Phone->>P: current poll (GET /lecture/7/state)
      P-->>Phone: question + answers (no results while open)
    end
    Phone->>P: vote(poll, answer, device)
    P->>DB: checked in? open? answer of this poll?
    P->>DB: INSERT vote (primary key: one per phone)
    loop every 2 s
      L->>P: results (GET /status)
      P-->>L: live bars
    end
    Note over P: after 120 s, or "Close poll now"
    Phone->>P: current poll
    P-->>Phone: closed + results
```

### 4.4 Homework review

```mermaid
sequenceDiagram
    autonumber
    actor S as Student
    participant W as HomeworkReviewService
    participant F as RepoFetcher
    participant G as GitHub
    participant An as RepoAnalyzer
    participant C as ClassProfile
    participant AI as LLMClient
    S->>W: review("github.com/u/repo.git/", phone)
    W->>W: parse_repo_link: u/repo
    W->>W: reviewed in the last hour? limit 5 per hour?
    W->>F: fetch(u/repo)
    F->>G: download zip (max 40 MB)
    alt zip too large (data, videos)
      F->>G: list files, then download text files only
    end
    F-->>W: files (in memory, never run)
    W->>An: analyze(files)
    An-->>W: stats, Ex1 checklist, code fingerprint
    W->>C: compare(stats, fingerprint), other submissions only
    C-->>W: percentiles, most similar submission
    W->>AI: README + main code + measurements (not who is similar)
    AI-->>W: JSON: summary, strengths, issues, next steps
    W->>W: keep only the expected fields
    W-->>S: review (anonymous comparison)
```

### 4.5 Lecture report

```mermaid
sequenceDiagram
    autonumber
    actor L as Lecturer
    participant R as LectureReportService
    participant P as TranscriptParser
    participant M as LectureAnalyzer
    participant AI as LLMClient
    participant DB as SQLite
    L->>R: create(title, "lecture.vtt", bytes)
    R->>P: parse: cues (time, speaker, text)
    R->>M: analyze(cues)
    M-->>R: pace, fillers, stutters, silences, talking share
    R->>AI: measurements + transcript
    alt AI key set and the call works
      AI-->>R: summary, chapters, 3 tips, language notes
    else no key or failure
      AI-->>R: LLMUnavailable (reason kept)
    end
    R->>DB: store the report only (not the transcript)
    R-->>L: one-page report
```

## 5. Data model

```mermaid
erDiagram
    STUDENTS ||--o{ CHECKINS : "checks in"
    SESSIONS ||--o{ CHECKINS : has
    SESSIONS ||--o{ QR_TICKETS : "one-time codes"
    SESSIONS ||--o{ PHOTO_CHECKS : has
    SESSIONS ||--o{ POLLS : has
    POLLS ||--|{ POLL_OPTIONS : has
    POLLS ||--o{ VOTES : receives
    POLL_OPTIONS ||--o{ VOTES : chosen
    SESSIONS ||--o{ COMMENTS : has
    SESSIONS ||--o{ LOST_SIGNALS : has
    STUDENTS {
      int id PK
      text name UK
    }
    SESSIONS {
      int id PK
      text title
      text mode "door or projector"
      text closed_at "NULL while open"
    }
    CHECKINS {
      int session_id FK
      int student_id FK
      text device_id
      text checked_in_at
    }
    QR_TICKETS {
      text token UK
      real created_at
      real used_at "NULL = not used yet"
      real retired_at "NULL = still on the screen"
    }
    PHOTO_CHECKS {
      int people_in_photo
      int checked_in
      text verdict
    }
    VOTES {
      int poll_id PK
      text device_id PK
    }
    LECTURE_REPORTS {
      text metrics_json
      text ai_json
    }
    CLASS_REPOS {
      text repo_key PK
      text stats_json
      text sketch_json
    }
    HOMEWORK_REVIEWS {
      text repo_key
      text requester
      real created_at
    }
```

**Rules enforced by the database itself** (so they hold even when two requests arrive at once):
`UNIQUE(session_id, student_id)` and `UNIQUE(session_id, device_id)` on check-ins; at most one
ticket on the screen per lecture (partial unique index on tickets not used and not retired); one vote per phone per poll (primary key);
one "I'm lost" row per phone (primary key).

## 6. Design patterns used

| Pattern | Where | Why |
|---|---|---|
| **Layered architecture** | routes → services → repositories → SQLite | Rules testable without a browser; SQL in one place |
| **Repository** | `repositories.py` | The attendance and class-channel services never write SQL; easy to change the database |
| **Strategy** | `PeopleDetector` (YOLO / fake), `LLMClient` (OpenAI / none / fake) | Swap the AI or the detector without touching the features; offline tests |
| **Application factory** | `create_app()` | Each test builds a fresh app with its own temporary database |
| **Dependency injection** | Clocks, detector, AI client, GitHub fetcher are passed in | Tests control time (codes after 20 s / 60 s, polls after 2 min) and stay offline |
| **Value objects** | Frozen dataclasses in `models.py` | Simple, immutable data passed between layers |
| **Adapter** | `ClassListReader`, `TranscriptParser` | Convert outside formats (Moodle Excel, Zoom VTT) into our model |

## 7. Design decisions

| # | Decision | Alternatives considered | Why |
|---|---|---|---|
| D1 | **One-time QR** (each code works for one scan) as the default check-in | Rotating QR (most other solutions), static QR, typed code, GPS | A rotating code can be photographed and used by anyone, unnoticed, for up to 60 s. A one-time code works for one person only, before the next scan (max 60 s), and a cheat is visible to the next student. The screen changes an idle code every 20 s; acceptance lasts 60 s because a real phone needs a few seconds (field test). Not impossible: the photo check covers the rest. Rotating QR kept as a one-click option for big classes (speed vs. security trade-off) |
| D2 | Count people with **YOLO locally at 1920 px** | Cloud multimodal LLM; face recognition | Measured on the lecturer's 21 photos: 640 px finds only a third; 1920 px finds real people only. LLMs miscount crowds. Local = free, offline, private. No faces stored |
| D3 | **Polling** for live updates | WebSockets | Simpler to build, test and explain; 0.5–3 s is fast enough for a class (the one-time QR screen polls every 0.5 s and gets the new QR in the same answer) |
| D4 | **Names only** from the class list | Emails, IDs, Google sign-in | The assignment excludes personal information; sign-in adds friction (KISS) |
| D5 | **Photo is a hint, the lecturer decides** | Automatically remove extra check-ins | Hidden people make the count slightly low; a false accusation is worse than a missed one |
| D6 | **Measure first, AI second** | Let the AI do everything | Exact numbers from our code; works without a key; small and cheap AI calls; AI output validated |
| D7 | **Token fingerprints** for copy detection | Raw text diff; AI embeddings | Renaming variables does not hide a copy (renamed copy 80 % vs. honest pairs ≤ 16 % on real data); free and offline |
| D8 | **Transcript, not video**, for the lecture report | Upload the video and transcribe it | Zoom already produces the transcript; 100 KB instead of 1 GB |
| D9 | **SQLite + server-rendered HTML** | PostgreSQL / Firebase; React | One file, no setup; a class of ~100 is a small load (WAL mode); every page is explainable |
| D10 | **Lecturer PIN** | Accounts, OAuth | One lecturer per class; KISS. Limitation documented |
| D11 | **Laptop + Cloudflare quick tunnel** for the live demo | Free hosting (Render, PythonAnywhere); same Wi-Fi only | Free hosting has 512 MB of memory, too little for the photo model; university Wi-Fi often blocks phone-to-laptop traffic. The tunnel gives an `https` address that works on mobile data, with no account. The app refuses to go online with a weak PIN or the default secret |
