# Use cases (client stories): OnceIn

## Overview

```mermaid
flowchart LR
    S(("👤 Student"))
    L(("👤 Lecturer"))
    AI[["OpenAI (optional)"]]
    GH[["GitHub"]]

    subgraph OnceIn
      UC1(["UC-1 Start a lecture"])
      UC2(["UC-2 Check in with a one-time QR"])
      UC3(["UC-3 Check in with a rotating QR"])
      UC4(["UC-4 Check the class with a photo"])
      UC5(["UC-5 Export attendance"])
      UC6(["UC-6 Say I'm lost"])
      UC7(["UC-7 Send a comment"])
      UC8(["UC-8 Run a poll / vote"])
      UC9(["UC-9 Get a lecture report"])
      UC10(["UC-10 Review homework"])
      UC11(["UC-11 Find possible copies"])
      UC12(["UC-12 Load the class list and submissions"])
    end

    L --- UC1 & UC4 & UC5 & UC8 & UC9 & UC10 & UC11 & UC12
    S --- UC2 & UC3 & UC6 & UC7 & UC8 & UC10
    UC9 -.-> AI
    UC10 -.-> AI
    UC10 -.-> GH
    UC12 -.-> GH
```

## Client stories

| # | As a… | I want to… | So that… |
|---|---|---|---|
| CS-1 | student | check in by scanning one QR code and tapping my name | I don't waste class time or install anything |
| CS-2 | lecturer | know that a photo of the QR sent home is worth seconds at most, and gets noticed | attendance means the student was really in the room |
| CS-3 | lecturer | see how many people are really in the room | I notice friends checking in for absent students |
| CS-4 | lecturer | download an Excel sheet of the attendance | I keep records without typing |
| CS-5 | shy student | say I'm lost without anyone knowing it's me | the lecturer slows down and I'm not embarrassed |
| CS-6 | lecturer | ask the class a quick question and see the answers in seconds | I know whether to move on |
| CS-7 | lecturer | get a short, honest report about my lecture | I improve my teaching without reading a long document |
| CS-8 | student | get feedback on my homework and see where I stand in the class | I know what to improve before the deadline |
| CS-9 | lecturer | see which submissions share a lot of code | I can look into possible copying |

---

## UC-1 Start a lecture
**Actor:** Lecturer. **Precondition:** logged in with the PIN.

1. The lecturer types a title and chooses a check-in mode (one-time QR is the default).
2. The system creates the lecture and opens its live page: QR code, counter, class pulse, photo check.

**Alternative:** 2a. The title is empty → the system names it "Lecture <date>".

## UC-2 Check in with a one-time QR (main scenario)
**Actor:** Student. **Precondition:** the lecture is open in one-time QR mode.

1. The screen (projector, or a tablet at the door) shows a QR code.
2. The student scans it with the phone camera; the page opens.
3. The system **uses up** the code and the screen shows a new one with "✔ Code used. Next student!".
4. The student finds their name (search box) and taps **I'm here**.
5. The system records the check-in and shows "You're checked in ✔" with a link to the class page.
6. The lecturer's counter and list update within about a second.

**Alternatives**
- 2a. The code was already used (e.g. a photo sent to a friend) → "This code was already used. Scan the new code on the screen."
- 2a'. A friend at home scanned a photo of this code a moment earlier → the friend got in; the student in class sees 2a and scans the next code (the attempt is visible; see the photo check).
- 2b. Two phones scan the same code at the same moment → exactly one continues; the other sees 2a.
- 2c. The code waited 20 s unscanned → the screen shows a new one; the old one is still accepted (if unused) until 60 s after it appeared, then "no longer valid".
- 2d. The phone is slow and the screen changed while the page was opening → still accepted (2c).
- 4a. The student takes longer → the scan gives a 5-minute pass; refreshing the page keeps it.
- 5a. The student already checked in → "… is already checked in."
- 5b. This phone already checked in someone else → "This phone was already used to check in …".
- 5c. Check-in was closed meanwhile → "Check-in for this lecture is closed."

