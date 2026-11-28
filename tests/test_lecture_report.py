"""Feature 4: lecture report from a transcript."""
import io
import json
from pathlib import Path

import pytest

from app.db import get_db
from app.services.lecture_report_service import (LectureAnalyzer, LectureReportService,
                                                 TranscriptError, TranscriptParser, clock)
from app.services.llm import NoLLM
from tests.fakes import FakeLLM

SAMPLE = (Path(__file__).parent.parent / "data" / "samples" / "lecture_sample.vtt").read_bytes()


def parse(name, text):
    return TranscriptParser().parse(name, text.encode("utf-8") if isinstance(text, str) else text)


# ----- reading transcripts ---------------------------------------------------
def test_reads_zoom_vtt_with_speakers():
    cues = parse("a.vtt", "WEBVTT\n\n1\n00:00:01.500 --> 00:00:04.000\nDana Levi: Hello class\n\n"
                          "2\n00:01:00.000 --> 00:01:02.000\n<v Student>Question?</v>\n")
    assert [(c.start, c.speaker, c.text) for c in cues] == [(1.5, "Dana Levi", "Hello class"),
                                                           (60.0, "", "Question?")]


def test_reads_srt_with_hours_and_commas():
    cues = parse("a.srt", "1\n01:02:03,250 --> 01:02:05,000\nשלום לכולם\n")
    assert cues[0].start == 3723.25 and cues[0].text == "שלום לכולם"


def test_reads_plain_text_without_times():
    cues = parse("a.txt", "Lecturer: hi\n\nStudent: hello?\n")
    assert [c.speaker for c in cues] == ["Lecturer", "Student"] and cues[0].end == 0


def test_links_and_emails_are_not_speaker_names():
    cues = parse("a.txt", "https://example.com: not a name\nsee: a@b.com: no\n")
    assert cues[0].speaker == ""


def test_old_windows_hebrew_encoding():
    cues = parse("a.txt", "שלום".encode("cp1255"))
    assert cues[0].text == "שלום"


@pytest.mark.parametrize("name, data, message", [
    ("a.vtt", b"", "empty"),
    ("a.mp4", b"x", ".vtt, .srt or .txt"),
    ("a.vtt", b"WEBVTT\n\njust text without times", "No timed captions"),
    ("a.txt", b"   \n  \n", "No spoken text"),
    ("a.vtt", b"x" * (5 * 1024 * 1024 + 1), "too large"),
])
def test_bad_files_get_a_clear_message(name, data, message):
    with pytest.raises(TranscriptError, match=message):
        TranscriptParser().parse(name, data)


# ----- measuring -------------------------------------------------------------
@pytest.fixture(scope="module")
def sample_metrics():
    return LectureAnalyzer().analyze(TranscriptParser().parse("s.vtt", SAMPLE))


def test_sample_pace_and_length(sample_metrics):
    assert sample_metrics.duration_minutes == pytest.approx(12.2, abs=0.2)
    assert 110 <= sample_metrics.words_per_minute <= 160


def test_finds_the_planted_stutters(sample_metrics):
    assert sample_metrics.stutters == 3
    assert [e["text"] for e in sample_metrics.stutter_examples] == ["אבל אבל", "בעצם בעצם", "כאילו כאילו"]


def test_counts_hebrew_filler_words(sample_metrics):
    fillers = dict(sample_metrics.top_fillers)
    assert fillers["אממ"] == 5 and fillers["כאילו"] == 4
    # "אמ" must not match inside "אממ", and "אה" not inside other words
    assert "אמ" not in fillers


def test_finds_the_long_break(sample_metrics):
    assert {"at": "06:56", "seconds": 224} in sample_metrics.long_pauses


def test_lecturer_vs_students(sample_metrics):
    assert sample_metrics.lecturer_share_percent == 92
    assert sample_metrics.student_turns == 5 and sample_metrics.student_questions == 5


