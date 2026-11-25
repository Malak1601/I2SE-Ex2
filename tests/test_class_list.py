"""ClassListReader: reading the lecturer's class list (Moodle export or simple CSV)."""
import pytest
from openpyxl import Workbook

from app import create_app
from app.class_list import ClassListError, ClassListReader
from app.db import get_db
from app.repositories import StudentRepository


def write_xlsx(path, rows):
    wb = Workbook()
    for row in rows:
        wb.active.append(row)
    wb.save(path)
    return path


def test_reads_the_moodle_export_with_hebrew_columns(tmp_path):
    # Same layout as the lecturer's file: first name, last name, email, group.
    # Some rows have no group cell at all (the real file has 2 such rows).
    path = write_xlsx(tmp_path / "participants.xlsx", [
        ("שם פרטי", "שם משפחה", 'דוא"ל', "קבוצות"),
        ("דנה", "לוי", "dana@example.com", 3),
        ("נועם", "כהן", "noam@example.com"),
    ])
    assert ClassListReader().read(path) == ["דנה לוי", "נועם כהן"]


def test_emails_are_never_returned(tmp_path):
    path = write_xlsx(tmp_path / "p.xlsx", [
        ("שם פרטי", "שם משפחה", 'דוא"ל'),
        ("דנה", "לוי", "dana@example.com"),
    ])
    assert not any("@" in name for name in ClassListReader().read(path))


def test_reads_an_english_moodle_csv(tmp_path):
    path = tmp_path / "p.csv"
    path.write_text("First name,Last name,Email address\nAda,Lovelace,ada@example.com\n",
                    encoding="utf-8-sig")  # with the BOM Excel adds
    assert ClassListReader().read(path) == ["Ada Lovelace"]


def test_reads_a_simple_name_csv(tmp_path):
    path = tmp_path / "s.csv"
    path.write_text("name\nAlice\n\nBob\n", encoding="utf-8")
    assert ClassListReader().read(path) == ["Alice", "Bob"]


def test_cleans_spaces_and_skips_repeats_and_blank_rows(tmp_path):
    path = write_xlsx(tmp_path / "p.xlsx", [
        ("First name", "Last name"),
        ("  Dana ", " Levi  "),
        ("Dana", "Levi"),
        (None, None),
    ])
    assert ClassListReader().read(path) == ["Dana Levi"]


def test_unknown_columns_give_a_clear_error(tmp_path):
    path = write_xlsx(tmp_path / "p.xlsx", [("Email", "Group"), ("a@example.com", 1)])
    with pytest.raises(ClassListError, match="could not find the name columns"):
        ClassListReader().read(path)


@pytest.mark.parametrize("filename", ["list.txt", "list.pdf"])
def test_other_file_types_are_refused(tmp_path, filename):
    path = tmp_path / filename
    path.write_text("x", encoding="utf-8")
    with pytest.raises(ClassListError):
        ClassListReader().read(path)


# ----- loading at startup ---------------------------------------------------
def make_app(tmp_path, students_file, extra="Lecturer (demo)"):
    return create_app({"TESTING": True, "DATABASE": str(tmp_path / "db.sqlite3"),
                       "STUDENTS_FILE": str(students_file), "EXTRA_STUDENTS": extra})


def names_in_db(app):
    with app.app_context():
        return sorted(s.name for s in StudentRepository(get_db()).list_all())


def test_startup_loads_the_list_and_the_demo_entry(tmp_path):
    path = write_xlsx(tmp_path / "p.xlsx", [("שם פרטי", "שם משפחה"), ("דנה", "לוי")])
    assert names_in_db(make_app(tmp_path, path)) == ["Lecturer (demo)", "דנה לוי"]


def test_missing_list_adds_nothing_so_it_loads_later(tmp_path):
    missing = tmp_path / "not_there_yet.xlsx"
    assert names_in_db(make_app(tmp_path, missing)) == []

    write_xlsx(missing, [("שם פרטי", "שם משפחה"), ("דנה", "לוי")])   # the file arrives
    assert names_in_db(make_app(tmp_path, missing)) == ["Lecturer (demo)", "דנה לוי"]


def test_restart_does_not_duplicate_students(tmp_path):
    path = write_xlsx(tmp_path / "p.xlsx", [("שם פרטי", "שם משפחה"), ("דנה", "לוי")])
    make_app(tmp_path, path)
    assert names_in_db(make_app(tmp_path, path)) == ["Lecturer (demo)", "דנה לוי"]
