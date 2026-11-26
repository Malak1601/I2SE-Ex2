"""Application factory: `create_app()` builds and configures the Flask app.

Using a factory (instead of a global `app = Flask(...)`) lets tests create a
fresh app with their own temporary database.
"""
from pathlib import Path

from flask import Flask, redirect, url_for
from werkzeug.middleware.proxy_fix import ProxyFix

from . import db
from .config import Config


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    if app.config["TRUST_PROXY"]:
        # Behind a tunnel: the original address was https://..., not http://localhost.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    if app.config["PUBLIC_BASE_URL"].startswith("https://"):
        app.config["SESSION_COOKIE_SECURE"] = True  # cookies only travel over https

    db.init_app(app)
    app.extensions["people_detector"] = _people_detector(app)
    app.extensions["llm"] = _llm(app)

    from .routes.lecturer import bp as lecturer_bp
    from .routes.student import bp as student_bp
    app.register_blueprint(lecturer_bp)
    app.register_blueprint(student_bp)

    @app.get("/")
    def index():
        return redirect(url_for("lecturer.dashboard"))

    _prepare_database(app)
    return app


def _llm(app: Flask):
    """Tests can pass their own AI client; otherwise OpenAI if a key is set, else none."""
    if app.config.get("LLM") is not None:
        return app.config["LLM"]
    from .services.llm import make_llm
    return make_llm(app.config["OPENAI_API_KEY"], app.config["OPENAI_MODEL"])


def _people_detector(app: Flask):
    """Tests can pass their own detector; otherwise use YOLO (loaded on first use)."""
    if app.config.get("PEOPLE_DETECTOR") is not None:
        return app.config["PEOPLE_DETECTOR"]
    from .services.headcount_service import YoloPeopleDetector
    return YoloPeopleDetector(app.config["YOLO_MODEL"], app.config["YOLO_IMAGE_SIZE"],
                              app.config["YOLO_CONFIDENCE"])


def _prepare_database(app: Flask) -> None:
    """Create tables, and load the class list the first time the app starts."""
    from .class_list import ClassListReader
    from .repositories import StudentRepository

    with app.app_context():
        db.init_db()
        students = StudentRepository(db.get_db())
        if students.count() == 0:
            path = app.config["STUDENTS_FILE"]
            if path and Path(path).exists():
                added = students.add_many(ClassListReader().read(path))
                app.logger.info("Loaded %d students from %s", added, Path(path).name)
            else:
                # Add nothing (not even the extras), so the list still loads on the next
                # start once the file is in place.
                app.logger.warning("No class list found (%s): nobody can check in yet", path)
                return
        extras = [n.strip() for n in app.config["EXTRA_STUDENTS"].split(";") if n.strip()]
        students.add_many(extras)  # already-present names are skipped
