import pytest

from app.services.attendance_service import CheckInError


def student_id(service, name):
    return next(s.id for s in service.list_students() if s.name == name)


def test_students_are_loaded_from_csv(service):
    assert [s.name for s in service.list_students()] == ["Alice", "Bob", "Carol"]


def test_successful_check_in(service):
    session = service.start_session("Lecture 1")
    record = service.check_in(session.id, student_id(service, "Alice"), "phone-1")
    assert record.student_name == "Alice"
    assert [c.student_name for c in service.checkins(session.id)] == ["Alice"]


def test_empty_title_gets_a_default(service):
    assert service.start_session("   ").title.startswith("Lecture ")


def test_same_student_cannot_check_in_twice(service):
    session = service.start_session("L")
    alice = student_id(service, "Alice")
    service.check_in(session.id, alice, "phone-1")
    with pytest.raises(CheckInError, match="already checked in"):
        service.check_in(session.id, alice, "phone-2")


def test_one_phone_cannot_check_in_two_students(service):
    session = service.start_session("L")
    service.check_in(session.id, student_id(service, "Alice"), "phone-1")
    with pytest.raises(CheckInError, match="phone was already used"):
        service.check_in(session.id, student_id(service, "Bob"), "phone-1")


def test_same_phone_can_be_used_in_a_different_lecture(service):
    first, second = service.start_session("L1"), service.start_session("L2")
    alice = student_id(service, "Alice")
    service.check_in(first.id, alice, "phone-1")
    service.check_in(second.id, alice, "phone-1")  # no error


def test_closed_session_refuses_check_in(service):
    session = service.start_session("L")
    service.close_session(session.id)
    with pytest.raises(CheckInError, match="closed"):
        service.check_in(session.id, student_id(service, "Alice"), "phone-1")


def test_unknown_session_and_student_are_refused(service):
    with pytest.raises(CheckInError):
        service.check_in(999, student_id(service, "Alice"), "phone-1")
    session = service.start_session("L")
    with pytest.raises(CheckInError):
        service.check_in(session.id, 999, "phone-1")


def test_report_lists_present_and_absent_students(service):
    session = service.start_session("L")
    service.check_in(session.id, student_id(service, "Bob"), "phone-1")
    report = {row.student.name: row.present for row in service.report(session.id)}
    assert report == {"Alice": False, "Bob": True, "Carol": False}


def test_demo_entry_can_check_in_but_is_not_in_the_attendance_file(service):
    # "Lecturer (demo)" lets the lecturer try check-in in class; it is not a student,
    # so it must not appear as "Absent" in the file or count in the class size.
    service._students.add_many(["Lecturer (demo)"])
    service._demo_names = frozenset({"Lecturer (demo)"})
    session = service.start_session("L")
    service.check_in(session.id, student_id(service, "Lecturer (demo)"), "phone-1")
    assert "Lecturer (demo)" in [s.name for s in service.list_students()]   # can still check in
    assert [s.name for s in service.class_students()] == ["Alice", "Bob", "Carol"]
    assert [row.student.name for row in service.report(session.id)] == ["Alice", "Bob", "Carol"]
