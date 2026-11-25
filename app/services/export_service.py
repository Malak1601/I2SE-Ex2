"""Turn an attendance report into a downloadable CSV or Excel file."""
import csv
import io

from openpyxl import Workbook
from openpyxl.styles import Font

from ..models import AttendanceRow, ClassSession


class AttendanceExporter:
    HEADERS = ("Student", "Status", "Checked in at")

    @staticmethod
    def _format_time(iso: str | None) -> str:
        # '2026-11-24T10:05:12+02:00' -> '2026-11-24 10:05:12'
        return iso[:19].replace("T", " ") if iso else ""

    def _rows(self, rows: list[AttendanceRow]):
        for r in rows:
            yield (r.student.name, "Present" if r.present else "Absent",
                   self._format_time(r.checked_in_at))

    def to_csv(self, rows: list[AttendanceRow]) -> bytes:
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(self.HEADERS)
        writer.writerows(self._rows(rows))
        # "utf-8-sig" adds a marker that makes Excel show Hebrew/Arabic names correctly.
        return buf.getvalue().encode("utf-8-sig")

    def to_xlsx(self, session: ClassSession, rows: list[AttendanceRow]) -> bytes:
        wb = Workbook()
        ws = wb.active
        ws.title = "Attendance"
        present = sum(r.present for r in rows)
        ws.append([session.title])
        ws.append([f"Present: {present} / {len(rows)}"])
        ws.append([])
        ws.append(list(self.HEADERS))
        for cell in ws[1] + ws[4]:
            cell.font = Font(bold=True)
        for row in self._rows(rows):
            ws.append(list(row))
        ws.column_dimensions["A"].width = 30
        ws.column_dimensions["B"].width = 10
        ws.column_dimensions["C"].width = 22
        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()
