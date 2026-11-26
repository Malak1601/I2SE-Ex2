"""Shared test fixtures. Each test gets a brand-new app with its own temporary database."""
import pytest

from app import create_app
from app.db import get_db
from app.repositories import CheckInRepository, SessionRepository, StudentRepository
from app.services.attendance_service import AttendanceService

PIN = "4321"


@pytest.fixture
def app(tmp_path):
    students_csv = tmp_path / "students.csv"
    students_csv.write_text("name\nAlice\nBob\nCarol\n", encoding="utf-8")
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-secret",
        "DATABASE": str(tmp_path / "test.sqlite3"),
        "STUDENTS_FILE": str(students_csv),
        "EXTRA_STUDENTS": "",
        "OPENAI_API_KEY": None,   # tests never call the real AI, even if .env has a key
        "LECTURER_PIN": PIN,
    })
    yield app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def lecturer(client):
    """A test client that is already logged in as the lecturer."""
    client.post("/lecturer/login", data={"pin": PIN})
    return client


@pytest.fixture
def service(app):
    """An AttendanceService connected to the test database."""
    with app.app_context():
        conn = get_db()
        yield AttendanceService(StudentRepository(conn), SessionRepository(conn),
                                CheckInRepository(conn))