## UC-3 Check in with a rotating QR
Like UC-2, but the code changes every 30 seconds and many students scan the same code at once.
Used for a big class (the lecturer switches modes with one click).

**Alternative:** 2a. The code changed while scanning → the previous code is still accepted.

## UC-4 Check the class with a photo
**Actor:** Lecturer. **Precondition:** a lecture exists.

1. The lecturer taps **Count people** and takes (or chooses) a photo of the class.
2. The system finds the people (YOLO, on the lecturer's computer) and compares with the check-ins.
3. The system shows the photo with numbered boxes and one of:
   ✔ numbers match · ⚠ more check-ins than people · ℹ more people than check-ins.
4. Only the two numbers are kept; the photo is discarded.

**Alternatives:** 1a. Not a photo / too large → message. 2a. The AI library is missing → message; nothing else is affected.

## UC-5 Export attendance
**Actor:** Lecturer. 1. Taps **Download Excel** (or CSV). 2. Gets every student with Present/Absent and the time.

## UC-6 Say "I'm lost"
**Actor:** Student. **Precondition:** checked in from this phone; the lecture is open.

1. The student taps **😕 I'm lost**.
2. The lecturer's meter shows how many phones pressed it in the last 5 minutes (never who).
3. Later the student taps **🙂 I understand now**, and the count goes down.

**Alternative:** 1a. The phone did not check in → "Check in first."

## UC-7 Send a comment
**Actor:** Student. **Precondition:** checked in from this phone (the lecture may already be over).

1. The student writes a question or suggestion and taps **Send**.
2. The lecturer sees the text and time, without the name.

**Alternatives:** 1a. Empty or over 500 characters → message. 1b. Another comment within 15 s → "Please wait a few seconds."

## UC-8 Run a poll and vote
**Actors:** Lecturer, Students.

1. The lecturer taps a quick poll (e.g. "Did you understand this part?") or writes one with 2–4 answers.
2. Students' class pages show the question and buttons (within 3 seconds).
3. Each student votes once; the lecturer sees the bars grow live.
4. After 2 minutes (or when the lecturer closes it) students see the results.

**Alternatives:** 1a. Invalid poll (1 answer, duplicates, no question) → message. 3a. Second vote → refused. 3b. Vote after closing → refused.

## UC-9 Get a lecture report
**Actor:** Lecturer. **Precondition:** a transcript of the recording (Zoom: *Audio transcript*, .vtt).

1. The lecturer uploads the transcript with a title.
2. The system measures pace, filler words, repeated words, silences and student participation.
3. If an AI key is set, the AI writes a student summary with chapters, 3 tips and language notes.
4. The system shows a one-page report; the transcript is discarded.

**Alternatives:** 1a. Wrong file type / no captions / empty → message. 3a. No key or AI failure → report with measurements and the reason.

## UC-10 Review homework
**Actors:** Student or Lecturer; GitHub; OpenAI (optional).

1. The user pastes a GitHub link.
2. The system cleans the link, downloads the repository (in memory, never run) and measures it.
3. The system compares it with the class profile (other submissions only).
4. If an AI key is set, the AI writes a summary, strengths, issues with fixes, next steps.
5. The system shows the review. Students see an anonymous comparison; the lecturer also sees which submission is similar.

**Alternatives:** 1a. Not a GitHub repository link → message. 2a. Private or missing → message. 2b. Very large repository → only text files are downloaded. 2c. Reviewed in the last hour → the same review is shown. 2d. More than 5 new reviews in an hour → "try again later".

## UC-11 Find possible copies
**Actor:** Lecturer. 1. Opens **Homework**. 2. Sees all pairs of submissions that share 50 % or more of their code (or "no pair").

## UC-12 Load the class list and the submissions
**Actor:** Lecturer (once per course / assignment).

1. Puts the Moodle export in `private/class_list.xlsx`; it loads at the next start (names only).
2. Runs `flask --app app build-class-profile links.txt` with the form export of repository links.
3. The system downloads and measures each submission and reports which failed and why.
