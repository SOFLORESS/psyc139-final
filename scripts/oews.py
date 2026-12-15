"""Read US wages from the BLS OEWS national file (national_M<year>_dl.xlsx).

BLS publishes the file once a year at https://www.bls.gov/oes/tables.htm
("National", all data). Pass the .xlsx, or the .zip it comes in, to
`python -m scripts.import_onet --wages PATH`.

The .xlsx is read with the standard library (an .xlsx is a zip of XML
files), so no spreadsheet package is needed.

BLS codes are 6-digit SOC codes (15-1252); O*NET codes add a 2-digit suffix
(15-1252.00, 29-2011.01). Every O*NET code takes the wages of its 6-digit
code. When BLS reports a 6-digit code only as part of a broader group
(e.g. 21-1014 within 21-1010 "Counselors"), the job takes the group's wages
and is marked broader_group.
"""

import io
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from src.schema.profile import Wages

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
_T = f"{{{NS['m']}}}t"


def _column(ref: str) -> str:
    return re.sub(r"\d", "", ref)


def read_xlsx(data: bytes) -> list[dict[str, str | None]]:
    """Rows of the first sheet of an .xlsx, as dicts keyed by the header row."""
    book = zipfile.ZipFile(io.BytesIO(data))
    names = set(book.namelist())
    shared: list[str] = []
    if "xl/sharedStrings.xml" in names:
        root = ET.fromstring(book.read("xl/sharedStrings.xml"))
        shared = [
            "".join(t.text or "" for t in si.iter(_T))
            for si in root.findall("m:si", NS)
        ]
    sheet = ET.fromstring(book.read("xl/worksheets/sheet1.xml"))

    def value(cell: ET.Element) -> str | None:
        kind = cell.get("t")
        if kind == "inlineStr":
            return "".join(t.text or "" for t in cell.iter(_T))
        v = cell.find("m:v", NS)
        if v is None or v.text is None:
            return None
        return shared[int(v.text)] if kind == "s" else v.text

    rows = sheet.find("m:sheetData", NS).findall("m:row", NS)
    if not rows:
        return []
    header = {_column(c.get("r")): value(c) for c in rows[0].findall("m:c", NS)}
    return [
        {
            header[col]: v
            for c in row.findall("m:c", NS)
            if (col := _column(c.get("r"))) in header
            for v in [value(c)]
        }
        for row in rows[1:]
    ]


def load_oews(path: Path) -> tuple[list[dict[str, str | None]], int]:
    """Read the OEWS national rows from an .xlsx or the .zip holding it.
    Returns the rows and the survey year (from the file name)."""
    data = path.read_bytes()
    name = path.name
    if path.suffix.lower() == ".zip":
        outer = zipfile.ZipFile(io.BytesIO(data))
        [inner] = [n for n in outer.namelist() if n.lower().endswith(".xlsx")]
        data, name = outer.read(inner), Path(inner).name
    match = re.search(r"(?:M|_)(\d{4})", name)
    if not match:
        raise ValueError(f"Cannot tell the OEWS year from the file name {name!r}.")
    return read_xlsx(data), int(match.group(1))


def _number(text: str | None) -> float | None:
    """A BLS figure, or None for '*' (not available), '#' (above the top
    reported wage) and '**' (employment not available)."""
    try:
        return float(text) if text not in (None, "") else None
    except ValueError:
        return None


def collect_wages(rows: list[dict[str, str | None]], year: int) -> dict[str, Wages]:
    """Wages per 6-digit SOC code, for detailed occupations and broad groups.
    Only the cross-industry national rows are used."""
    wages = {}
    for row in rows:
        if row.get("O_GROUP") not in ("detailed", "broad"):
            continue
        if row.get("AREA_TYPE") not in (None, "1") or row.get("NAICS") not in (
            None,
            "000000",
        ):
            continue
        employment = _number(row.get("TOT_EMP"))
        wages[row["OCC_CODE"]] = Wages(
            year=year,
            bls_code=row["OCC_CODE"],
            bls_title=row["OCC_TITLE"],
            employment=None if employment is None else int(employment),
            mean=_number(row.get("A_MEAN")),
            pct10=_number(row.get("A_PCT10")),
            pct25=_number(row.get("A_PCT25")),
            median=_number(row.get("A_MEDIAN")),
            pct75=_number(row.get("A_PCT75")),
            pct90=_number(row.get("A_PCT90")),
            hourly_median=_number(row.get("H_MEDIAN")),
        )
    return wages


def wages_for(onet_code: str, wages: dict[str, Wages]) -> Wages | None:
    """The wages for an O*NET code: its 6-digit code's, else its broad group's."""
    soc = onet_code[:7]
    if soc in wages:
        return wages[soc]
    group = wages.get(soc[:6] + "0")
    return group.model_copy(update={"broader_group": True}) if group else None
