"""Photo check: counting people (with a fake detector) and comparing with check-ins."""
import io
import re

import pytest
from PIL import Image

from app import create_app
from app.services.headcount_service import (FEWER_CHECKINS, MORE_CHECKINS, OK, Box,
                                            DetectorUnavailable, HeadcountService,
                                            PeopleDetector, PhotoError, compare)
from tests.conftest import PIN


class FakeDetector(PeopleDetector):
    """Pretends to find `people` persons, so tests don't need the real AI model."""
    def __init__(self, people: int = 3):
        self.people = people
        self.seen_sizes = []

    def detect(self, image):
        self.seen_sizes.append(image.size)
        return [Box(10 * i, 10, 10 * i + 8, 30, 0.9) for i in range(self.people)]


class BrokenDetector(PeopleDetector):
    def detect(self, image):
        raise DetectorUnavailable("Photo counting needs the 'ultralytics' package.")


def jpeg(width=200, height=100, exif_rotation=None) -> bytes:
    image = Image.new("RGB", (width, height), (120, 160, 200))
    out = io.BytesIO()
    if exif_rotation:
        exif = image.getexif()
        exif[0x0112] = exif_rotation  # Orientation tag, as phones write it
        image.save(out, format="JPEG", exif=exif)
    else:
        image.save(out, format="JPEG")
    return out.getvalue()


# ----- compare() -------------------------------------------------------------
@pytest.mark.parametrize("photo, checked_in, expected", [
    (40, 40, OK),
    (40, 43, OK),               # within 10 % of 43 (tolerance 4)
    (40, 46, MORE_CHECKINS),    # 6 more check-ins than people
    (46, 40, FEWER_CHECKINS),   # 6 people did not check in
    (3, 5, OK),                 # small classes: always allow at least 2
    (3, 6, MORE_CHECKINS),
    (0, 0, OK),
])
def test_compare(photo, checked_in, expected):
    assert compare(photo, checked_in).verdict == expected


def test_compare_reports_the_difference_and_tolerance():
    c = compare(40, 50)
    assert c.difference == 10 and c.tolerance == 5


# ----- HeadcountService ------------------------------------------------------
def test_counts_people_and_returns_a_marked_photo():
    result = HeadcountService(FakeDetector(people=4)).count(jpeg())
    assert result.count == 4 and len(result.boxes) == 4
    assert Image.open(io.BytesIO(result.annotated_jpeg)).format == "JPEG"


def test_phone_rotation_is_applied_before_counting():
    detector = FakeDetector()
    HeadcountService(detector).count(jpeg(200, 100, exif_rotation=6))  # "rotate 90°"
    assert detector.seen_sizes == [(100, 200)]


@pytest.mark.parametrize("data", [b"", b"not an image at all", b"%PDF-1.4 fake pdf"])
def test_non_photos_are_refused(data):
    with pytest.raises(PhotoError):
        HeadcountService(FakeDetector()).count(data)


def test_huge_images_are_refused():
    service = HeadcountService(FakeDetector())
    service.MAX_PIXELS = 100 * 100
    with pytest.raises(PhotoError, match="too large"):
        service.count(jpeg(200, 200))


# ----- the lecturer's page ---------------------------------------------------
def make_app(tmp_path, detector):
    csv = tmp_path / "s.csv"
    csv.write_text("name\nAlice\nBob\nCarol\n", encoding="utf-8")
    return create_app({"TESTING": True, "SECRET_KEY": "t", "LECTURER_PIN": PIN,
                       "DATABASE": str(tmp_path / "db.sqlite3"), "STUDENTS_FILE": str(csv),
                       "EXTRA_STUDENTS": "", "PEOPLE_DETECTOR": detector})


def lecture_with_checkins(app, checked_in: int) -> tuple:
    lecturer = app.test_client()
    lecturer.post("/lecturer/login", data={"pin": PIN})
    resp = lecturer.post("/lecturer/sessions", data={"title": "L", "mode": "projector"})
    sid = int(resp.headers["Location"].rsplit("/", 1)[1])
    from app.db import get_db
    from app.repositories import CheckInRepository
    with app.app_context():
        for student_id in range(1, checked_in + 1):
            CheckInRepository(get_db()).add(sid, student_id, f"phone-{student_id}", "2026-11-26T10:00:00")
    return lecturer, sid


def upload(client, sid, data=None):
    return client.post(f"/lecturer/sessions/{sid}/photo", content_type="multipart/form-data",
                       data={"photo": (io.BytesIO(data if data is not None else jpeg()), "class.jpg")})


def test_photo_check_shows_the_comparison_and_the_marked_photo(tmp_path):
    app = make_app(tmp_path, FakeDetector(people=0))
    lecturer, sid = lecture_with_checkins(app, checked_in=3)   # 3 more than the tolerance of 2
    page = upload(lecturer, sid)
    assert page.status_code == 200
    text = re.sub(r"\s+", " ", page.text)
    assert "<strong>3</strong> check-ins but only <strong>0</strong> people in the photo" in text
    assert "data:image/jpeg;base64," in text and "not saved" in text


def test_latest_photo_check_appears_on_the_lecture_page(tmp_path):
    app = make_app(tmp_path, FakeDetector(people=3))
    lecturer, sid = lecture_with_checkins(app, checked_in=3)
    upload(lecturer, sid)
    assert "The numbers match" in lecturer.get(f"/lecturer/sessions/{sid}").text


def test_the_photo_is_never_written_to_disk(tmp_path):
    app = make_app(tmp_path, FakeDetector())
    lecturer, sid = lecture_with_checkins(app, checked_in=1)
    before = {p for p in tmp_path.rglob("*") if p.is_file()}
    upload(lecturer, sid)
    new_files = {p for p in tmp_path.rglob("*") if p.is_file()} - before
    assert all("sqlite3" in p.name for p in new_files)  # only database files may change


def test_bad_upload_shows_a_message(tmp_path):
    app = make_app(tmp_path, FakeDetector())
    lecturer, sid = lecture_with_checkins(app, checked_in=0)
    resp = upload(lecturer, sid, data=b"hello")
    assert resp.status_code == 302
    assert "not a photo" in lecturer.get(f"/lecturer/sessions/{sid}").text


def test_missing_ai_library_shows_a_message(tmp_path):
    app = make_app(tmp_path, BrokenDetector())
    lecturer, sid = lecture_with_checkins(app, checked_in=0)
    upload(lecturer, sid)
    assert "ultralytics" in lecturer.get(f"/lecturer/sessions/{sid}").text


def test_students_cannot_upload_photos(tmp_path):
    app = make_app(tmp_path, FakeDetector())
    _, sid = lecture_with_checkins(app, checked_in=0)
    assert upload(app.test_client(), sid).status_code == 302  # sent to the login page
