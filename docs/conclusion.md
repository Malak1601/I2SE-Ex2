# Conclusion: OnceIn

## What we built

A KISS web app for in-person lectures that covers all five requested features:

| Feature | Result |
|---|---|
| 1. Attendance (main) | One-time QR check-in (a used code cannot be shared), rotating QR for big halls, one phone = one student, live counter, Excel/CSV export, real Moodle class list (names only), photo check with a local AI |
| 2. Comments | Anonymous questions and suggestions (live and after class); "I'm lost" meter |
| 3. Polls | One-click or custom; one vote per phone; closes itself after 2 minutes |
| 4. Lecture report | Pace, filler words, repetitions, silences, talking share + AI summary and 3 tips |
| 5. Homework review | Ex1 checklist, anonymous class comparison, copy detection, AI feedback |

## Results, measured on the lecturer's real data

- **Check-in (load test, `scripts/load_test_checkin.py`):** 100 phones checking in at the same
  moment → 100/100 recorded, the counter showed exactly 100, all done in 4.3 s (slowest 2.5 s).
  100 phones scanning the same one-time code at once → exactly 1 accepted, 99 refused.
- **Photo check (21 class photos):** YOLO at its default size found about a third of the students;
  at full size (1920 px), checked box by box on 4 photos (142 people): precision 98.6 %,
  recall 97.9 %, count off by at most one person per photo; about 1.5 s per photo.
- **Class list:** the 104-student Moodle export was read as is; no email was stored.
- **Homework (54 Ex1 repositories):** all measured (16 needed the text-only fallback because
  students committed data and videos). Most of the class met the Ex1 checklist (87–100 % per item).
  No pair shared more than 16 % of its code, while a real submission with all 601 names renamed
  still scored 80 %: the class shows no copying.
- **AI (live, `gpt-5.4-mini`):** a Hebrew lecture report with tips based on our measurements in
  4.9 s; a homework review naming real files with concrete fixes in 8.7 s.
- **Quality:** 180 automated tests, 93 % line coverage, all offline.

## What worked well

- **Our main idea, the one-time QR,** shrinks the "photo sent home" window that rotating codes
  leave (up to a minute, unnoticed) to a few seconds, and makes the attempt visible, with a
  database rule that stays correct even when phones race.
- **Measuring on real data changed our design:** the photo image size, the large-repository
  fallback, and the copy-detection threshold all came from measurements, not guesses.
- **"Measure first, AI second":** every feature works without an AI key, the numbers are exact,
  and AI calls are small and cheap.
- **Small, layered code** made each rule easy to test; testing found ten real bugs, two of them only in the real-phone field test (two
  time-boundary bugs, a Python naming trap, a speaker-name rule, a stale cached review,
  command-line tools that only worked through the `flask` command, a phone cookie not marked
  secure behind the tunnel, a missing requirement, a one-time code that expired while a
  real phone was still opening the page, and a "Code used" message shown when nobody had scanned).
  A final review found two more: the demo entry appeared in the attendance file, and an oddly
  shaped AI answer could crash a report.

## Limitations (honest)

- The one-time QR does not make sharing impossible: a code photographed before anyone scans it
  works for the first person who uses it, within seconds. It is visible (the next student sees
  "already used") and the photo check catches the extra check-in.
- A student with two phones can still check in a friend; the photo check reveals it, but only as a hint.
- The photo slightly under-counts people hidden behind others (handled with a margin).
- The lecturer login is a single PIN; there are no user accounts.
- The AI-written parts depend on an OpenAI key and can be wrong; they are labelled as such.
- The lecture report reads the transcript, so it cannot judge audio quality.
- The homework checklist uses simple signals in the files; "not found" may mean "not visible".

## What we would do next

1. Field-test the QR from the back row with several phone models, and measure check-in time per student.
2. Let the lecturer publish the lecture summary to the students' class page.
3. Show "tap your seat on the photo" when the photo check finds more check-ins than people.
4. Use a permanent address (a named Cloudflare tunnel or a paid host) instead of the demo's random one.

## What we learned

- The simplest design that is **measured** beats a complex one that is assumed.
- Edge cases (two scans at the same moment, a code exactly 20 s old, messy links typed by real
  students) are where most of the engineering is.
- Privacy is a design decision, not an afterthought: store the minimum, keep real data out of git,
  and never run untrusted code.
