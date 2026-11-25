"""Read the class list (who can check in) from the lecturer's file.

Supported files:
- The Moodle participants export the lecturer gave us (.xlsx or .csv), with the
  columns in Hebrew (שם פרטי, שם משפחה, דוא"ל, קבוצות) or English
  (First name, Last name, Email address, Groups).
- A simple CSV with a single `name` column (our placeholder list).

Privacy (the assignment says: no personal information): only the student's
full NAME is kept. Emails and groups in the file are ignored and never stored.
"""
import csv
from pathlib import Path

from openpyxl import load_workbook

# Accepted column titles, compared after strip() + lower().
NAME_COLUMNS = {"name", "full name", "שם", "שם מלא"}
FIRST_NAME_COLUMNS = {"first name", "firstname", "שם פרטי"}
LAST_NAME_COLUMNS = {"last name", "lastname", "surname", "שם משפחה"}


class ClassListError(ValueError):
    """The file could not be understood as a class list."""


class ClassListReader:
    def read(self, path: str | Path) -> list[str]:
        """Return the students' full names, in file order, without blanks or repeats."""
        path = Path(path)
        suffix = path.suffix.lower()
        if suffix == ".xlsx":
            rows = self._xlsx_rows(path)
        elif suffix == ".csv":
            rows = self._csv_rows(path)
        else:
            raise ClassListError(f"{path.name}: expected an .xlsx or .csv file")
        if not rows:
            raise ClassListError(f"{path.name} is empty")
        return self._names(rows[0], rows[1:], path.name)

    # ----- file formats ------------------------------------------------------
    @staticmethod
    def _xlsx_rows(path: Path) -> list[tuple]:
        workbook = load_workbook(path, read_only=True, data_only=True)
        try:
            return [row for row in workbook.active.iter_rows(values_only=True)]
        finally:
            workbook.close()

    @staticmethod
    def _csv_rows(path: Path) -> list[tuple]:
        # utf-8-sig also accepts files saved by Excel (which start with a BOM marker).
        with open(path, newline="", encoding="utf-8-sig") as f:
            return [tuple(row) for row in csv.reader(f)]

    # ----- finding the names -------------------------------------------------
    @staticmethod
    def _clean(value) -> str:
        # Collapse repeated spaces: "  דנה   לוי " -> "דנה לוי"
        return " ".join(str(value).split()) if value is not None else ""

    @staticmethod
    def _find(header: list[str], accepted: set[str]) -> int | None:
        for i, title in enumerate(header):
            if title in accepted:
                return i
        return None

    def _names(self, header_row: tuple, data_rows: list[tuple], file_name: str) -> list[str]:
        header = [self._clean(h).lower() for h in header_row]
        name_col = self._find(header, NAME_COLUMNS)
        first_col = self._find(header, FIRST_NAME_COLUMNS)
        last_col = self._find(header, LAST_NAME_COLUMNS)
        if name_col is None and (first_col is None or last_col is None):
            raise ClassListError(
                f"{file_name}: could not find the name columns. Expected 'name', or "
                f"'first name' + 'last name' (or שם פרטי + שם משפחה). Found: {header_row}"
            )

        def cell(row: tuple, col: int) -> str:
            return self._clean(row[col]) if col < len(row) else ""

        names: list[str] = []
        seen: set[str] = set()
        for row in data_rows:
            if name_col is not None:
                full = cell(row, name_col)
            else:
                full = f"{cell(row, first_col)} {cell(row, last_col)}".strip()
            if full and full not in seen:
                seen.add(full)
                names.append(full)
        return names
