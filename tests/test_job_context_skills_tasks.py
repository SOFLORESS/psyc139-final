import pytest
from pydantic import ValidationError

from scripts.import_onet import build_jobs, summary
from src.embeddings import DIMENSIONS, EmbeddingError, embed, to_pgvector
from src.schema.profile import (
    ONET_SKILL_NAMES,
    ONET_WORK_CONTEXT_NAMES,
    JobProfile,
    JobTraits,
    Skills,
    WorkContextScores,
    normalize_onet,
)
from tests.test_profile_and_import import (
    INTERESTS,
    STYLES,
    VALUES,
    full_profile,
    score_file,
    table,
)

CODE = "15-1252.00"
CONTEXT_CX = [
    n for n in ONET_WORK_CONTEXT_NAMES if n != "Duration of Typical Work Week"
]
SKILLS = list(ONET_SKILL_NAMES)
TASK_HEADER = ["O*NET-SOC Code", "Task ID", "Task", "Task Type"]


def occupations(*codes):
    return table(
        ["O*NET-SOC Code", "Title", "Description"],
        [[c, f"Job {c}", "Does things."] for c in codes],
    )


def context_file(code=CODE, cx=CONTEXT_CX, cx_value="5.0", ct_value="3.0"):
    header = ["O*NET-SOC Code", "Element ID", "Element Name", "Scale ID", "Data Value"]
    rows = [[code, "x", n, "CX", cx_value] for n in cx]
    rows += [[code, "x", n, "CXP", "0.9"] for n in cx]  # category shares, ignored
    rows.append([code, "x", "Duration of Typical Work Week", "CT", ct_value])
    rows.append([code, "x", "Spend Time Climbing Ladders", "CX", "5.0"])  # unused
    return table(header, rows)


def jobs_for(code=CODE, **files):
    return build_jobs(
        occupations(code),
        score_file(code, INTERESTS, "OI"),
        score_file(code, STYLES, "WI", "0.0"),
        score_file(code, VALUES, "EX", delimiter="\t"),
        **files,
    )


# --- schema ---


def test_job_traits_accept_context_and_skills():
    data = full_profile()
    data["work_context"] = {k: 0.5 for k in WorkContextScores.model_fields}
    data["skills"] = {k: 0.5 for k in Skills.model_fields}
    traits = JobTraits.model_validate(data)
    assert traits.work_context.teamwork == 0.5
    assert traits.skills.programming == 0.5


def test_job_traits_context_and_skills_are_optional():
    traits = JobTraits.model_validate(full_profile())
    assert traits.work_context is None
    assert traits.skills is None


@pytest.mark.parametrize("bad", [-0.1, 1.1])
def test_work_context_rejects_out_of_range(bad):
    with pytest.raises(ValidationError):
        WorkContextScores.model_validate(
            {k: bad for k in WorkContextScores.model_fields}
        )


def test_skills_reject_missing_and_unknown():
    data = {k: 0.5 for k in Skills.model_fields}
    with pytest.raises(ValidationError):
        Skills.model_validate({**data, "juggling": 0.5})
    del data["writing"]
    with pytest.raises(ValidationError):
        Skills.model_validate(data)


def test_onet_names_cover_every_dimension():
    assert set(ONET_WORK_CONTEXT_NAMES.values()) == set(WorkContextScores.model_fields)
    assert set(ONET_SKILL_NAMES.values()) == set(Skills.model_fields)
    assert "Management of Financial Resources" in ONET_SKILL_NAMES
    assert "Judgment and Decision Making" in ONET_SKILL_NAMES


def test_normalize_new_scales():
    assert normalize_onet(1.0, "CX") == 0.0
    assert normalize_onet(5.0, "CX") == 1.0
    assert normalize_onet(2.0, "CT") == 0.5
    assert normalize_onet(3.0, "IM") == 0.5


# --- import ---


def test_build_jobs_maps_work_context_including_work_week():
    [job], skipped = jobs_for(work_context=context_file(cx_value="5.0", ct_value="1.0"))
    assert skipped == 0
    assert job.profile.work_context.teamwork == 1.0
    assert job.profile.work_context.long_hours == 0.0


