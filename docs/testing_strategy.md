# Testing strategy: OnceIn

## 1. Goals

1. Every rule in the [SRS](SRS.md), including the **edge cases** (§5), is checked automatically.
2. Tests are **fast, offline and free**: no internet, no AI bill, no real student data.
3. Choices that depend on the real world (photo counting, copy detection) are **measured on
   the lecturer's real data**, not guessed.
4. The demo is rehearsed on **real phones** before class.

## 2. Test levels

| Level | What | Tools | When |
|---|---|---|---|
| **Unit** | One class at a time, with controlled time and fake dependencies | `pytest` | Every change |
| **Integration (HTTP)** | Full flows through the web routes with a temporary database: scan → check-in → status → export; poll; review | Flask test client | Every change |
| **Continuous integration** | All tests on a clean machine after every push, without the YOLO library (proves the app works without it) | GitHub Actions (`.github/workflows/tests.yml`) | Every push |
| **Load / concurrency** | 100 simulated phones (own cookies each) checking in at the same instant while the lecturer page polls; 100 phones scanning the same one-time code | `scripts/load_test_checkin.py` against the real Waitress server | Before the demo |
| **Real-data experiments** | YOLO settings on 21 class photos; copy detection on 54 real repositories | `scripts/benchmark_headcount.py`, `flask build-class-profile` | When choosing settings |
| **Online (through the tunnel)** | The real public `https` address from outside: login, QR content, phone check-in, a friend's photo refused, class page, http→https | `scripts/demo_online.sh` + `curl` | Before the demo |
| **Manual / demo rehearsal** | Real phones (iPhone + Android), projector distance, network | [demo_script.md](demo_script.md) checklist | Before class |

## 3. Test doubles (fakes)

| Fake | Replaces | Why |
|---|---|---|
| `FakeClock` / `Clock` (a number we move by hand) | `time.time` | Test "replaced after 20 s, accepted until 60 s", "closes after 2 min", "fades after 5 min" instantly and exactly at the boundary |
| `FakeDetector` | `YoloPeopleDetector` | Tests don't need the 1.5 GB AI library; we choose how many people it "sees" |
| `FakeLLM` (records prompts, can fail) | `OpenAIClient` | No internet, no cost; lets us check what is sent and how failures are handled |
| `FakeFetcher` | `RepoFetcher` (GitHub) | Offline; any repository content, including copies |
| Temporary database | `instance/…sqlite3` | Every test starts clean (`tmp_path`) |

Each test app also sets `OPENAI_API_KEY = None`, so tests can never use a real key.

## 4. Tests per class

Total: **180 tests**, all passing, in under a minute.

| Class / unit (component) | Test file | Tests | What is checked |
|---|---|---|---|
| `QRTokenService` | `test_token_service.py` | 10 | Valid now and in the previous window; expires after 2 windows; changes every window; bound to the lecture and the secret; garbage refused |
| `OneTimeTicketService` + `TicketRepository` | `test_ticket_service.py` | 14 | Same code until used; **works once** (also after leaving the screen); new code after a scan; replaced on screen at 20 s; **a slow phone still gets in**; accepted at 59 s, expired at 60 s; the refusal reason (used / expired / unknown); bound to its lecture; one code on screen (database rule); old databases upgraded |
| `AttendanceService` | `test_attendance_service.py` | 10 | Check-in; no double check-in; one phone = one student; same phone in another lecture is fine; closed lecture; unknown lecture/student; report includes absent students; the demo entry is left out of the report |
| `AttendanceExporter` | `test_export_service.py` | 2 | CSV with BOM and Hebrew names; Excel content and header |
| `ClassListReader` + startup loading | `test_class_list.py` | 11 | Moodle export (Hebrew/English columns, missing cells); emails never returned; plain CSV; spaces/repeats/blank rows; clear errors; loads once, never duplicates, waits for a missing file |
| `HeadcountService`, `compare()` | `test_headcount_service.py` | 20 | Counting with a fake detector; phone rotation; non-photos and huge images refused; the three verdicts and the margin; the photo is **never written to disk**; missing AI library; lecturer only |
| `PollService`, `FeedbackService` | `test_live_class.py` | 29 | One vote per phone; checked-in phones only; auto-close at 2 min; a new poll closes the old one; invalid polls; comments anonymous, rate-limited, accepted after class; "I'm lost" counts once per phone and fades at 5 min; full flow through the pages; results hidden until close; HTML shown as text |
| `TranscriptParser`, `LectureAnalyzer`, `LectureReportService` | `test_lecture_report.py` | 26 | VTT with speakers, SRT, TXT, old Hebrew encoding, bad files; pace and fast segments; the 3 planted stutters; Hebrew fillers not matched inside longer words; long silences; lecturer vs. students; AI answer trimmed, a badly shaped AI answer does not crash; works without AI and when AI fails; transcript not stored |
| `parse_repo_link`, `RepoFetcher`, `fingerprint`, `RepoAnalyzer`, `ClassProfile`, `HomeworkReviewService` | `test_homework.py` | 34 | Real messy link patterns; non-repository links; zip limits (binaries, skipped folders, huge files); text-only fallback; **renamed copy detected**, different code not, comments ignored; Ex1 checklist; comparison excludes the repo itself; AI never sees who is similar; a badly shaped AI answer does not crash; 1-hour reuse; 5 per hour; students never see other students' links; rebuilding the class profile clears saved reviews |
| Routes (lecturer + student) | `test_routes.py` | 24 | Login required; wrong PIN; no redirect to other sites; QR is an SVG; full check-in flow and export; the demo entry is not in the total or the export; invalid/expired token; submit without scan; friend from the same phone; closed lecture; 404s; one-time QR mode; mode switch; behind a tunnel the QR uses https; secure phone cookie on https; unsafe settings refused online; the honest limit of the one-time QR (a friend who scans first gets in once, the next student notices); a slow phone gets in and refusals say "used" or "no longer valid" |

