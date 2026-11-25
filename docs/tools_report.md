# Tools report (in progress)

The assignment asks us to *test every suggested tool in real life*. Each section below
records what we tried, on what data, what we measured, and what we decided.

## 1. Counting people in a class photo

**Need.** Feature 1 asks for "a simple and efficient method (e.g., shooting a photo and
performing an automatic student count)". The count is compared with the number of
check-ins, to catch students who checked in for absent friends.

**Data.** The lecturer's 21 class photos (2000×1500, wide-angle, several different lectures
in the same hall). They show real students, so they are kept out of the repository.

**Candidates.**

| Tool | Runs where | Cost | Privacy |
|---|---|---|---|
| **YOLO (Ultralytics), person class** | On the lecturer's laptop | Free | Photo never leaves the computer |
| Multimodal LLM ("how many people?") | Cloud API | Paid per call | Photo of students sent to a company |
| Face recognition | Either | — | Rejected: needs a face database and consent; the lecturer asked for simplicity |

LLMs are strong at describing images but weak at counting many small objects; another
team measured a cloud LLM on these same photos and got one result of 93 for a photo
with about 31 people. A dedicated object detector is the right tool for counting.

**Experiment** (`scripts/benchmark_headcount.py`, laptop CPU, 21 photos): 6 YOLO models ×
image sizes 640 / 1280 / 1920. Average people found per photo and time per photo:

| Model | 640 px | 1280 px | 1920 px |
|---|---|---|---|
| yolo11n | 13 · 0.06 s | 30 · 0.26 s | — |
| yolo11s | 14 · 0.12 s | 32 · 0.50 s | 38 · 1.2 s |
| yolo11m | 15 · 0.27 s | 34 · 1.06 s | — |
| yolo26n | 10 · 0.08 s | 27 · 0.19 s | — |
| **yolo26s** | 16 · 0.13 s | 34 · 0.43 s | **38 · 1.4 s** |
| yolo26m | 16 · 0.30 s | 36 · 1.32 s | 38 · 2.9 s |

**What we learned.**
1. **Image size matters far more than model size.** YOLO's default (640 px) shrinks the
   photo so much that students in the back rows are a few pixels tall: every model found
   only about a third of the class. At 1920 px the counts more than double.
2. **The extra detections are real people.** We drew the boxes on several photos and checked
   them by eye: almost every box is on a person (no chairs, bags or laptop screens); the
   misses are people mostly hidden behind others in the back rows.
3. Above 1920 px, the larger `m` model gives the same counts at twice the time.

**Decision.** `yolo26s` at 1920 px, confidence 0.25: about 1.5 s per photo on a laptop
(≈5 s for the very first photo, while the model loads). Free, offline, and private.

**Limits (stated honestly).** People fully hidden behind others cannot be counted by any
camera, so the photo slightly *under*-counts. The comparison therefore allows a margin
(at least 2 people or 10 %), and the result is only a hint: nobody is removed
automatically; the lecturer decides.
