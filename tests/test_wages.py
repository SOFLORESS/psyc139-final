import io
import zipfile

import pytest
from pydantic import ValidationError

from scripts.import_onet import attach_wages, summary
from scripts.oews import collect_wages, load_oews, read_xlsx, wages_for
from src.matching import rank
from src.schema.profile import JobProfile, JobTraits, Wages
from src.schema.student import StudentProfile
from tests.test_profile_and_import import full_profile

HEADER = [
    "AREA_TYPE",
    "NAICS",
    "OCC_CODE",
    "OCC_TITLE",
    "O_GROUP",
    "TOT_EMP",
    "A_MEAN",
    "A_PCT10",
    "A_PCT25",
    "A_MEDIAN",
    "A_PCT75",
    "A_PCT90",
    "H_MEDIAN",
]
ROWS = [
    ["1", "000000", "00-0000", "All Occupations", "total", "1000", "1", "1", "1", "1", "1", "1", "1"],
    ["1", "000000", "15-1252", "Software Developers", "detailed", "1687890", "148100", "82460", "105210", "135980", "171980", "#", "65.38"],
    ["1", "000000", "21-1010", "Counselors", "broad", "1035300", "66300", "39250", "47560", "60320", "78260", "100900", "29"],
    ["1", "000000", "27-2011", "Actors", "detailed", "**", "*", "*", "*", "*", "*", "*", "29.05"],
    ["1", "000000", "11-1000", "Top Executives", "minor", "5", "1", "1", "1", "1", "1", "1", "1"],
]  # fmt: skip


def column(i):
    name = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        name = chr(65 + r) + name
    return name


def xlsx(rows):
    """A minimal .xlsx: shared strings for text, numbers inline, as Excel writes."""
    strings, sheet_rows = [], []
    for r, row in enumerate(rows, start=1):
        cells = []
        for c, value in enumerate(row):
            ref = f"{column(c)}{r}"
            try:
                float(value)
                cells.append(f'<c r="{ref}"><v>{value}</v></c>')
            except ValueError:
                strings.append(value)
                cells.append(f'<c r="{ref}" t="s"><v>{len(strings) - 1}</v></c>')
        sheet_rows.append(f'<row r="{r}">{"".join(cells)}</row>')
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    shared = "".join(f"<si><t>{s}</t></si>" for s in strings)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("xl/sharedStrings.xml", f"<sst {ns}>{shared}</sst>")
        z.writestr(
            "xl/worksheets/sheet1.xml",
            f"<worksheet {ns}><sheetData>{''.join(sheet_rows)}</sheetData></worksheet>",
        )
    return out.getvalue()


def wages_table():
    return collect_wages(read_xlsx(xlsx([HEADER, *ROWS])), 2025)


def job(code, wages=None):
    data = full_profile()
    data["wages"] = wages
    return JobProfile(soc_code=code, title=f"Job {code}", profile=JobTraits(**data))


# --- reading the BLS file ---


def test_read_xlsx_maps_header_to_values():
    [row] = read_xlsx(xlsx([["OCC_CODE", "A_MEDIAN"], ["15-1252", "135980"]]))
    assert row == {"OCC_CODE": "15-1252", "A_MEDIAN": "135980"}


def test_collect_wages_keeps_detailed_and_broad_rows():
    wages = wages_table()
    assert set(wages) == {"15-1252", "21-1010", "27-2011"}
    dev = wages["15-1252"]
    assert dev.median == 135980 and dev.year == 2025 and dev.employment == 1687890
    assert dev.pct90 is None  # '#': above the top wage BLS reports


def test_hourly_only_occupation_has_no_yearly_wages():
    actors = wages_table()["27-2011"]
    assert actors.median is None and actors.employment is None
    assert actors.hourly_median == 29.05


def test_wages_for_inherits_and_falls_back():
    wages = wages_table()
    assert wages_for("15-1252.00", wages).median == 135980
    assert wages_for("15-1252.01", wages).median == 135980  # .01 inherits
    assert wages_for("15-1252.00", wages).broader_group is False
    counselors = wages_for("21-1014.00", wages)
    assert counselors.bls_title == "Counselors" and counselors.broader_group
    assert wages["21-1010"].broader_group is False  # table not changed
    assert wages_for("11-1031.00", wages) is None


def test_load_oews_from_zip_reads_year(tmp_path):
    path = tmp_path / "oesm25nat.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("oesm25nat/national_M2025_dl.xlsx", xlsx([HEADER, *ROWS]))
    rows, year = load_oews(path)
    assert year == 2025
    assert len(rows) == len(ROWS)


def test_load_oews_needs_year_in_name(tmp_path):
    path = tmp_path / "wages.xlsx"
    path.write_bytes(xlsx([HEADER]))
    with pytest.raises(ValueError):
        load_oews(path)


def test_wages_reject_bad_values():
    with pytest.raises(ValidationError):
        Wages(year=2025, bls_code="15-1252.00", bls_title="x")
    with pytest.raises(ValidationError):
        Wages(year=2025, bls_code="15-1252", bls_title="x", median=-1)


# --- import ---


def test_attach_wages_and_summary():
    jobs = attach_wages([job("15-1252.00"), job("11-1031.00")], wages_table())
    assert jobs[0].profile.wages.median == 135980
    assert jobs[1].profile.wages is None
    assert "1 without yearly wages" in summary(jobs, 0)


# --- notes and the salary filter ---


def test_wage_notes():
    wages = wages_table()
    assert any("No yearly wage" in n for n in job("11-1031.00").data_notes())
    actors = job("27-2011.00", wages_for("27-2011.00", wages))
    assert any("No yearly wage" in n for n in actors.data_notes())
    counselor = job("21-1014.00", wages_for("21-1014.00", wages))
    assert any("broader BLS group 'Counselors'" in n for n in counselor.data_notes())
    dev = job("15-1252.00", wages_for("15-1252.00", wages))
    assert not any("age" in n for n in dev.data_notes())


def test_min_salary_filters_and_notes_unknown():
    wages = wages_table()
    jobs = [
        job("15-1252.00", wages_for("15-1252.00", wages)),  # 135,980
        job("21-1014.00", wages_for("21-1014.00", wages)),  # 60,320
        job("11-1031.00"),  # no wage data
    ]
    s = StudentProfile.model_validate({**full_profile(), "min_salary": 70000})
    ranking = rank(s, jobs)
    assert ranking.filtered_out == 1
    kept = {m.soc_code: m for m in ranking.matches}
    assert set(kept) == {"15-1252.00", "11-1031.00"}
    assert any(
        "minimum salary could not be checked" in n for n in kept["11-1031.00"].notes
    )
    assert not any("minimum salary" in n for n in kept["15-1252.00"].notes)


def test_no_min_salary_keeps_every_job():
    s = StudentProfile.model_validate(full_profile())
    assert rank(s, [job("11-1031.00")]).filtered_out == 0


def test_min_salary_cannot_be_negative():
    with pytest.raises(ValidationError):
        StudentProfile.model_validate({**full_profile(), "min_salary": -1})
