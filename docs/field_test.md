# Field test with real phones

Automated tests and the 100-phone load test use simulated phones. This sheet records the test with
**real phones in a real room**, which only people can do. Fill it in during the rehearsal and keep it
in the repository as evidence.

**Date:** 27/11/2026 **Place:** rehearsal outside the lecture hall (laptop screen, not the projector) **Phones:** 2 (Android, iPhone), on mobile data, through the online tunnel

## Setup

1. Set a strong `LECTURER_PIN` and `SECRET_KEY` in `.env` (the app refuses to go online otherwise).
2. `bash scripts/demo_online.sh` and note the `https://….trycloudflare.com` address.
3. Open the lecturer page **through that address** on the laptop; show it on the projector or a big screen.
4. Each tester uses their **own phone**, ideally on **mobile data** (not the laptop's Wi-Fi).

## Tests

Mark ✅ / ❌ and write the time with a stopwatch where asked.

| # | Test | How | Phone (model, iOS/Android) | Result | Time / notes |
|---|---|---|---|---|---|
| T1 | Scan from the **front row** | One-time QR, normal camera app | Android | ✅ (close range, laptop screen) | page opened → checked in 9 s later (most of it finding the name) |
| T2 | Scan from the **middle** of the room (~8 m) | One-time QR | — | ⏳ not yet: planned in the lecture hall before the demo | |
| T3 | Scan from the **back row** (~15 m) | Rotating QR on the projector | — | ⏳ not yet: planned in the lecture hall before the demo | |
| T4 | **iPhone** camera opens the link | Built-in camera | iPhone (tester) | ✅ | check-in and the name list appeared quickly |
| T5 | **Android** camera opens the link | Built-in camera or Google Lens | Android (lecturer's phone) | ✅ | |
| T6 | **Mobile data** works (Wi-Fi off) | Any test above | Android (lecturer's phone) | ✅ (2nd try; 1st try found the bug below) | the "4G" icon is visible in [the T9 screenshot](#screenshots) |
| T7 | The QR **changes on screen** after each scan | Watch the screen while a tester scans | — | ✅ | new code ready on the server 0.1–0.7 s after the scan; after the fixes below, the green "Code used" flash appears only after a real scan ([screenshot](#screenshots)) |
| T8 | **Photo of a used code** is refused | A tester scans a photo of a code that was already used | — | ⏳ not yet with a real photo (checked by automated tests) | |
| T9 | **One phone, two students** is refused | The same phone tries a second name | Android (lecturer's phone) | ✅ | "This phone was already used to check in …" ([screenshot](#screenshots)) |
| T10 | **Hebrew names** look right and the search finds them | Type part of a name | iPhone, Android | ✅ | names appear quickly |
| T11 | **Class page**: vote in a poll, send a comment, press "I'm lost" | After check-in | — | ⏳ not yet on real phones (checked by automated tests) | |
| T12 | **Photo check** on a live photo of the testers | Lecturer taps "Count people" | — | ⏳ not yet live (measured on the lecturer's 21 photos instead) | |
| T13 | **Excel download** opens with the right names marked Present | Close check-in → Download Excel | — | ⏳ not yet: planned in the lecture hall before the demo | |
| T14 | **Time for all testers** to check in (rotating QR, all at once) | Stopwatch from "scan now" to the last check-in | — | ⏳ not yet with real people (load test: 100 simulated phones in 4.3 s) | |

## Screenshots

**T9: one phone cannot check in a second student** (Android, mobile data: note "4G" at the top,
through the online tunnel, 27/11/2026 02:01). The phone had checked in its owner; trying again
shows who it was already used for, and nothing is recorded.

<img src="field_test/T9_one_phone_two_students.jpg" alt="Phone screen: Not checked in. This phone was already used to check in (the owner's name)" width="300">

**T7: the lecturer's screen right after a real scan** (27/11/2026 02:31, after the fixes below; the
database shows a real scan at 02:30:57). The card turns green, says "✔ Code used. Next student!"
and already shows the next code. The QR in the picture expired long ago (codes are valid ≤ 60 s).

<img src="field_test/T7_lecturer_screen_code_used.png" alt="Lecturer screen: One-time QR, Scan to check in, Code used. Next student! and a new QR code" width="420">

## Problems found and what we changed

| Problem | Change |
|---|---|
| **First real-phone scan (27/11/2026, mobile data, one-time QR): "This code was already used", although nobody else had scanned.** The database showed the code had been *replaced on the screen* (after 20 s unscanned) during the seconds the phone needed to open the link (camera → tap → browser → internet), and the message was wrong ("used" instead of "expired"). A second, quicker try worked. | The screen still changes an idle code every 20 s, but a code that a phone already read is **accepted for up to 60 s** after it appeared, if nobody used it. Refusals now say why: "already used" (someone was first) or "no longer valid" (too old). New tests: `test_slow_phone_can_still_use_a_code_that_just_left_the_screen`, `test_slow_phone_checks_in_and_messages_say_what_happened`. |
| **The new code took a moment to appear on the screen after each scan.** The server had the new code within 0.1–0.7 s; the rest was the screen waiting up to 1 s for its next check and then two round trips through the internet tunnel (~0.2 s each: status, then the QR picture). | The one-time QR screen now checks every 0.5 s, and the status answer carries the new QR picture (one round trip). Expected: ~0.5 s from scan to new code. New test: `test_status_sends_the_new_qr_picture_only_when_the_code_changed`. |
| **The screen said "✔ Code used. Next student!" every 20 s although nobody had scanned.** The idle code was correctly replaced every 20 s, but the page showed the message on *any* code change. | The status now reports how many codes phones actually used (`scans`); the message appears only when that number goes up, and an idle code changes silently. New tests: `test_code_used_message_only_after_a_real_scan`, `test_rotating_mode_has_no_scan_count`. |

## Conclusion of the field test

Check-in worked on both real phones (Android and iPhone), on mobile data, through the public address: 7 of the 14 checks passed, and the remaining ones (distance in the lecture hall, photo of a used code, class page, live photo check, Excel, the whole group at once) are planned for the rehearsal in the hall; until then they are covered by the automated tests, the load test and the photo measurements. Most importantly, the real phones found **three problems no automated test had caught** (a code expiring while a phone opened the page, a slow code change on screen, and a "Code used" message with nobody scanning); all three were fixed and covered by new tests the same night.
