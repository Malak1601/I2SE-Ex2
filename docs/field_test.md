# Field test with real phones

Automated tests and the 100-phone load test use simulated phones. This sheet records the test with
**real phones in a real room**, which only people can do. Fill it in during the rehearsal and keep it
in the repository as evidence.

**Date:** ____________ **Place:** ____________ **Testers:** ____ people

## Setup

1. Set a strong `LECTURER_PIN` and `SECRET_KEY` in `.env` (the app refuses to go online otherwise).
2. `bash scripts/demo_online.sh` and note the `https://….trycloudflare.com` address.
3. Open the lecturer page **through that address** on the laptop; show it on the projector or a big screen.
4. Each tester uses their **own phone**, ideally on **mobile data** (not the laptop's Wi-Fi).

## Tests

Mark ✅ / ❌ and write the time with a stopwatch where asked.

| # | Test | How | Phone (model, iOS/Android) | Result | Time / notes |
|---|---|---|---|---|---|
| T1 | Scan from the **front row** | One-time QR, normal camera app | | | seconds from scan to "checked in": |
| T2 | Scan from the **middle** of the room (~8 m) | One-time QR | | | |
| T3 | Scan from the **back row** (~15 m) | Rotating QR on the projector | | | |
| T4 | **iPhone** camera opens the link | Built-in camera | | | |
| T5 | **Android** camera opens the link | Built-in camera or Google Lens | | | |
| T6 | **Mobile data** works (Wi-Fi off) | Any test above | | | |
| T7 | The QR **changes on screen** after each scan | Watch the screen while a tester scans | — | | seconds until the new code: |
| T8 | **Photo of a used code** is refused | A tester scans a photo of a code that was already used | | | message shown: |
| T9 | **One phone, two students** is refused | The same phone tries a second name | | | |
| T10 | **Hebrew names** look right and the search finds them | Type part of a name | | | |
| T11 | **Class page**: vote in a poll, send a comment, press "I'm lost" | After check-in | | | seconds until the lecturer sees it: |
| T12 | **Photo check** on a live photo of the testers | Lecturer taps "Count people" | — | | people counted vs. real: |
| T13 | **Excel download** opens with the right names marked Present | Close check-in → Download Excel | — | | |
| T14 | **Time for all testers** to check in (rotating QR, all at once) | Stopwatch from "scan now" to the last check-in | — | | total seconds: |

## Problems found and what we changed

| Problem | Change |
|---|---|
| | |

## Conclusion of the field test

*(2–3 sentences: did it work on every phone? anything to change before the demo?)*
