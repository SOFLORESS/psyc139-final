import pytest
from pydantic import ValidationError

from src.embeddings import DIMENSIONS
from src.matching import combine, correlation, load_jobs, profile_fit, rank
from src.schema.profile import (
    Interests,
    JobProfile,
    JobTraits,
    Skills,
    WorkContextScores,
    WorkStyles,
    WorkValues,
)
from src.schema.student import DEFAULT_WEIGHTS, ContextLimit, StudentProfile, Term

RIASEC = list(Interests.model_fields)


def interests(*levels):
    return dict(zip(RIASEC, levels))


def flat(model, value=0.5, **overrides):
    return {**{k: value for k in model.model_fields}, **overrides}


SOCIAL = interests(0.1, 0.3, 0.5, 0.9, 0.4, 0.2)
REALISTIC = interests(0.9, 0.4, 0.2, 0.1, 0.3, 0.5)
VALUES = flat(WorkValues, relationships=0.9, independence=0.2)
STYLES = flat(WorkStyles, empathy=0.9, cautiousness=0.2)


def student(**kw):
    data = {
        "interests": SOCIAL,
        "work_values": VALUES,
        "work_styles": STYLES,
    }
    return StudentProfile.model_validate({**data, **kw})


def job(code, title, interest=SOCIAL, values=VALUES, context=None, skills=None):
    return JobProfile(
        soc_code=code,
        title=title,
        tasks=["Help people."],
        profile=JobTraits.model_validate(
            {
                "interests": interest,
                "work_values": values,
                "work_styles": STYLES,
                "work_context": context,
                "skills": skills,
            }
        ),
    )


def by_code(ranking):
    return {m.soc_code: m for m in ranking.matches}


# --- term scores ---


def test_profile_fit_matches_shape():
    a = Interests(**SOCIAL)
    assert profile_fit(a, a) == pytest.approx(1.0)
    assert profile_fit(a, Interests(**REALISTIC)) < 0.3
    reversed_ = Interests(**{k: 1 - v for k, v in SOCIAL.items()})
    assert profile_fit(a, reversed_) == pytest.approx(0.0)


def test_profile_fit_ignores_overall_level():
    a = Interests(**SOCIAL)
    lower = Interests(**{k: v / 2 for k, v in SOCIAL.items()})
    assert profile_fit(a, lower) == pytest.approx(1.0)


def test_flat_profile_falls_back_to_levels():
    assert correlation([0.5] * 6, list(SOCIAL.values())) is None
    flat_profile = Interests(**flat(Interests, 0.5))
    assert profile_fit(flat_profile, flat_profile) == 1.0
    assert 0 <= profile_fit(flat_profile, Interests(**SOCIAL)) < 1


def test_social_student_ranks_social_job_first():
    jobs = [
        job("11-1011.00", "Builder", interest=REALISTIC),
        job("21-1011.00", "Counselor"),
    ]
    ranking = rank(student(), jobs)
    assert [m.title for m in ranking.matches] == ["Counselor", "Builder"]


# --- missing terms ---


def test_missing_work_values_is_skipped_not_zeroed():
    complete = job("21-1011.00", "Complete")
    missing = job("21-1012.00", "Missing", values=None)
    m = by_code(rank(student(), [complete, missing]))
    assert m["21-1012.00"].terms[Term.WORK_VALUES] is None
    # Both match perfectly on what they have, so neither is penalized.
    assert m["21-1012.00"].score == pytest.approx(m["21-1011.00"].score)
    assert any("No work values" in n for n in m["21-1012.00"].notes)


def test_weights_are_spread_over_scored_terms():
    terms = {Term.INTERESTS: 1.0, Term.WORK_VALUES: None, Term.CALLING: 0.0}
    weights = {Term.INTERESTS: 0.3, Term.WORK_VALUES: 0.5, Term.CALLING: 0.2}
    assert combine(terms, weights) == pytest.approx(0.3 / 0.5)


def test_combine_with_nothing_scored_is_zero():
    assert combine({Term.INTERESTS: None}, DEFAULT_WEIGHTS) == 0.0


def test_zero_weight_term_is_ignored():
    terms = {Term.INTERESTS: 1.0, Term.CALLING: 0.0}
    assert combine(terms, {Term.INTERESTS: 1, Term.CALLING: 0}) == 1.0


def test_environment_and_skills_scored_only_when_both_sides_have_data():
    context = flat(WorkContextScores, 0.5, teamwork=1.0)
    skills = flat(Skills, 0.5, speaking=1.0)
    s = student(work_context={"teamwork": 1.0}, skills={"speaking": 0.5})
    m = by_code(
        rank(
            s,
            [
                job("21-1011.00", "With", context=context, skills=skills),
                job("21-1012.00", "Without"),
            ],
        )
    )
    assert m["21-1011.00"].terms[Term.ENVIRONMENT] == 1.0
    assert m["21-1011.00"].terms[Term.SKILLS] == 0.5
    assert m["21-1012.00"].terms[Term.ENVIRONMENT] is None
    assert m["21-1012.00"].terms[Term.SKILLS] is None
    assert student().work_context == {}
    plain = by_code(rank(student(), [job("21-1011.00", "With", context=context)]))
    assert plain["21-1011.00"].terms[Term.ENVIRONMENT] is None


def test_skills_penalize_only_shortfalls():
    skills = flat(Skills, 0.5, speaking=0.8, programming=0.2)
    s = student(skills={"speaking": 0.6, "programming": 1.0})
    [m] = rank(s, [job("15-1252.00", "Dev", skills=skills)]).matches
    # speaking: job needs 0.8, student has 0.6 -> shortfall 0.2;
    # programming: student exceeds the job's 0.2 -> no penalty.
    assert m.terms[Term.SKILLS] == pytest.approx(1 - 0.2 / 2)


