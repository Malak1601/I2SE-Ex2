# Demo script: 5 minutes, live in class

Goal: the lecturer **sees with his own eyes** that check-in works and that a used code cannot be
shared, then sees every other feature once. Golden rule: show results, not code. Say what to
notice before each step.

## Before the lecture (also the day before)

- [ ] Start it online: `bash scripts/demo_online.sh`, then open the lecturer page through the
      printed `https://….trycloudflare.com` address. **Test with a real phone on mobile data**
      (iPhone and Android if possible). The address changes each time the script starts.
- [ ] `.env`: your own `LECTURER_PIN` and `SECRET_KEY`; `OPENAI_API_KEY` set and `flask check-ai` OK.
- [ ] The real class list is loaded (104 students + `Lecturer (demo)`).
- [ ] **Warm up the photo model:** do one photo check before class (the first one takes ~5 s).
- [ ] **Prepare in advance** (never wait for the AI live): one lecture report from a transcript,
      and the class profile (`build-class-profile`) plus one homework review.
- [ ] Ask one classmate to be the "cheater" in step 2.
- [ ] Browser zoom on the projector so the QR code and numbers are big.
- [ ] Backup: a screen recording of the whole flow.

## Timeline

| Time | What the class sees | Say |
|---|---|---|
| **0:00–0:30** Problem | Title slide / README | "Attendance on paper wastes time and is easy to fake. Most apps use a QR code that changes every few seconds, but a photo of it still works for a while. Ours is **OnceIn: scan once, you're in**." |
| **0:30–1:15** One-time QR | Start a lecture in **One-time QR** mode. **The cheater photographs the QR first.** Then the **lecturer scans it** and picks *Lecturer (demo)*. The code changes on screen: "✔ Code used. Next student!" | "Every code works for exactly one scan." |
| **1:15–1:45** Cheating test | The cheater's friend scans the photo → *"This code was already used."* Then scans the new code → works. | "A photo of a used code is useless. And if two phones scan at the same moment, the database lets exactly one in: we tested 100 at once." |
| **1:45–2:30** Whole class | **Switch to rotating QR (everyone at once)**. The class scans from their seats; the counter climbs. | "For a big hall, one click trades a bit of security for speed. The lecturer chooses." |
| **2:30–3:00** Photo check | Take a photo of the class → boxes on every person → "✔ numbers match" (or a warning). | "A local AI counts people; the photo is not saved. We measured 21 of your photos: the default setting misses two thirds of the class, so we analyse at full size." |
| **3:00–3:40** Class pulse | A quick poll "Did you understand this part?"; bars grow live; a few "😕 I'm lost" and an anonymous question appear. | "Anonymous, so shy students take part. The poll closes itself after 2 minutes: you asked us not to waste class time on phones." |
| **3:40–4:10** Lecture report | Open the prepared report: pace, filler words, the "בעצם בעצם" repetitions, talking share, 3 tips. | "A short report that helps the lecturer improve: what you asked for, unlike Zoom's summary." |
| **4:10–4:40** Homework review | The prepared review: Ex1 checklist, "README longer than 58% of the class", copy check. | "We measured all 54 Ex1 submissions. A copy with every variable renamed scores 80%; honest pairs at most 16%. No copies in this class." |
| **4:40–5:00** Close | **Close check-in → Download Excel** (Present/Absent for all 104). | "176 automated tests, 92% coverage; everything measured on your real data. Thank you!" |

## If something goes wrong

| Problem | What to do |
|---|---|
| Phones can't open the page | Switch to a phone hotspot, or play the backup recording |
| "QR code expired" | Normal: scan the code currently on the screen |
| "This phone was already used…" | Normal: one phone checks in one student per lecture |
| The photo check is slow | It's the first one (model loading): it was supposed to be warmed up; continue talking |
| No AI text in a report | Show the measurements: they don't need the AI. Explain "measure first, AI second" |

## Likely questions (short answers)

| Question | Answer |
|---|---|
| Why not a rotating QR like everyone? | Anyone can use a photo of it, unnoticed, for up to a minute. Ours works for one person, for seconds. Rotating is still available for big halls. |
| **So can't a student photograph a fresh code and send it before anyone scans?** | **Yes, and we say so.** The friend must scan before the next student does (seconds in a class, at most 60 s), only one person gets in, and it's visible: the next student sees "already used". The photo check then shows one check-in too many. No QR can stop a student from handing over their own phone either; that's why the photo check exists. |
| A student with two phones? | QR can't stop that; the photo check shows more check-ins than people, and the lecturer decides. |
| Why not face recognition? | Needs consent and a face database; you asked for simplicity. We store no faces. |
| Why only names, not emails? | The assignment says no personal information: we keep the minimum. |
| How accurate is the photo count? | We checked 142 people box by box: 98.6 % of boxes are real people, 97.9 % of people are found, off by at most one per photo. It misses people hidden behind others and once counted a face on a laptop screen. |
| What if the photo count is wrong? | It only warns, with a margin of 2 people or 10 %; it never removes anyone. |
| Why polling and not WebSockets? | Simpler to build, test and explain; 0.5–3 s is enough in a class. |
| How do you know the copy detector works? | We renamed all 601 names in a real submission: still 80%. Honest pairs: at most 16%. |
| Is the AI feedback reliable? | Numbers come from our code; the AI only writes text, is told files are data, and its answer is checked. |
