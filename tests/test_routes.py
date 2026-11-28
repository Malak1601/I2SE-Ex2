"""End-to-end tests through HTTP, the same way a browser uses the app."""
import re

from app.services import token_service


def start_lecture(lecturer, title="Lecture 1", mode="projector") -> int:
    resp = lecturer.post("/lecturer/sessions", data={"title": title, "mode": mode})
    return int(re.search(r"/sessions/(\d+)$", resp.headers["Location"]).group(1))


def current_token(app, session_id):
    with app.test_request_context():
        return token_service().current_token(session_id)


def alice_option_id(html: str) -> str:
    return re.search(r'<option value="(\d+)" dir="auto">Alice</option>', html).group(1)


# ----- lecturer access ------------------------------------------------------
def test_lecturer_pages_require_login(client):
    resp = client.get("/lecturer/")
    assert resp.status_code == 302 and "/lecturer/login" in resp.headers["Location"]


def test_wrong_pin_is_rejected(client):
    resp = client.post("/lecturer/login", data={"pin": "0000"})
    assert b"Wrong PIN" in resp.data
    assert client.get("/lecturer/").status_code == 302


def test_login_does_not_redirect_to_other_sites(client):
    from tests.conftest import PIN
    resp = client.post("/lecturer/login?next=//evil.example", data={"pin": PIN})
    assert resp.headers["Location"] == "/lecturer/"


def test_qr_code_is_svg(lecturer):
    sid = start_lecture(lecturer)
    resp = lecturer.get(f"/lecturer/sessions/{sid}/qr.svg")
    assert resp.mimetype == "image/svg+xml" and resp.data.startswith(b"<svg")


# ----- full student flow ----------------------------------------------------
def test_full_check_in_flow(app, lecturer):
    sid = start_lecture(lecturer)
    student = app.test_client()  # a different browser = the student's phone

    page = student.get(f"/checkin/{sid}?t={current_token(app, sid)}")
    assert page.status_code == 200
    resp = student.post(f"/checkin/{sid}", data={"student_id": alice_option_id(page.text)})
    assert "checked in" in resp.text

    status = lecturer.get(f"/lecturer/sessions/{sid}/status").get_json()
    assert status["present"] == 1 and status["total"] == 3
    assert status["checkins"][0]["name"] == "Alice"

    csv_text = lecturer.get(f"/lecturer/sessions/{sid}/attendance.csv").data.decode("utf-8-sig")
    assert "Alice,Present" in csv_text and "Bob,Absent" in csv_text

    xlsx = lecturer.get(f"/lecturer/sessions/{sid}/attendance.xlsx")
    assert xlsx.status_code == 200 and xlsx.data[:2] == b"PK"  # .xlsx files are zip archives


def test_demo_entry_is_left_out_of_the_total_and_the_export(tmp_path):
    from app import create_app
    from tests.conftest import PIN
    students_csv = tmp_path / "students.csv"
    students_csv.write_text("name\nAlice\nBob\n", encoding="utf-8")
    app = create_app({"TESTING": True, "SECRET_KEY": "test-secret", "LECTURER_PIN": PIN,
                      "DATABASE": str(tmp_path / "db.sqlite3"), "STUDENTS_FILE": str(students_csv),
                      "EXTRA_STUDENTS": "Lecturer (demo)", "OPENAI_API_KEY": None})
    lecturer = app.test_client()
    lecturer.post("/lecturer/login", data={"pin": PIN})
    sid = start_lecture(lecturer)
    assert lecturer.get(f"/lecturer/sessions/{sid}/status").get_json()["total"] == 2
    csv_text = lecturer.get(f"/lecturer/sessions/{sid}/attendance.csv").data.decode("utf-8-sig")
    assert "Alice,Absent" in csv_text and "Lecturer (demo)" not in csv_text


def test_invalid_token_is_rejected(app, lecturer):
    sid = start_lecture(lecturer)
    resp = app.test_client().get(f"/checkin/{sid}?t=wrongtoken")
    assert resp.status_code == 403 and "expired" in resp.text


def test_submit_without_scanning_is_rejected(app, lecturer):
    sid = start_lecture(lecturer)
    resp = app.test_client().post(f"/checkin/{sid}", data={"student_id": "1"})
    assert resp.status_code == 403


def test_one_phone_cannot_check_in_a_friend(app, lecturer):
    sid = start_lecture(lecturer)
    phone = app.test_client()
    page = phone.get(f"/checkin/{sid}?t={current_token(app, sid)}")
    phone.post(f"/checkin/{sid}", data={"student_id": alice_option_id(page.text)})

    page = phone.get(f"/checkin/{sid}?t={current_token(app, sid)}")
    bob = re.search(r'<option value="(\d+)" dir="auto">Bob</option>', page.text).group(1)
    resp = phone.post(f"/checkin/{sid}", data={"student_id": bob})
    assert resp.status_code == 409 and "already used" in resp.text