def test_build_jobs_merges_both_skills_files():
    essential = score_file(CODE, SKILLS[:10], "IM", "5.0")
    transferable = score_file(CODE, SKILLS[10:], "IM", "1.0")
    [job], _ = jobs_for(skills=[essential, transferable])
    assert job.profile.skills.writing == 1.0
    assert job.profile.skills.programming == 0.0


def test_build_jobs_keeps_job_with_incomplete_context_or_skills():
    [job], skipped = jobs_for(
        work_context=context_file(cx=CONTEXT_CX[:-1]),
        skills=[score_file(CODE, SKILLS[:10], "IM")],  # transferable file missing
    )
    assert skipped == 0
    assert job.profile.work_context is None
    assert job.profile.skills is None


def test_build_jobs_without_new_files_still_works():
    [job], _ = jobs_for()
    assert job.profile.work_context is None
    assert job.profile.skills is None
    assert job.tasks == []


def test_build_jobs_uses_core_tasks():
    tasks = table(
        TASK_HEADER,
        [
            [CODE, "1", "Write code.", "Core"],
            [CODE, "2", "Order supplies.", "Supplemental"],
            [CODE, "3", "Test code.", "Core"],
            [CODE, "4", "  ", "Core"],
        ],
    )
    [job], _ = jobs_for(tasks=tasks)
    assert job.tasks == ["Write code.", "Test code."]
    assert job.embedding_text() == f"Job {CODE}: Does things.\nWrite code.\nTest code."


def test_build_jobs_falls_back_to_all_tasks_without_core():
    tasks = table(
        TASK_HEADER,
        [[CODE, "1", "Order supplies.", "Supplemental"], [CODE, "2", "Clean.", ""]],
    )
    [job], _ = jobs_for(tasks=tasks)
    assert job.tasks == ["Order supplies.", "Clean."]


def test_summary_counts_missing_optional_data():
    jobs, skipped = jobs_for()
    line = summary(jobs, skipped)
    assert "Imported 1 occupations" in line
    assert "1 without work context" in line
    assert "1 without tasks" in line


# --- embeddings (Voyage is mocked) ---


def fake_voyage(calls, vector=None, count=None, shuffle=False):
    def post(url, headers, body):
        calls.append(body)
        n = len(body["input"]) if count is None else count
        data = [
            {"index": i, "embedding": vector or [float(i)] * DIMENSIONS}
            for i in range(n)
        ]
        return {"data": data[::-1] if shuffle else data}

    return post


def test_embed_batches_and_keeps_order():
    calls = []
    vectors = embed(
        [f"t{i}" for i in range(70)],
        "document",
        api_key="k",
        post=fake_voyage(calls, shuffle=True),
    )
    assert [len(c["input"]) for c in calls] == [64, 6]
    assert calls[0]["input_type"] == "document"
    assert calls[0]["output_dimension"] == DIMENSIONS
    assert len(vectors) == 70
    assert vectors[1][0] == 1.0 and vectors[64][0] == 0.0


@pytest.mark.parametrize(
    "post",
    [
        lambda u, h, b: {"data": []},
        lambda u, h, b: {"error": "bad request"},
        lambda u, h, b: [],
        lambda u, h, b: {"data": [{"index": 0, "embedding": [0.1]}]},
        lambda u, h, b: {"data": [{"index": 0, "embedding": ["x"] * DIMENSIONS}]},
        lambda u, h, b: {"data": [{"index": 5, "embedding": [0.1] * DIMENSIONS}]},
        lambda u, h, b: {"data": [{"embedding": [0.1] * DIMENSIONS}]},
    ],
)
def test_embed_rejects_malformed_responses(post):
    with pytest.raises(EmbeddingError):
        embed(["one text"], "query", api_key="k", post=post)


def test_embed_requires_api_key(monkeypatch):
    monkeypatch.delenv("VOYAGE_API_KEY", raising=False)
    with pytest.raises(EmbeddingError):
        embed(["x"], "query", post=fake_voyage([]))


def test_to_pgvector():
    assert to_pgvector([0.5, 1, -2.0]) == "[0.5,1.0,-2.0]"


# --- estimated work values and confidence notes ---