## 5. Coverage

Measured with `pytest --cov=app`: **93 % of all lines**.

| Module | Coverage | Note |
|---|---|---|
| `ticket_service.py`, `token_service.py`, `export_service.py`, `models.py`, `config.py`, `services/__init__.py` | 100 % | |
| `lecture_report_service.py` | 99 % | |
| `repositories.py`, `class_list.py` | 98 % | |
| `live_class_service.py` | 97 % | |
| `app/__init__.py`, `routes/student.py` | 96 % | |
| `routes/lecturer.py` | 95 % | |
| `homework_service.py` | 92 % | |
| `attendance_service.py` | 91 % | |
| `headcount_service.py` | 89 % | The real YOLO model is checked by the benchmark, not unit tests |
| `llm.py` | 57 % | The real OpenAI call needs a key: checked with `flask check-ai` |
| `db.py` | 78 % | Command-line tools: run on real data (54 repositories, the class list) |

## 6. Real-data experiments (summary; details in the [tools report](tools_report.md))

| Experiment | Data | Result | Decision |
|---|---|---|---|
| YOLO model × image size | Lecturer's 21 class photos | 640 px finds about a third of the students; 1920 px finds real people only | `yolo26s` at 1920 px (~1.5 s/photo) |
| Counting accuracy, box by box | 4 photos, 142 people, every box checked zoomed in | Precision 98.6 %, recall 97.9 %, count off by at most 1 per photo | Margin of 2 people / 10 % is safe |
| Real phones (field test) | Android + iPhone on mobile data, through the public address | 7 of 14 checks passed; found 3 problems no automated test caught, all fixed ([field_test.md](field_test.md)) | |
| Whole class at once | 100 phones check in at the same instant (rotating QR), lecturer page polling | 100/100 recorded; counter exactly 100; all done in 4.3 s; median 1.2 s, slowest 2.5 s (client and server on one laptop) | Waitress with 16 threads + SQLite WAL is enough for a class |
| Simultaneous scans | 100 phones, one one-time code | 1 accepted, 99 refused, 0 errors | Atomic `UPDATE … WHERE used_at IS NULL` works |
| Copy detection | 54 real Ex1 repositories + renamed copy | Renamed copy 80 %; honest pairs ≤ 16 %, typical 4 % | Flag at 50 % |
| Download of all submissions | 54 repositories | 16 were over 40 MB (committed data/videos) → text-only fallback → 54/54 | Fallback added |
| Class list | Lecturer's Moodle export | 104 names read, no email kept | |

## 7. Traceability: requirements → tests