def test_closed_lecture_refuses_students(app, lecturer):
    sid = start_lecture(lecturer)
    token = current_token(app, sid)
    lecturer.post(f"/lecturer/sessions/{sid}/close")
    resp = app.test_client().get(f"/checkin/{sid}?t={token}")
    assert resp.status_code == 403 and "closed" in resp.text


def test_unknown_lecture_returns_404(app, lecturer):
    assert app.test_client().get("/checkin/999?t=x").status_code == 404
    assert lecturer.get("/lecturer/sessions/999").status_code == 404


# ----- door mode (one-time QR) ----------------------------------------------
def door_url(lecturer, sid) -> str:
    """The URL currently inside the door QR code (path + query only)."""
    url = lecturer.get(f"/lecturer/sessions/{sid}/status").get_json()["checkin_url"]
    return url.split("localhost", 1)[1]


def test_new_lectures_use_door_mode_by_default(lecturer):
    resp = lecturer.post("/lecturer/sessions", data={"title": "L"})
    sid = int(resp.headers["Location"].rsplit("/", 1)[1])
    assert lecturer.get(f"/lecturer/sessions/{sid}/status").get_json()["mode"] == "door"


def test_door_code_works_for_one_phone_only(app, lecturer):
    sid = start_lecture(lecturer, mode="door")
    url = door_url(lecturer, sid)

    student = app.test_client()
    page = student.get(url)
    assert page.status_code == 200

    friend = app.test_client()            # got a photo of the same code
    resp = friend.get(url)
    assert resp.status_code == 403 and "already used" in resp.text

    # The first student can still finish checking in (and refresh the page) after the code changed.
    assert student.get(url).status_code == 200
    resp = student.post(f"/checkin/{sid}", data={"student_id": alice_option_id(page.text)})
    assert "checked in" in resp.text


def test_door_screen_shows_a_new_code_after_each_scan(app, lecturer):
    sid = start_lecture(lecturer, mode="door")
    first = door_url(lecturer, sid)
    assert door_url(lecturer, sid) == first   # unchanged while nobody scans
    app.test_client().get(first)
    second = door_url(lecturer, sid)
    assert second != first
    assert app.test_client().get(second).status_code == 200


def test_rotating_token_is_not_accepted_in_door_mode(app, lecturer):
    sid = start_lecture(lecturer, mode="door")
    resp = app.test_client().get(f"/checkin/{sid}?t={current_token(app, sid)}")
    assert resp.status_code == 403


def test_lecturer_can_switch_modes(app, lecturer):
    sid = start_lecture(lecturer, mode="door")
    lecturer.post(f"/lecturer/sessions/{sid}/mode", data={"mode": "projector"})
    assert lecturer.get(f"/lecturer/sessions/{sid}/status").get_json()["mode"] == "projector"
    assert app.test_client().get(f"/checkin/{sid}?t={current_token(app, sid)}").status_code == 200
    assert lecturer.post(f"/lecturer/sessions/{sid}/mode", data={"mode": "nonsense"}).status_code == 400


# ----- running on the internet (tunnel / proxy) -----------------------------
def test_behind_a_tunnel_the_qr_uses_https(tmp_path):
    from app import create_app
    from tests.conftest import PIN
    csv = tmp_path / "s.csv"
    csv.write_text("name\nAlice\n", encoding="utf-8")
    app = create_app({"TESTING": True, "SECRET_KEY": "t", "LECTURER_PIN": PIN, "TRUST_PROXY": True,
                      "DATABASE": str(tmp_path / "db.sqlite3"), "STUDENTS_FILE": str(csv),
                      "EXTRA_STUDENTS": "", "OPENAI_API_KEY": None})
    # create_app reads TRUST_PROXY from the config it was given
    client = app.test_client()
    tunnel = {"X-Forwarded-Proto": "https", "X-Forwarded-Host": "class-demo.trycloudflare.com"}
    client.post("/lecturer/login", data={"pin": PIN}, headers=tunnel)
    sid = start_lecture(client)
    url = client.get(f"/lecturer/sessions/{sid}/status", headers=tunnel).get_json()["checkin_url"]
    assert url.startswith("https://class-demo.trycloudflare.com/checkin/")


def test_unsafe_settings_are_refused_on_the_internet():
    from app.config import public_safety_problems
    assert len(public_safety_problems({"SECRET_KEY": "dev-secret-change-me", "LECTURER_PIN": "1234"})) == 2
    assert public_safety_problems({"SECRET_KEY": "x" * 40, "LECTURER_PIN": "kiss-2026"}) == []


def test_on_an_https_address_the_phone_cookie_is_secure(tmp_path):
    from app import create_app
    csv = tmp_path / "s.csv"
    csv.write_text("name\nAlice\n", encoding="utf-8")
    app = create_app({"TESTING": True, "SECRET_KEY": "t", "DATABASE": str(tmp_path / "db.sqlite3"),
                      "STUDENTS_FILE": str(csv), "EXTRA_STUDENTS": "", "OPENAI_API_KEY": None,
                      "PUBLIC_BASE_URL": "https://class-demo.trycloudflare.com"})
    resp = app.test_client().get("/checkin/999?t=x")   # any student page sets the phone cookie
    cookie = next(h for h in resp.headers.getlist("Set-Cookie") if h.startswith("device_id="))
    assert "Secure" in cookie and "HttpOnly" in cookie and "SameSite=Lax" in cookie


