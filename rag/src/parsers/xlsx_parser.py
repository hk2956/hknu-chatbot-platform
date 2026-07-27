from __future__ import annotations

from pathlib import Path

from openpyxl import load_workbook

from src.models import ParsedElement
from src.parsers.base import ParserError


class XlsxParser:
    name = "openpyxl"

    def __init__(self, ext: str = "xlsx") -> None:
        self.source_type = "xlsx" if ext.lower().lstrip(".") == "xlxs" else ext.lower().lstrip(".")

    async def parse(self, path: Path) -> list[ParsedElement]:
        if self.source_type == "xls":
            return self._parse_xls(path)
        return self._parse_xlsx(path)

    def _parse_xlsx(self, path: Path) -> list[ParsedElement]:
        workbook = load_workbook(str(path), read_only=True, data_only=True)
        elements: list[ParsedElement] = []
        order = 0
        for sheet in workbook.worksheets:
            block: list[str] = []
            rows_block: list[list[str]] = []
            start_row = 1
            for row_idx, row in enumerate(sheet.iter_rows(values_only=True), start=1):
                row_values = self._row_values(row)
                cells = [value for value in row_values if value]
                if cells:
                    block.append(" | ".join(cells))
                    rows_block.append(row_values)
                if len(block) >= 40:
                    elements.append(
                        ParsedElement(
                            source_type="xlsx",
                            element_type="table",
                            sheet_name=sheet.title,
                            text="\n".join(block),
                            raw={"start_row": start_row, "end_row": row_idx, "rows": rows_block},
                            sort_order=order,
                        )
                    )
                    order += 1
                    block = []
                    rows_block = []
                    start_row = row_idx + 1
            if block:
                elements.append(
                    ParsedElement(
                        source_type="xlsx",
                        element_type="table",
                        sheet_name=sheet.title,
                        text="\n".join(block),
                        raw={"start_row": start_row, "rows": rows_block},
                        sort_order=order,
                    )
                )
                order += 1
        return elements

    def _parse_xls(self, path: Path) -> list[ParsedElement]:
        try:
            import xlrd
        except Exception as exc:
            raise ParserError("xlrd is not installed") from exc

        workbook = xlrd.open_workbook(str(path))
        elements: list[ParsedElement] = []
        order = 0
        for sheet in workbook.sheets():
            block: list[str] = []
            rows_block: list[list[str]] = []
            start_row = 1
            for row_idx in range(sheet.nrows):
                row_values = []
                for col_idx in range(sheet.ncols):
                    value = sheet.cell_value(row_idx, col_idx)
                    row_values.append("" if value in ("", None) else str(value).strip())
                row_values = self._trim_empty_tail(row_values)
                cells = [value for value in row_values if value]
                if cells:
                    block.append(" | ".join(cells))
                    rows_block.append(row_values)
                if len(block) >= 40:
                    elements.append(
                        ParsedElement(
                            source_type="xls",
                            element_type="table",
                            sheet_name=sheet.name,
                            text="\n".join(block),
                            raw={"start_row": start_row, "end_row": row_idx + 1, "rows": rows_block},
                            sort_order=order,
                        )
                    )
                    order += 1
                    block = []
                    rows_block = []
                    start_row = row_idx + 2
            if block:
                elements.append(
                    ParsedElement(
                        source_type="xls",
                        element_type="table",
                        sheet_name=sheet.name,
                        text="\n".join(block),
                        raw={"start_row": start_row, "rows": rows_block},
                        sort_order=order,
                    )
                )
                order += 1
        if not elements:
            raise ParserError("xls parser returned no text")
        return elements

    def _row_values(self, row) -> list[str]:
        values = ["" if value is None else str(value).strip() for value in row]
        return self._trim_empty_tail(values)

    def _trim_empty_tail(self, values: list[str]) -> list[str]:
        while values and not values[-1]:
            values.pop()
        return values
