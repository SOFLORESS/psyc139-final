import pytest
from pydantic import ValidationError

from scripts.import_onet import build_jobs
from src.schema.profile import (
    Interests,
    JobProfile,
    Profile,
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
VALUES = [
    "Achievement",
    "Working Conditions",
    "Recognition",
    "Relationships",
    "Support",
    "Independence",
]


def tsv(header, rows):
    return "\n".join("\t".join(r) for r in [header, *rows]) + "\n"


def score_file(code, names, scale, value="4.0"):
    header = ["O*NET-SOC Code", "Element ID", "Element Name", "Scale ID", "Data Value"]
    rows = [[code, "x", n, scale, value] for n in names]
    rows += [[code, "x", n, "IH", "7.0"] for n in names]  # other scale, ignored
    return tsv(header, rows)


def full_profile(score=0.5):
    return {
        "interests": {k: score for k in Interests.model_fields},
        "work_values": {k: score for k in WorkValues.model_fields},
    }


def test_normalize_onet_bounds():
    assert normalize_onet(1.0) == 0.0
    assert normalize_onet(7.0) == 1.0
    assert normalize_onet(4.0) == 0.5
    assert normalize_onet(0.0) == 0.0
    assert normalize_onet(9.0) == 1.0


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
    occ = tsv(
        ["O*NET-SOC Code", "Title", "Description"],
        [
            ["15-1252.00", "Software Developers", "Builds software."],
            ["11-1011.00", "Chief Executives", "No score data."],
        ],
    )
    jobs, skipped = build_jobs(
        occ,
        score_file("15-1252.00", INTERESTS, "OI", "7.0"),
        score_file("15-1252.00", VALUES, "EX", "4.0"),
    )
    assert skipped == 1
    [job] = jobs
    assert job.soc_code == "15-1252.00"
    assert job.profile.interests.investigative == 1.0
    assert job.profile.work_values.working_conditions == 0.5
