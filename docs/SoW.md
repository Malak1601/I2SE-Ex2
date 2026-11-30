# Statement of Work (SoW): OnceIn

| | |
|---|---|
| **Project** | OnceIn: a web-based teaching tool ("scan once, you're in") |
| **Course** | Introduction to Software Engineering (OOP/OOD), Ariel University: Ex2 |
| **Authors** | <bdi>מלאק חטיב</bdi>, <bdi>דוחא גבאלי</bdi> (with an AI pair programmer, as the assignment's "vibe coding" allows) |
| **Client** | The course lecturer, as the user and the grader |
| **Period** | 23/11/2026 to 30/11/2026 (Ex2 submission) |

## 1. Purpose

Online teaching tools are heavy and not built for what happens *inside* a lecture. The lecturer
asked for simple, LLM-ready tools for an in-person class, with **attendance as the main feature**.
OnceIn is one small web app: students use only their phone's browser, and the lecturer uses a
laptop connected to the projector.

## 2. Scope

### In scope (built and demonstrated)

| # | Feature | What is delivered |
|---|---|---|
| 1 | **Attendance** (main) | One-time QR (each code works for one scan) and rotating QR modes; one phone = one student; live counter; Excel/CSV export; reading the lecturer's Moodle class list; **photo check** (AI counts the people in a class photo and compares with the check-ins) |
| 2 | **Comments & suggestions** | Anonymous comments (live and after class); an "I'm lost" button the lecturer sees as a number |
| 3 | **On-the-spot polls** | One-click presets or custom polls; one vote per phone; closes by itself after 2 minutes |
| 4 | **Lecture report** | From a lecture transcript: pace, filler words, repeated words, silences, student participation; AI summary and 3 tips |
| 5 | **Homework review** | Ex1 checklist, anonymous comparison with the class, copy detection, AI feedback |

### Out of scope (by the assignment's guidelines or by choice)

- Integration with Moodle, Zoom or the university's personal-information system.
- Storing personal information: only student **names** are kept (no ID numbers or emails).
- Face recognition (the lecturer asked for simplicity; it needs consent and a face database).
- Native mobile apps (a web page works on every phone).
- User accounts: the lecturer uses a PIN; students are identified by name and phone.
- Processing lecture *video* or *audio*: we use the transcript Zoom already produces.
- Grading: the homework review gives feedback, never a grade.

## 3. Approach

- **Design first, KISS everywhere.** Each feature starts with the simplest version that works
  in a real class, then adds only what the measurements show is needed.
- **Find and compose rather than build from scratch** (as the assignment prefers): Flask (web),
  SQLite (database), `qrcode` (QR images), `openpyxl` (Excel), Ultralytics YOLO (people
  counting), OpenAI (text). Our own code is the glue and the rules.
- **Measure first, AI second.** Everything that can be measured exactly is computed by our code;
  the AI only writes text. The app works without an AI key.
- **Test with real data.** The lecturer's 104-student list, 21 class photos and 54 Ex1
  repositories were used to choose settings (see the [tools report](tools_report.md)).

## 4. Deliverables (the assignment's To-Do list)

| To-Do | Deliverable | Where |
|---|---|---|
| 1 | Repository, problem and scope | [README](../README.md) |
| 2 | Submission through the course form | Repository link |
| 3 | Tools report, tested in real life | [tools_report.md](tools_report.md) |
| 4 | Statement of Work | This document |
| 5 | Software Requirements Specification | [SRS.md](SRS.md) |
| 6 | Main use cases (client stories) | [use_cases.md](use_cases.md) |
| 7 | Main software components | [design.md §1–2](design.md) |
| 8 | Class and sequence diagrams | [design.md §3–5](design.md) |
| 9 | Testing strategy, per class | [testing_strategy.md](testing_strategy.md) |
| 10 | Demo web application | `app/` (run instructions in the README) |
| 11 | Demo in class | [demo_script.md](demo_script.md) |
| 12 | Conclusion | [conclusion.md](conclusion.md) |

## 5. Milestones

| Milestone | Content | Status |
|---|---|---|
| M1 | Attendance core: rotating QR, check-in rules, live counter, export | ✅ |
| M2 | One-time QR mode (our main idea), mode switch, real class list | ✅ |
| M3 | Photo check (YOLO), measured on the lecturer's 21 photos | ✅ |
| M4 | Live class channel: polls, comments, "I'm lost" | ✅ |
| M5 | Lecture report and homework review, measured on 54 real repositories | ✅ |
| M6 | Design documents, field test on real phones, submission | ✅ documents and field test; demo in class |

## 6. Acceptance criteria

1. In class, students check in from their own phones by scanning a QR code, in under 10 seconds each.
2. A photo of a one-time QR code that was already used is refused.
3. The lecturer downloads an Excel file with every student marked Present or Absent.
4. A class photo is counted and compared with the check-ins in a few seconds.
5. A poll, a comment and an "I'm lost" press from a phone appear on the lecturer's screen within 3 seconds.
6. A lecture transcript produces a one-page report; a GitHub link produces a review compared with the class.
7. All automated tests pass.

## 7. Risks and how they are handled

| Risk | Impact | Mitigation |
|---|---|---|
| Phones cannot reach the laptop on university Wi-Fi | Demo fails | Cloudflare tunnel: an https address that works on mobile data (tested from outside); recorded backup video |
| One-time QR creates a queue in a big class | Slow check-in | Switch to rotating QR with one click |
| The photo under-counts hidden people | False alarms | A margin (at least 2 people or 10 %); the result is only a hint for the lecturer |
| No AI key or no credit | No AI text | Every feature works without AI; measurements still shown |
| AI writes something wrong | Misleading feedback | Shown as "AI text can be wrong"; measurements come from our code; answers are checked and trimmed |
| Real student data leaks to GitHub | Privacy breach | Real data lives in the git-ignored `private/`; a scan for real names and emails runs before each commit |
| A student's repository contains harmful code | Security | Repositories are read in memory and never run |