RELATED_HEADER = [
    "O*NET-SOC Code",
    "Related O*NET-SOC Code",
    "Relatedness Tier",
    "Index",
]


def jobs_with_related(
    related_rows, values_for=("11-1011.00", "11-1021.00", "13-1111.00")
):
    codes = ["15-1252.00", "11-1011.00", "11-1021.00", "13-1111.00", "13-2011.00"]
    header = "O*NET-SOC Code,Element ID,Element Name,Scale ID,Data Value\r\n"
    interests = header + "".join(
        score_file(c, INTERESTS, "OI").split("\r\n", 1)[1] for c in codes
    )
    styles = header + "".join(
        score_file(c, STYLES, "WI", "0.0").split("\r\n", 1)[1] for c in codes
    )
    values_header = "\t".join(header.strip().split(",")) + "\r\n"
    values = values_header + "".join(
        score_file(c, VALUES, "EX", str(v), delimiter="\t").split("\r\n", 1)[1]
        for c, v in zip(values_for, ["7.0", "1.0", "4.0"])
    )
    return build_jobs(
        occupations(*codes),
        interests,
        styles,
        values,
        related=table(RELATED_HEADER, related_rows),
    )


def by_code(jobs):
    return {j.soc_code: j for j in jobs}


def test_missing_work_values_are_averaged_from_related_jobs():
    jobs, _ = jobs_with_related(
        [
            ["15-1252.00", "11-1021.00", "Primary-Short", "2"],
            ["15-1252.00", "11-1011.00", "Primary-Short", "1"],
            ["15-1252.00", "13-2011.00", "Primary-Short", "3"],  # no values: skipped
            ["15-1252.00", "13-1111.00", "Primary-Long", "4"],
        ]
    )
    job = by_code(jobs)["15-1252.00"]
    assert job.profile.work_values.achievement == pytest.approx((1.0 + 0.0 + 0.5) / 3)
    assert [r.soc_code for r in job.profile.work_values_estimated_from] == [
        "11-1011.00",
        "11-1021.00",
        "13-1111.00",
    ]
    [note] = job.data_notes()[:1]
    assert "estimated from related jobs: Job 11-1011.00" in note


def test_estimate_ignores_supplemental_and_uses_at_most_three():
    jobs, _ = jobs_with_related(
        [
            ["15-1252.00", "11-1011.00", "Supplemental", "1"],
            ["15-1252.00", "11-1021.00", "Primary-Long", "2"],
        ]
    )
    job = by_code(jobs)["15-1252.00"]
    assert [r.soc_code for r in job.profile.work_values_estimated_from] == [
        "11-1021.00"
    ]
    assert job.profile.work_values.achievement == 0.0


def test_job_without_related_values_keeps_values_missing():
    jobs, _ = jobs_with_related([["15-1252.00", "13-2011.00", "Primary-Short", "1"]])
    job = by_code(jobs)["15-1252.00"]
    assert job.profile.work_values is None
    assert job.profile.work_values_estimated_from == []
    assert job.data_notes()[0].startswith("No work values data for this job")


def test_measured_work_values_are_not_overwritten():
    jobs, _ = jobs_with_related([["11-1011.00", "11-1021.00", "Primary-Short", "1"]])
    job = by_code(jobs)["11-1011.00"]
    assert job.profile.work_values.achievement == 1.0
    assert job.profile.work_values_estimated_from == []


def test_estimated_from_requires_work_values():
    data = full_profile()
    data["work_values"] = None
    data["work_values_estimated_from"] = [{"soc_code": "11-1011.00", "title": "X"}]
    with pytest.raises(ValidationError):
        JobTraits.model_validate(data)


def test_data_notes_empty_for_complete_job():
    data = full_profile()
    data["work_context"] = {k: 0.5 for k in WorkContextScores.model_fields}
    data["skills"] = {k: 0.5 for k in Skills.model_fields}
    data["wages"] = {
        "year": 2025,
        "bls_code": "15-1252",
        "bls_title": "Software Developers",
        "median": 135980,
    }
    job = JobProfile(
        soc_code=CODE, title="X", tasks=["Do it."], profile=JobTraits(**data)
    )
    assert job.data_notes() == []