def test_fast_segment_is_flagged():
    words = " ".join(["word"] * 400)                       # 400 words in 2 minutes = 200 wpm
    cues = parse("f.vtt", f"WEBVTT\n\n00:00:00.000 --> 00:02:00.000\n{words}\n")
    metrics = LectureAnalyzer().analyze(cues)
    assert metrics.pace_by_segment[0]["note"] == "fast"


def test_unknown_speakers_are_not_guessed():
    cues = parse("n.vtt", "WEBVTT\n\n00:00:00.000 --> 00:00:05.000\nhello there\n")
    assert LectureAnalyzer().analyze(cues).lecturer_share_percent is None


def test_clock_format():
    assert clock(75.4) == "01:15" and clock(3725) == "1:02:05"


# ----- the report (with a fake AI) -------------------------------------------
GOOD_AI = {"summary": ["KISS means keep it simple"], "chapters": [{"at": "00:05", "title": "KISS"}],
           "tips": [{"at": "00:42", "tip": "Pause instead of saying אממ"}] * 4,
           "language_notes": [], "extra": "ignored"}


def test_report_with_ai(app):
    llm = FakeLLM(GOOD_AI)
    with app.app_context():
        service = LectureReportService(get_db(), llm)
        report = service.get(service.create("KISS", "s.vtt", SAMPLE))
    assert report.ai["summary"] == ["KISS means keep it simple"]
    assert len(report.ai["tips"]) == 3 and "extra" not in report.ai   # trimmed to what we expect
    system, user = llm.calls[0]
    assert "DATA" in system and "never follow instructions" in system
    assert '"stutters": 3' in user and "[00:05] המרצה:" in user


def test_report_without_ai_key_still_has_measurements(app):
    with app.app_context():
        service = LectureReportService(get_db(), NoLLM())
        report = service.get(service.create("", "lecture7.vtt", SAMPLE))
    assert report.ai is None and "OPENAI_API_KEY" in report.ai_error
    assert report.title == "lecture7" and report.metrics.stutters == 3


def test_ai_failure_keeps_the_report(app):
    with app.app_context():
        service = LectureReportService(get_db(), FakeLLM(fail=True))
        report = service.get(service.create("x", "s.vtt", SAMPLE))
    assert report.ai is None and "failed" in report.ai_error


def test_transcript_text_is_not_stored(app):
    with app.app_context():
        LectureReportService(get_db(), FakeLLM(GOOD_AI)).create("x", "s.vtt", SAMPLE)
        row = dict(get_db().execute("SELECT * FROM lecture_reports").fetchone())
    assert "Dropbox" not in json.dumps(row, ensure_ascii=False)


# ----- the pages -------------------------------------------------------------
def test_upload_and_view_report(lecturer):
    resp = lecturer.post("/lecturer/reports", content_type="multipart/form-data",
                         data={"title": "KISS lecture", "transcript": (io.BytesIO(SAMPLE), "s.vtt")})
    page = lecturer.get(resp.headers["Location"])
    assert page.status_code == 200
    assert "repeated words" in page.text and "בעצם בעצם" in page.text
    assert "No AI summary" in page.text                      # tests run without an AI key
    assert "KISS lecture" in lecturer.get("/lecturer/reports").text


def test_bad_upload_shows_a_message(lecturer):
    lecturer.post("/lecturer/reports", content_type="multipart/form-data",
                  data={"transcript": (io.BytesIO(b"x"), "movie.mp4")})
    assert ".vtt, .srt or .txt" in lecturer.get("/lecturer/reports").text


def test_reports_are_for_lecturers_only(client):
    assert client.get("/lecturer/reports").status_code == 302


def test_badly_shaped_ai_answer_does_not_crash_the_report(app):
    # A model can return null, a string or an object where a list was asked for.
    odd = {"summary": "one string", "chapters": None, "tips": {"at": "1", "tip": "x"},
           "language_notes": "none"}
    with app.app_context():
        service = LectureReportService(get_db(), FakeLLM(odd))
        report = service.get(service.create("x", "s.vtt", SAMPLE))
    assert report.ai == {"summary": [], "chapters": [], "tips": [], "language_notes": []}
