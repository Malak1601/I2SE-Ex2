# Demo script: attendance (about 4 minutes)

Goal: let the lecturer **see with his own eyes** that check-in works and that a
one-time QR code cannot be shared. Everything is shown on the projector, so no screen
at the door is needed.

## Before the lecture (do this the day before as well)

- [ ] The app is reachable from phones (deployed online, or the laptop and phones are on
      the same Wi-Fi / phone hotspot). **Test with your own phone.**
- [ ] `LECTURER_PIN` and `SECRET_KEY` are set to your own values (not the defaults).
- [ ] The real class list is loaded, plus the `Lecturer (demo)` entry for the lecturer.
- [ ] Phone brightness and projector: the QR code scans from the back rows.
- [ ] Backup: a short screen recording of the whole flow, in case the Wi-Fi fails.
- [ ] Ask one classmate in advance to be the "cheater" in step 2.

## Step 1: the lecturer checks in (≈ 30 s)

1. Log in, type a title (e.g. "Ex2 demo"), choose **One-time QR**, click **Start & show QR**.
2. Before anyone scans, the "cheater" classmate **takes a photo** of the QR code on the
   projector and sends it to a friend (WhatsApp, or just shows it on their screen).
3. Ask the **lecturer** to scan the QR code with his phone and choose **Lecturer (demo)**.
4. Point at the projector: the code **changed immediately** and flashed
   *"✔ Code used. Next student!"*. The counter shows **1**.

> Say: "Every code works for exactly one scan. The moment someone uses it, it's gone."

## Step 2: the cheating test (≈ 30 s), the key moment

1. The friend scans the **photo** of the old code.
2. Their phone shows: *"This code was already used (each code works once)."*
3. They scan the **new** code on the projector, and it works.

> Say: "Sending a photo of the code to someone at home is useless. By the time they
> open it, it's already been used. Most attendance apps use a code that changes every
> few seconds, and that still leaves a window for sharing. Ours doesn't."

## Step 3: the whole class at once (≈ 1–2 min)

1. Click **Switch to rotating QR (everyone at once)**.
2. Everyone scans from their seat and picks their name.
3. The counter climbs live: 5… 12… 25…

> Say: "For a large hall the lecturer can switch to a rotating code, so everyone checks
> in at once. It's a trade-off between security and speed, and the lecturer chooses."

## Step 4: the spreadsheet (≈ 20 s)

1. Click **Close check-in** (show that a late scan is now refused, if there is time).
2. Click **Download Excel**: every student is listed as Present or Absent with the time.

## If something goes wrong

| Problem | What to do |
|---|---|
| Phones can't open the page | Switch the laptop to a phone hotspot, or play the backup recording |
| A student sees "QR code expired" | Normal: scan the code currently on the screen |
| "This phone was already used…" | Normal: one phone checks in one student per lecture |
| A student's name is missing | They tell you their name, you check after class (and fix the list) |