def test_overqualified_student_gets_full_skills_fit():
    skills = flat(Skills, 0.3)
    s = student(skills={"speaking": 1.0, "writing": 0.9})
    [m] = rank(s, [job("15-1252.00", "Dev", skills=skills)]).matches
    assert m.terms[Term.SKILLS] == 1.0


# --- deal-breakers ---


def test_deal_breakers_filter_jobs():
    outdoors = job(
        "45-2091.00", "Farmworker", context=flat(WorkContextScores, 0.5, outdoors=0.9)
    )
    indoors = job(
        "43-4051.00", "Clerk", context=flat(WorkContextScores, 0.5, outdoors=0.0)
    )
    unknown = job("53-3054.00", "Taxi Driver")
    s = student(deal_breakers=[{"dimension": "outdoors", "at_most": 0.3}])
    ranking = rank(s, [outdoors, indoors, unknown])
    assert ranking.filtered_out == 1
    m = by_code(ranking)
    assert set(m) == {"43-4051.00", "53-3054.00"}
    assert any("deal-breakers could not be checked" in n for n in m["53-3054.00"].notes)
    assert not any("deal-breakers" in n for n in m["43-4051.00"].notes)


def test_at_least_deal_breaker():
    limit = ContextLimit(dimension="freedom_to_decide", at_least=0.5)
    assert limit.allows(0.5) and not limit.allows(0.4)


@pytest.mark.parametrize(
    "bad",
    [
        {"dimension": "outdoors"},
        {"dimension": "outdoors", "at_most": 1.5},
        {"dimension": "outdoors", "at_most": 0.2, "at_least": 0.5},
        {"dimension": "weather", "at_most": 0.2},
    ],
)
def test_invalid_deal_breakers(bad):
    with pytest.raises(ValidationError):
        ContextLimit.model_validate(bad)


# --- calling ---


def vector(*head):
    return list(head) + [0.0] * (DIMENSIONS - len(head))


def test_calling_is_rescaled_and_missing_embeddings_noted():
    jobs = [
        job("21-1011.00", "Close"),
        job("21-1012.00", "Far"),
        job("21-1013.00", "No embedding"),
    ]
    embeddings = {"21-1011.00": vector(1.0, 0.1), "21-1012.00": vector(0.1, 1.0)}
    s = student(calling_embedding=vector(1.0, 0.0))
    m = by_code(rank(s, jobs, embeddings))
    assert m["21-1011.00"].terms[Term.CALLING] == 1.0
    assert m["21-1012.00"].terms[Term.CALLING] == 0.0
    assert m["21-1013.00"].terms[Term.CALLING] is None
    assert any("no embedding" in n for n in m["21-1013.00"].notes)
    assert m["21-1011.00"].score > m["21-1012.00"].score


def test_no_calling_embedding_means_no_calling_term():
    m = by_code(rank(student(), [job("21-1011.00", "x")], {"21-1011.00": vector(1.0)}))
    assert m["21-1011.00"].terms[Term.CALLING] is None
    assert not any("embedding" in n for n in m["21-1011.00"].notes)


# --- student profile validation ---


@pytest.mark.parametrize(
    "bad",
    [
        {"weights": {"interests": -0.1}},
        {"weights": {"interests": 0, "calling": 0}},
        {"weights": {"luck": 1}},
        {"work_context": {"teamwork": 1.2}},
        {"work_context": {"weather": 0.5}},
        {"skills": {"speaking": -0.1}},
        {"calling_embedding": [0.1, 0.2]},
    ],
)
def test_student_profile_rejects_bad_input(bad):
    with pytest.raises(ValidationError):
        student(**bad)


def test_student_profile_requires_shared_dimensions():
    with pytest.raises(ValidationError):
        StudentProfile.model_validate({"interests": SOCIAL, "work_styles": STYLES})


def test_default_weights_sum_to_one():
    assert sum(DEFAULT_WEIGHTS.values()) == pytest.approx(1.0)
    assert student().weights == DEFAULT_WEIGHTS


def test_top_n_and_order():
    jobs = [job(f"21-10{i:02d}.00", f"Job {i}") for i in range(5)]
    ranking = rank(student(), jobs, top_n=3)
    assert [m.title for m in ranking.matches] == ["Job 0", "Job 1", "Job 2"]
    assert len(rank(student(), jobs, top_n=None).matches) == 5


# --- database ---


class FakeConn:
    def __init__(self, rows):
        self.rows = rows

    def cursor(self):
        rows = self.rows

        class Cursor:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def execute(self, sql):
                self.sql = sql

            def fetchall(self):
                return rows

        return Cursor()


def test_load_jobs_parses_rows_and_embeddings():
    profile = job("21-1011.00", "x").profile.model_dump(mode="json")
    conn = FakeConn(
        [
            ("21-1011.00", "Counselor", "Helps.", ["Talk."], profile, "[0.5,-1,2e-3]"),
            ("21-1012.00", "Other", "", [], profile, None),
        ]
    )
    jobs, embeddings = load_jobs(conn)
    assert [j.title for j in jobs] == ["Counselor", "Other"]
    assert embeddings == {"21-1011.00": [0.5, -1.0, 0.002]}


def test_load_jobs_rejects_invalid_profile():
    conn = FakeConn([("21-1011.00", "x", "", [], {"interests": {}}, None)])
    with pytest.raises(ValidationError):
        load_jobs(conn)
