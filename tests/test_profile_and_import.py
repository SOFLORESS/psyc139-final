import csv
import io

import pytest
from pydantic import ValidationError

from scripts.import_onet import build_jobs
from src.schema.profile import (
    ONET_WORK_STYLE_NAMES,
    ONET_WORK_VALUE_NAMES,
    Interests,
    JobProfile,
    Profile,
    WorkStyles,
    WorkValues,
    normalize_onet,
)

INTERESTS = [
    "Realistic",
    "Investigative",
    "Artistic",
    "Social",
    "Enterprising",
    "Conventional",
]
STYLES = list(ONET_WORK_STYLE_NAMES)
VALUES = list(ONET_WORK_VALUE_NAMES)


def table(header, rows, delimiter=","):
    out = io.StringIO()
    csv.writer(out, delimiter=delimiter, lineterminator="\r\n").writerows(
        [header, *rows]
    )
    return out.getvalue()


def score_file(code, names, scale, value="4.0", delimiter=","):
    header = ["O*NET-SOC Code", "Element ID", "Element Name", "Scale ID", "Data Value"]
    rows = [[code, "x", n, scale, value] for n in names]
    rows += [[code, "x", n, "DR", "9.0"] for n in names]  # other scale, ignored
    return table(header, rows, delimiter)


def full_profile(score=0.5):
    return {
        "interests": {k: score for k in Interests.model_fields},
        "work_values": {k: score for k in WorkValues.model_fields},
        "work_styles": {k: score for k in WorkStyles.model_fields},
    }


def test_normalize_onet_bounds():
    assert normalize_onet(1.0) == 0.0
    assert normalize_onet(7.0) == 1.0
    assert normalize_onet(4.0) == 0.5
    assert normalize_onet(0.0) == 0.0
    assert normalize_onet(9.0) == 1.0
    assert normalize_onet(-3.0, "WI") == 0.0
    assert normalize_onet(0.0, "WI") == 0.5
    assert normalize_onet(3.0, "WI") == 1.0


def test_profile_accepts_valid_scores():
    p = Profile.model_validate(full_profile())
    assert p.interests.social == 0.5


@pytest.mark.parametrize("bad", [-0.1, 1.1])
def test_profile_rejects_out_of_range(bad):
    with pytest.raises(ValidationError):
        Profile.model_validate(full_profile(bad))


def test_profile_rejects_missing_dimension():
    data = full_profile()
    del data["interests"]["social"]
    with pytest.raises(ValidationError):
        Profile.model_validate(data)


def test_profile_rejects_unknown_dimension():
    data = full_profile()
    data["interests"]["curiosity"] = 0.5
    with pytest.raises(ValidationError):
        Profile.model_validate(data)


def test_job_profile_rejects_bad_soc_code():
    with pytest.raises(ValidationError):
        JobProfile(
            soc_code="1511", title="X", profile=Profile.model_validate(full_profile())
        )


def test_build_jobs_maps_onet_files():
    occ = table(
        ["O*NET-SOC Code", "Title", "Description"],
        [
            ["15-1252.00", "Software Developers", "Builds software, apps."],
            ["11-1011.00", "Chief Executives", "No score data."],
        ],
    )
    jobs, skipped = build_jobs(
        occ,
        score_file("15-1252.00", INTERESTS, "OI", "7.0"),
        score_file("15-1252.00", STYLES, "WI", "0.0"),
        score_file("15-1252.00", VALUES, "EX", "1.0", delimiter="\t"),
    )
    assert skipped == 1
    [job] = jobs
    assert job.soc_code == "15-1252.00"
    assert job.profile.interests.investigative == 1.0
    assert job.profile.work_styles.intellectual_curiosity == 0.5
    assert job.profile.work_values.independence == 0.0


def test_build_jobs_keeps_occupation_missing_work_values():
    occ = table(
        ["O*NET-SOC Code", "Title", "Description"],
        [["15-1252.00", "Software Developers", "Builds software."]],
    )
    jobs, skipped = build_jobs(
        occ,
        score_file("15-1252.00", INTERESTS, "OI"),
        score_file("15-1252.00", STYLES, "WI", "0.0"),
        score_file("15-1252.00", VALUES[:-1], "EX", delimiter="\t"),
    )
    assert skipped == 0
    [job] = jobs
    assert job.profile.work_values is None


def test_build_jobs_skips_occupation_missing_work_styles():
    occ = table(
        ["O*NET-SOC Code", "Title", "Description"],
        [["15-1252.00", "Software Developers", "Builds software."]],
    )
    jobs, skipped = build_jobs(
        occ,
        score_file("15-1252.00", INTERESTS, "OI"),
        score_file("15-1252.00", STYLES[:-1], "WI", "0.0"),
        score_file("15-1252.00", VALUES, "EX", delimiter="\t"),
    )
    assert jobs == []
    assert skipped == 1


def test_student_profile_requires_work_values():
    data = full_profile()
    del data["work_values"]
    with pytest.raises(ValidationError):
        Profile.model_validate(data)


def test_normalize_onet_work_values_scale():
    assert normalize_onet(1.0, "EX") == 0.0
    assert normalize_onet(7.0, "EX") == 1.0