def test_friend_who_scans_first_gets_in_but_the_next_student_notices(app, lecturer):
    """The honest limit of the one-time QR (SRS E1b): a photo of a FRESH code works once,
    for whoever scans first, and the student in class who scans next sees it was used."""
    sid = start_lecture(lecturer, mode="door")
    url = door_url(lecturer, sid)          # the cheater photographs this code before anyone scans
    friend_at_home = app.test_client()
    assert friend_at_home.get(url).status_code == 200        # the friend is faster: gets in
    student_in_class = app.test_client()
    resp = student_in_class.get(url)                         # the next student scans the same code
    assert resp.status_code == 403 and "already used" in resp.text   # ...and notices
    assert app.test_client().get(url).status_code == 403     # nobody else can use it


def test_slow_phone_checks_in_and_messages_say_what_happened(app, lecturer, monkeypatch):
    """Field test: a phone read the code, but by the time the page opened the screen had
    changed. It must still work, and refusals must say 'used' or 'expired' correctly."""
    from app.db import get_db
    from app.repositories import TicketRepository
    from app.routes import lecturer as lecturer_routes, student as student_routes
    from app.services.ticket_service import OneTimeTicketService

    now = [1_000_000.0]                                   # a clock we move by hand
    def tickets():
        return OneTimeTicketService(TicketRepository(get_db()), 20, 60, clock=lambda: now[0])
    monkeypatch.setattr(lecturer_routes, "ticket_service", tickets)
    monkeypatch.setattr(student_routes, "ticket_service", tickets)

    sid = start_lecture(lecturer, mode="door")
    url = door_url(lecturer, sid)                         # the phone reads this code
    now[0] += 25
    assert door_url(lecturer, sid) != url                 # the screen has moved on
    assert app.test_client().get(url).status_code == 200  # the slow phone still gets in

    resp = app.test_client().get(url)                     # a friend with a photo of it
    assert resp.status_code == 403 and "already used" in resp.text

    idle = door_url(lecturer, sid)                        # a code nobody scans...
    now[0] += 61
    resp = app.test_client().get(idle)                    # ...photographed and used too late
    assert resp.status_code == 403 and "no longer valid" in resp.text


def test_status_sends_the_new_qr_picture_only_when_the_code_changed(app, lecturer):
    sid = start_lecture(lecturer, mode="door")
    first = lecturer.get(f"/lecturer/sessions/{sid}/status").get_json()
    assert first["qr_svg"].startswith("<svg")                       # the page shows nothing yet
    url = first["checkin_url"]
    same = lecturer.get(f"/lecturer/sessions/{sid}/status", query_string={"known": url}).get_json()
    assert same["qr_svg"] is None                                    # unchanged: nothing to send
    app.test_client().get(url.split("localhost", 1)[1])              # a student scans
    after = lecturer.get(f"/lecturer/sessions/{sid}/status", query_string={"known": url}).get_json()
    assert after["checkin_url"] != url and after["qr_svg"].startswith("<svg")


def test_code_used_message_only_after_a_real_scan(app, lecturer, monkeypatch):
    """Field test: the screen said "Code used. Next student!" every 20 s with nobody scanning.
    The screen now flashes only when `scans` goes up; an idle code changes silently."""
    from app.db import get_db
    from app.repositories import TicketRepository
    from app.routes import lecturer as lecturer_routes, student as student_routes
    from app.services.ticket_service import OneTimeTicketService

    now = [1_000_000.0]
    def tickets():
        return OneTimeTicketService(TicketRepository(get_db()), 20, 60, clock=lambda: now[0])
    monkeypatch.setattr(lecturer_routes, "ticket_service", tickets)
    monkeypatch.setattr(student_routes, "ticket_service", tickets)

    sid = start_lecture(lecturer, mode="door")
    def status():
        return lecturer.get(f"/lecturer/sessions/{sid}/status").get_json()

    first = status()
    assert first["scans"] == 0
    now[0] += 21                                          # nobody scans for 20 s
    idle = status()
    assert idle["checkin_url"] != first["checkin_url"]    # the code changed...
    assert idle["scans"] == 0                             # ...but nobody used one: no message
    app.test_client().get(idle["checkin_url"].split("localhost", 1)[1])   # a real scan
    assert status()["scans"] == 1                         # now the screen says "Code used"


def test_rotating_mode_has_no_scan_count(lecturer):
    sid = start_lecture(lecturer, mode="projector")
    assert lecturer.get(f"/lecturer/sessions/{sid}/status").get_json()["scans"] is None