| Requirement | Tests |
|---|---|
| FR-ATT-01 PIN | `test_lecturer_pages_require_login`, `test_wrong_pin_is_rejected` |
| FR-ATT-03/04 One-time QR | `test_a_code_works_only_once`, `test_a_new_code_appears_after_a_scan`, `test_unscanned_code_is_replaced_on_screen_after_20_seconds`, `test_slow_phone_can_still_use_a_code_that_just_left_the_screen`, `test_door_code_works_for_one_phone_only` |
| FR-ATT-05 Rotating QR | `test_token_from_previous_window_is_still_valid`, `test_token_expires_after_two_windows` |
| FR-ATT-06 Mode switch | `test_lecturer_can_switch_modes` |
| FR-ATT-07–10 Check-in rules | `test_same_student_cannot_check_in_twice`, `test_one_phone_cannot_check_in_two_students`, `test_closed_lecture_refuses_students`, `test_submit_without_scanning_is_rejected` |
| FR-ATT-11 Live status | `test_full_check_in_flow` |
| FR-ATT-12 Export | `test_csv_export`, `test_xlsx_export`, `test_full_check_in_flow` |
| FR-ATT-13 Class list | `test_reads_the_moodle_export_with_hebrew_columns`, `test_emails_are_never_returned` |
| FR-ATT-14/15 Photo check | `test_compare`, `test_photo_check_shows_the_comparison_and_the_marked_photo`, `test_the_photo_is_never_written_to_disk` |
| FR-COM-01–05 | `test_class_page_needs_a_check_in`, `test_comment_is_stored_without_the_student`, `test_comments_are_still_accepted_after_the_lecture`, `test_comments_are_limited_to_one_every_15_seconds`, `test_lost_counts_phones_and_fades_after_5_minutes` |
| FR-POL-01–05 | `test_full_class_flow`, `test_a_new_poll_closes_the_previous_one`, `test_poll_closes_by_itself_after_two_minutes`, `test_one_vote_per_phone`, `test_only_checked_in_phones_can_vote` |
| FR-REP-01–05 | `test_reads_zoom_vtt_with_speakers`, `test_finds_the_planted_stutters`, `test_report_with_ai`, `test_transcript_text_is_not_stored`, `test_report_without_ai_key_still_has_measurements` |
| FR-HW-01–08 | `test_messy_links_are_cleaned`, `test_zip_is_read_in_memory_with_limits`, `test_large_repos_fall_back_to_text_files_only`, `test_analyzer_measures_and_checks_ex1_items`, `test_review_compares_with_the_class_and_flags_a_copy`, `test_renamed_copy_is_detected`, `test_student_sees_an_anonymous_comparison`, `test_same_repo_within_an_hour_reuses_the_review`, `test_five_new_reviews_per_hour_per_person` |
| NFR-03 Concurrency | `test_a_code_works_only_once` + `scripts/load_test_checkin.py` (100 phones) |
| NFR-04 Privacy | `test_emails_are_never_returned`, `test_the_photo_is_never_written_to_disk`, `test_transcript_text_is_not_stored`, `test_the_ai_never_sees_who_is_similar` |
| NFR-06 Reliability | `test_ai_failure_keeps_the_report`, `test_review_without_ai_key_still_works`, `test_missing_ai_library_shows_a_message` |

## 8. Bugs the tests found during development

| Bug | Found by | Fix |
|---|---|---|
| A one-time code exactly 20 s old was "expired" on screen but still accepted when scanned | Unit test at the boundary | Same rule in both places |
| **Field test, real phone:** a scan failed with "already used": the code had been replaced on screen during the seconds the phone needed, and the message was wrong | The lecturer's own phone, on mobile data | Screen time (20 s) separated from acceptance time (60 s); refusals now say "used" or "no longer valid" |
| **Field test:** the screen said "Code used. Next student!" every 20 s with nobody scanning | The lecturer watching the screen | The message now depends on a count of codes actually used, not on any code change |
| An "I'm lost" press exactly 5 minutes old still counted | `test_lost_counts_phones_and_fades_after_5_minutes` | Strict comparison |
| Helper functions named like their modules were replaced by the module on import | `test_upload_and_view_report` | Renamed the helpers |
| Speaker names with digits ("Student 1") were rejected | Sample transcript analysis | Reject only links and emails |
| A review saved before the class profile existed was reused for an hour without a comparison | Live AI test | Rebuilding the profile clears saved reviews |
| The phone cookie was not marked Secure when the app ran on https behind the tunnel | Online test from outside | Secure whenever the app's address is https |
| Pillow was used but not listed in the requirements (YOLO installed it silently) | Clean install without YOLO, as on CI | Listed explicitly |
| Command-line tools failed when not started through the `flask` command | `test_rebuilding_the_class_profile_clears_saved_reviews` | `@with_appcontext` on each command |
| The demo entry `Lecturer (demo)` appeared in the attendance file as "Absent" and counted in the class size (x / 105 instead of x / 104) | Final review | Left out of the report and the total; new tests `test_demo_entry_*` |
| An AI answer in valid JSON but with `null` or an object where a list was expected crashed the report/review | Final review | Read the lists defensively (`dict_list`); new tests `test_badly_shaped_ai_answer_*` |

## 9. How to run

```bash
.venv/bin/python -m pytest
```

```bash
.venv/bin/python -m pytest --cov=app
```

```bash
.venv/bin/python scripts/benchmark_headcount.py private/teacher_data
```
