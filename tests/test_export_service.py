import csv
import io

from openpyxl import load_workbook

from app.models import AttendanceRow, ClassSession, Student
from app.services.export_service import AttendanceExporter

SESSION = ClassSession(1, "Lecture 1", "2026-11-24T10:00:00+02:00")
ROWS = [
    AttendanceRow(Student(1, "Alice"), "2026-11-24T10:05:12+02:00"),
    AttendanceRow(Student(2, "דנה"), None),  # non-English names must survive export
]


def test_csv_export():
    data = AttendanceExporter().to_csv(ROWS)
    assert data.startswith(b"\xef\xbb\xbf")  # BOM so Excel detects UTF-8
    rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
    assert rows == [
        ["Student", "Status", "Checked in at"],
        ["Alice", "Present", "2026-11-24 10:05:12"],
        ["דנה", "Absent", ""],
    ]


def test_xlsx_export():
    data = AttendanceExporter().to_xlsx(SESSION, ROWS)
    ws = load_workbook(io.BytesIO(data)).active
    values = [list(r) for r in ws.iter_rows(values_only=True)]
    assert values[0][0] == "Lecture 1"
    assert values[1][0] == "Present: 1 / 2"
    assert values[3] == ["Student", "Status", "Checked in at"]
    assert values[4] == ["Alice", "Present", "2026-11-24 10:05:12"]
    assert values[5][:2] == ["דנה", "Absent"]
