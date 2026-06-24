"""Small dependency-free XLSX reader used by the data import scripts.

It reads cell values directly from the Open XML files inside an .xlsx archive.
The application itself never needs to parse Excel after the SQLite database is built.
"""
from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator
from xml.etree import ElementTree as ET

MAIN_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
OFFICE_REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
NS = {"m": MAIN_NS, "r": OFFICE_REL_NS, "p": PACKAGE_REL_NS}
_COLUMN_RE = re.compile(r"([A-Z]+)")


def _column_index(reference: str) -> int:
    match = _COLUMN_RE.match(reference)
    if not match:
        return 0
    value = 0
    for character in match.group(1):
        value = value * 26 + ord(character) - 64
    return value - 1


@dataclass(frozen=True)
class SheetInfo:
    name: str
    path: str


class XlsxWorkbook:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        if not self.path.exists():
            raise FileNotFoundError(self.path)
        self._shared_strings: list[str] | None = None
        self._sheets = self._read_sheet_map()

    @property
    def sheet_names(self) -> list[str]:
        return list(self._sheets)

    def _read_sheet_map(self) -> dict[str, SheetInfo]:
        with zipfile.ZipFile(self.path) as archive:
            workbook = ET.fromstring(archive.read("xl/workbook.xml"))
            relationships = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
            relation_map = {
                relation.attrib["Id"]: relation.attrib["Target"]
                for relation in relationships
            }
            result: dict[str, SheetInfo] = {}
            sheets = workbook.find("m:sheets", NS)
            if sheets is None:
                return result
            for sheet in sheets:
                relationship_id = sheet.attrib[f"{{{OFFICE_REL_NS}}}id"]
                target = relation_map[relationship_id]
                if target.startswith("/"):
                    sheet_path = target.lstrip("/")
                else:
                    sheet_path = "xl/" + target.lstrip("/")
                name = sheet.attrib["name"]
                result[name] = SheetInfo(name=name, path=sheet_path)
            return result

    def _load_shared_strings(self) -> list[str]:
        if self._shared_strings is not None:
            return self._shared_strings
        strings: list[str] = []
        with zipfile.ZipFile(self.path) as archive:
            if "xl/sharedStrings.xml" not in archive.namelist():
                self._shared_strings = strings
                return strings
            with archive.open("xl/sharedStrings.xml") as source:
                for _, element in ET.iterparse(source, events=("end",)):
                    if element.tag == f"{{{MAIN_NS}}}si":
                        strings.append(
                            "".join(
                                node.text or ""
                                for node in element.iter()
                                if node.tag == f"{{{MAIN_NS}}}t"
                            )
                        )
                        element.clear()
        self._shared_strings = strings
        return strings

    def iter_rows(self, sheet_name: str) -> Iterator[list[object | None]]:
        if sheet_name not in self._sheets:
            raise KeyError(f"Unknown sheet {sheet_name!r}; found {self.sheet_names}")
        shared_strings = self._load_shared_strings()
        sheet_path = self._sheets[sheet_name].path
        with zipfile.ZipFile(self.path) as archive, archive.open(sheet_path) as source:
            for _, element in ET.iterparse(source, events=("end",)):
                if element.tag != f"{{{MAIN_NS}}}row":
                    continue
                cells: dict[int, object | None] = {}
                for cell in element:
                    if cell.tag != f"{{{MAIN_NS}}}c":
                        continue
                    index = _column_index(cell.attrib.get("r", "A1"))
                    cell_type = cell.attrib.get("t")
                    value_node = next(
                        (child for child in cell if child.tag == f"{{{MAIN_NS}}}v"),
                        None,
                    )
                    raw_value = value_node.text if value_node is not None else None
                    if cell_type == "inlineStr":
                        value: object | None = "".join(
                            node.text or ""
                            for node in cell.iter()
                            if node.tag == f"{{{MAIN_NS}}}t"
                        )
                    elif cell_type == "s" and raw_value is not None:
                        value = shared_strings[int(raw_value)]
                    elif cell_type == "b":
                        value = raw_value == "1"
                    else:
                        value = raw_value
                    cells[index] = value
                if cells:
                    row: list[object | None] = [None] * (max(cells) + 1)
                    for index, value in cells.items():
                        row[index] = value
                    yield row
                element.clear()

    def iter_dicts(self, sheet_name: str) -> Iterator[dict[str, object | None]]:
        rows = self.iter_rows(sheet_name)
        try:
            header_row = next(rows)
        except StopIteration:
            return
        headers = [str(value or "").strip() for value in header_row]
        for row in rows:
            padded = row + [None] * max(0, len(headers) - len(row))
            yield {headers[index]: padded[index] for index in range(len(headers))}
