"""Application settings.

Every value can be overridden with an environment variable, so the same code
runs on a laptop, in tests, and on a hosting service without edits.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Secrets (like the OpenAI key) live in a .env file next to run.py. It is git-ignored,
# so the key is never pushed to GitHub. Real environment variables win over the file.
load_dotenv(BASE_DIR / ".env")


def _default_class_list() -> str:
    """The real class list if it is present (kept private, outside git), else the placeholder."""
    real = BASE_DIR / "private" / "class_list.xlsx"
    return str(real if real.exists() else BASE_DIR / "data" / "students.csv")


class Config:
    # Signs the Flask session cookie and the rotating QR tokens.
    # MUST be changed (via the SECRET_KEY env variable) when deployed.
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")

    # Path of the SQLite database file.
    DATABASE = os.environ.get("DATABASE", str(BASE_DIR / "instance" / "classroom.sqlite3"))

    # Simple PIN that protects the lecturer pages (KISS: no user accounts).
    LECTURER_PIN = os.environ.get("LECTURER_PIN", "1234")

    # Address that students' phones use to reach the server, e.g.
    # "http://192.168.1.20:5000" or "https://myapp.onrender.com".
    # If empty, the address the lecturer used to open the page is used.
    PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "")

    # Set to 1 when the app runs behind a tunnel or proxy (e.g. scripts/demo_online.sh):
    # then the app trusts the X-Forwarded-* headers to know the original https address.
    TRUST_PROXY = os.environ.get("TRUST_PROXY") == "1"

    # How often the QR code on the projector changes (seconds).
    QR_ROTATION_SECONDS = int(os.environ.get("QR_ROTATION_SECONDS", "30"))

    # One-time QR mode: an unscanned code is replaced on the screen after this many seconds...
    DOOR_TICKET_SECONDS = int(os.environ.get("DOOR_TICKET_SECONDS", "20"))
    # ...but a phone that read it may still use it up to this many seconds after it appeared
    # (a real phone needs a few seconds: camera, tap, browser, internet).
    DOOR_TICKET_ACCEPT_SECONDS = int(os.environ.get("DOOR_TICKET_ACCEPT_SECONDS", "60"))

    # Photo check (counting people in a class photo). Values chosen by measurement on
    # the lecturer's photos: see scripts/benchmark_headcount.py and the README.
    YOLO_MODEL = os.environ.get("YOLO_MODEL", str(BASE_DIR / "models" / "yolo26s.pt"))
    YOLO_IMAGE_SIZE = int(os.environ.get("YOLO_IMAGE_SIZE", "1920"))
    YOLO_CONFIDENCE = float(os.environ.get("YOLO_CONFIDENCE", "0.25"))
    # Differences up to this % (and at least 2 people) count as normal.
    PHOTO_TOLERANCE_PERCENT = float(os.environ.get("PHOTO_TOLERANCE_PERCENT", "10"))
    # Largest upload accepted (bytes): phone photos are usually 2-8 MB.
    MAX_CONTENT_LENGTH = 20 * 1024 * 1024

    # Features 4 & 5: the AI text model. Without a key, the AI-written parts are skipped
    # and everything we compute ourselves still works.
    OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY") or None
    OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-5.4-mini")

    # Feature 3: a poll closes by itself after this many seconds.
    POLL_SECONDS = int(os.environ.get("POLL_SECONDS", "120"))

    # Cookies are not sent along with requests started by other websites, which
    # blocks a page elsewhere from voting or posting on a student's behalf.
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_HTTPONLY = True

    # After a valid scan, how long a student has to pick a name and submit (seconds).
    CHECKIN_PASS_SECONDS = int(os.environ.get("CHECKIN_PASS_SECONDS", "300"))

    # Class list (.xlsx or .csv) loaded into an empty database at startup.
    STUDENTS_FILE = os.environ.get("STUDENTS_FILE") or _default_class_list()

    # Extra names always added to the list, separated by ";" (e.g. so the lecturer can try
    # check-in during the demo). Set to an empty value to add none.
    EXTRA_STUDENTS = os.environ.get("EXTRA_STUDENTS", "Lecturer (demo)")


def extra_student_names(value: str) -> list[str]:
    """EXTRA_STUDENTS ("A; B") as a list of names. These are demo entries, not real students."""
    return [n.strip() for n in (value or "").split(";") if n.strip()]


def public_safety_problems(config) -> list[str]:
    """Reasons it is NOT safe to put this app on the internet with these settings."""
    problems = []
    if config["SECRET_KEY"] in ("dev-secret-change-me", "change-me-to-a-long-random-text") \
            or len(config["SECRET_KEY"]) < 24:
        problems.append("SECRET_KEY is the default or too short: set a long random one in .env.")
    pin = config["LECTURER_PIN"]
    if pin in ("1234", "0000", "1111", "123456") or len(pin) < 6:
        problems.append("LECTURER_PIN is too easy to guess: set at least 6 characters in .env.")
    return problems
