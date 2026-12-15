"""API tests against src/CONTRACT.md. Claude, Voyage and the database are
replaced through FastAPI dependency overrides."""

import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from src import main
from src.assessment.questions import LIKERT_ITEMS, OpenPrompt
from src.embeddings import DIMENSIONS
from src.explain import MAX_POINTS, match_data
from src.main import JobStore, app
from src.matching import rank
from src.schema.profile import (
    Interests,
    JobProfile,
    JobTraits,
    Skill,
    Skills,
    WorkContext,
    WorkContextScores,
    WorkStyles,
    WorkValues,
)
from src.schema.student import StudentProfile, Term


def flat(model, value=0.5, **overrides):
    return {**{k: value for k in model.model_fields}, **overrides}


SOCIAL = flat(Interests, 0.2, social=0.9, artistic=0.5)
REALISTIC = flat(Interests, 0.2, realistic=0.9, conventional=0.5)
VALUES = flat(WorkValues, relationships=0.9, independence=0.2)
STYLES = flat(WorkStyles, empathy=0.9, cautiousness=0.2)
WAGES = {"year": 2025, "bls_code": "21-1021", "bls_title": "Social workers"}


def job(code, title, interests, outdoors=0.1, median=60000.0, **wages):
    return JobProfile(
        soc_code=code,
        title=title,
        description=f"{title} do things.",
        tasks=["Help people.", "Write reports."],
        profile=JobTraits.model_validate(
            {
                "interests": interests,
                "work_values": VALUES,
                "work_styles": STYLES,
                "work_context": flat(WorkContextScores, outdoors=outdoors),
                "skills": flat(Skills, 0.4),
                "wages": {
                    **WAGES,
                    "median": median,
                    "hourly_median": median / 2080,
                    **wages,
                },
            }
        ),
    )


JOBS = [
    job("21-1021.00", "Social Workers", SOCIAL),
    job("47-2031.00", "Carpenters", REALISTIC, outdoors=0.9, median=55000.0),
    job("25-2021.00", "Teachers", SOCIAL, median=30000.0),
]
EMBEDDINGS = {"21-1021.00": [1.0] + [0.0] * (DIMENSIONS - 1)}


def profile(**kw):
    data = {"interests": SOCIAL, "work_values": VALUES, "work_styles": STYLES}
    return StudentProfile.model_validate({**data, **kw}).model_dump(mode="json")


def all_likert(value=3):
    return {item.id: value for item in LIKERT_ITEMS}


class FakeClient:
    """Stands in for anthropic.Anthropic: records the request, returns a reply."""

    def __init__(self, reply=None, stop_reason="end_turn"):
        self.calls = []
        self.reply, self.stop_reason = reply, stop_reason
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        text = self.reply if isinstance(self.reply, str) else json.dumps(self.reply)
        return SimpleNamespace(
            stop_reason=self.stop_reason,
            content=[SimpleNamespace(type="text", text=text)],
        )


EXPLANATION = {
    "summary": "This job is about helping people, which you enjoy.",
    "strengths": [{"term": "interests", "text": "You like helping people."}],
    "concerns": [{"term": "work_values", "text": "Less independence than you want."}],
}


@pytest.fixture
def client():
    app.dependency_overrides[main.get_store] = lambda: JobStore(JOBS, EMBEDDINGS)
    app.dependency_overrides[main.get_claude] = lambda: None
    app.dependency_overrides[main.get_embed_query] = lambda: (
        lambda text: [0.5] * DIMENSIONS
    )
    yield TestClient(app)
    app.dependency_overrides.clear()


def use_claude(reply, stop_reason="end_turn"):
    fake = FakeClient(reply, stop_reason)
    app.dependency_overrides[main.get_claude] = lambda: fake
    return fake


# --- health and assessment ---


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_assessment_lists_every_item_and_prompt(client):
    body = client.get("/api/assessment").json()
    assert [s["id"] for s in body["sections"]] == [
        "interests",
        "work_values",
        "work_styles",
    ]
    assert [len(s["items"]) for s in body["sections"]] == [60, 21, 21]
    assert all(len(s["scale"]) == 5 for s in body["sections"])
    ids = [i["id"] for s in body["sections"] for i in s["items"]]
    assert set(ids) == {i.id for i in LIKERT_ITEMS}
    assert [p["id"] for p in body["open_prompts"]] == [p.value for p in OpenPrompt]
    assert body["salary_prompt"]["text"]
    assert body["options"]["work_context"] == [w.value for w in WorkContext]
    assert body["options"]["skills"] == [s.value for s in Skill]


# --- profile ---


def test_profile_from_likert_only(client):
    r = client.post("/api/profile", json={"likert": all_likert(), "min_salary": 40000})
    assert r.status_code == 200
    body = r.json()
    assert body["profile"]["interests"]["social"] == 0.5
    assert body["profile"]["min_salary"] == 40000
    assert body["evidence"] == [] and body["warnings"] == []


def test_profile_scores_open_answers_with_claude(client):
    fake = use_claude(
        {
            "weights": [],
            "work_context": [
                {"dimension": "teamwork", "level": 0.8, "evidence": "small team"}
            ],
            "deal_breakers": [],
            "skills": [],
        }
    )
    r = client.post(
        "/api/profile",
        json={
            "likert": all_likert(),
            "open": {"environment": "I like a small team.", "calling": "Help kids."},
        },
    )
    body = r.json()
    assert r.status_code == 200 and len(fake.calls) == 1
    assert body["profile"]["work_context"] == {"teamwork": 0.8}
    assert body["evidence"][0]["quote"] == "small team"
    assert len(body["profile"]["calling_embedding"]) == DIMENSIONS


def test_profile_without_claude_warns_and_keeps_likert(client):
    r = client.post(
        "/api/profile", json={"likert": all_likert(), "open": {"environment": "Teams."}}
    )
    body = r.json()
    assert r.status_code == 200
    assert "not set up" in body["warnings"][0]
    assert body["profile"]["work_context"] == {}


def test_profile_claude_refusal_is_a_warning_not_an_error(client):
    use_claude("{}", stop_reason="refusal")
    r = client.post(
        "/api/profile", json={"likert": all_likert(), "open": {"environment": "Teams."}}
    )
    assert r.status_code == 200
    assert any("could not be scored" in w for w in r.json()["warnings"])


@pytest.mark.parametrize(
    "body",
    [
        {},  # missing likert
        {"likert": {k: v for k, v in list(all_likert().items())[1:]}},  # one missing
        {"likert": {**all_likert(), "made_up": 3}},  # unknown item
        {"likert": {**all_likert(), LIKERT_ITEMS[0].id: 6}},  # out of range
        {"likert": all_likert(), "open": {"not_a_prompt": "x"}},
        {"likert": all_likert(), "min_salary": -1},
        {"likert": all_likert(), "extra": True},
    ],
)
def test_profile_rejects_invalid_answers(client, body):
    r = client.post("/api/profile", json=body)
    assert r.status_code == 422
    assert "detail" in r.json()


# --- matches ---


def test_matches_ranked_with_job_details(client):
    r = client.post("/api/matches", json={"profile": profile()})
    body = r.json()
    assert r.status_code == 200
    assert body["total_jobs"] == 3 and body["filtered_out"] == 0
    assert body["matches"][-1]["soc_code"] == "47-2031.00"
    top = body["matches"][0]
    assert top["description"].endswith("do things.")
    assert top["median_wage"] in (60000.0, 30000.0)
    assert set(top["terms"]) == {t.value for t in Term}
    scores = [m["score"] for m in body["matches"]]
    assert scores == sorted(scores, reverse=True)
    assert [m["fit_rank"] for m in body["matches"]] == [1, 2, 3]


def test_matches_apply_deal_breakers_salary_and_top_n(client):
    student = profile(
        deal_breakers=[{"dimension": "outdoors", "at_most": 0.25}], min_salary=40000
    )
    body = client.post("/api/matches", json={"profile": student}).json()
    assert [m["soc_code"] for m in body["matches"]] == ["21-1021.00"]
    assert body["filtered_out"] == 2
    body = client.post("/api/matches", json={"profile": profile(), "top_n": 1}).json()
    assert len(body["matches"]) == 1


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"profile": profile(), "top_n": 0},
        {"profile": profile(), "top_n": 101},
        {"profile": {**profile(), "weights": {t.value: 0 for t in Term}}},
        {"profile": {**profile(), "interests": {"social": 0.5}}},
        {"profile": {**profile(), "calling_embedding": [0.1, 0.2]}},
        {"profile": {**profile(), "deal_breakers": [{"dimension": "outdoors"}]}},
        {"profile": profile(), "extra": 1},
    ],
)
def test_matches_reject_invalid_profiles(client, body):
    assert client.post("/api/matches", json=body).status_code == 422


def test_matches_without_database_is_503():
    app.dependency_overrides.clear()
    main._store = None
    with pytest.MonkeyPatch.context() as mp:
        mp.delenv("DATABASE_URL", raising=False)
        r = TestClient(app).post("/api/matches", json={"profile": profile()})
    assert r.status_code == 503


# --- explanations ---


def test_explanation_from_claude(client):
    fake = use_claude(EXPLANATION)
    r = client.post(
        "/api/explanations", json={"profile": profile(), "soc_code": "21-1021.00"}
    )
    assert r.status_code == 200
    assert r.json() == {
        "soc_code": "21-1021.00",
        "title": "Social Workers",
        **EXPLANATION,
    }
    sent = json.loads(fake.calls[0]["messages"][0]["content"])
    assert sent["job"]["title"] == "Social Workers"
    assert fake.calls[0]["output_config"]["format"]["type"] == "json_schema"


def test_explanation_sends_scores_not_written_answers():
    student = StudentProfile.model_validate(profile(min_salary=1000))
    match = rank(student, JOBS[:1]).matches[0]
    data = match_data(student, JOBS[0], match)
    assert set(data) == {"student", "job", "match"}
    assert "calling_embedding" not in json.dumps(data)


@pytest.mark.parametrize(
    "reply, stop_reason",
    [
        (EXPLANATION, "refusal"),
        (EXPLANATION, "max_tokens"),
        ("not json", "end_turn"),
        ({"summary": "Hi"}, "end_turn"),  # missing lists
        ({**EXPLANATION, "extra": 1}, "end_turn"),
        ({**EXPLANATION, "summary": ""}, "end_turn"),
        (
            {**EXPLANATION, "strengths": EXPLANATION["strengths"] * (MAX_POINTS + 1)},
            "end_turn",
        ),
        ({**EXPLANATION, "concerns": [{"term": "pay", "text": "Low."}]}, "end_turn"),
    ],
)
def test_unusable_explanation_is_502(client, reply, stop_reason):
    use_claude(reply, stop_reason)
    r = client.post(
        "/api/explanations", json={"profile": profile(), "soc_code": "21-1021.00"}
    )
    assert r.status_code == 502


def test_explanation_drops_points_about_unscored_terms(client):
    # environment and calling are not scored: no work context, no calling answer
    fake = use_claude(
        {
            **EXPLANATION,
            "strengths": [
                {"term": "environment", "text": "Indoors."},
                *EXPLANATION["strengths"],
            ],
            "concerns": [{"term": "calling", "text": "No calling data."}],
        }
    )
    r = client.post(
        "/api/explanations", json={"profile": profile(), "soc_code": "21-1021.00"}
    )
    assert r.status_code == 200
    assert r.json()["strengths"] == EXPLANATION["strengths"]
    assert r.json()["concerns"] == []
    # Claude is told which terms were scored, and the schema allows only those.
    call = fake.calls[0]
    sent = json.loads(call["messages"][0]["content"])
    allowed = call["output_config"]["format"]["schema"]["properties"]["strengths"]
    assert set(allowed["items"]["properties"]["term"]["enum"]) == set(
        sent["match"]["scored_terms"]
    )
    assert "environment" not in sent["match"]["scored_terms"]
    assert "calling" not in sent["match"]["scored_terms"]


def test_explanation_errors(client):
    body = {"profile": profile(), "soc_code": "00-0000.00"}
    assert client.post("/api/explanations", json=body).status_code == 404
    use_claude(EXPLANATION)
    filtered = {"profile": profile(min_salary=100000), "soc_code": "21-1021.00"}
    assert client.post("/api/explanations", json=filtered).status_code == 404
    assert (
        client.post("/api/explanations", json={"profile": profile()}).status_code == 422
    )


def test_explanation_without_claude_is_503(client):
    body = {"profile": profile(), "soc_code": "21-1021.00"}
    assert client.post("/api/explanations", json=body).status_code == 503


# --- outreach ---

DRAFT = {
    "connection_note": "Hi [Name], I'm a Mudd student curious about social work. "
    "I'd love to connect!",
    "message": "Hi [Name], I'm [Your name], a student at Mudd. Could we chat?",
}


def outreach_body(**kw):
    return {"profile": profile(), "soc_code": "21-1021.00", **kw}


def test_outreach_draft_from_claude(client):
    fake = use_claude(DRAFT)
    explanation = {"soc_code": "21-1021.00", "title": "Social Workers", **EXPLANATION}
    r = client.post(
        "/api/outreach",
        json=outreach_body(school="  Harvey Mudd  ", explanation=explanation),
    )
    assert r.status_code == 200
    assert r.json() == {"soc_code": "21-1021.00", "title": "Social Workers", **DRAFT}
    sent = json.loads(fake.calls[0]["messages"][0]["content"])
    assert sent["student"]["school"] == "Harvey Mudd"
    assert sent["explanation"]["summary"] == EXPLANATION["summary"]
    assert "soc_code" not in sent["explanation"]


def test_outreach_works_without_school_or_explanation(client):
    fake = use_claude(DRAFT)
    assert client.post("/api/outreach", json=outreach_body()).status_code == 200
    sent = json.loads(fake.calls[0]["messages"][0]["content"])
    assert "school" not in sent["student"] and "explanation" not in sent


@pytest.mark.parametrize(
    "body, status",
    [
        (outreach_body(soc_code="00-0000.00"), 404),
        (outreach_body(profile=profile(min_salary=100000)), 404),
        (outreach_body(school="x" * 101), 422),
        (outreach_body(extra=1), 422),
        (
            outreach_body(
                explanation={"soc_code": "47-2031.00", "title": "C", **EXPLANATION}
            ),
            422,
        ),
        ({"profile": profile()}, 422),
    ],
)
def test_outreach_rejects_bad_requests(client, body, status):
    use_claude(DRAFT)
    assert client.post("/api/outreach", json=body).status_code == status


@pytest.mark.parametrize(
    "reply, stop_reason",
    [
        (DRAFT, "refusal"),
        (DRAFT, "max_tokens"),
        ("not json", "end_turn"),
        ({**DRAFT, "message": ""}, "end_turn"),
        ({**DRAFT, "message": "x" * 1501}, "end_turn"),
        ({**DRAFT, "connection_note": ""}, "end_turn"),
        ({**DRAFT, "connection_note": "x" * 201}, "end_turn"),  # LinkedIn limit
        ({"message": DRAFT["message"]}, "end_turn"),  # no connection note
        ({**DRAFT, "subject": "Hi"}, "end_turn"),
    ],
)
def test_unusable_outreach_is_502(client, reply, stop_reason):
    use_claude(reply, stop_reason)
    assert client.post("/api/outreach", json=outreach_body()).status_code == 502


def test_outreach_without_claude_is_503(client):
    assert client.post("/api/outreach", json=outreach_body()).status_code == 503


# --- associations ---

GROUPS = {
    "associations": [
        {"name": "National Association of Social Workers", "why": "Student rates."},
        {"name": "Council on Social Work Education", "why": "Events for students."},
    ]
}


def test_associations_from_claude(client):
    fake = use_claude(GROUPS)
    r = client.post("/api/associations", json={"soc_code": "21-1021.00"})
    assert r.status_code == 200
    assert r.json() == {"soc_code": "21-1021.00", "title": "Social Workers", **GROUPS}
    sent = json.loads(fake.calls[0]["messages"][0]["content"])
    assert set(sent) == {"title", "description", "tasks"}  # nothing about the student


def test_associations_drop_duplicate_names(client):
    first = GROUPS["associations"][0]
    use_claude({"associations": [first, {**first, "name": first["name"].upper()}]})
    r = client.post("/api/associations", json={"soc_code": "21-1021.00"})
    assert r.json()["associations"] == [first]


@pytest.mark.parametrize(
    "reply, stop_reason",
    [
        (GROUPS, "refusal"),
        ("not json", "end_turn"),
        ({"associations": []}, "end_turn"),
        ({"associations": GROUPS["associations"] * 2}, "end_turn"),  # more than 3
        ({"associations": [{"name": "", "why": "x"}]}, "end_turn"),
        ({"associations": [{"name": "A", "why": "x", "url": "http://a"}]}, "end_turn"),
    ],
)
def test_unusable_associations_are_502(client, reply, stop_reason):
    use_claude(reply, stop_reason)
    r = client.post("/api/associations", json={"soc_code": "21-1021.00"})
    assert r.status_code == 502


def test_association_errors(client):
    assert (
        client.post("/api/associations", json={"soc_code": "21-1021.00"}).status_code
        == 503
    )
    use_claude(GROUPS)
    assert (
        client.post("/api/associations", json={"soc_code": "00-0000.00"}).status_code
        == 404
    )
    assert client.post("/api/associations", json={}).status_code == 422


# --- hidden gems ---

GEM_JOBS = [
    job("21-1021.00", "Social Workers", SOCIAL, employment=700000),
    job("25-2021.00", "Teachers", SOCIAL, employment=1500000),
    job("19-1032.00", "Foresters", SOCIAL, employment=9000),
    job("21-1012.00", "Counselors", SOCIAL, employment=500, broader_group=True),
    job("27-1012.00", "Craft Artists", SOCIAL),  # no employment count
    job("47-2031.00", "Carpenters", REALISTIC, outdoors=0.9, employment=4000),
]


@pytest.fixture
def gem_client(client):
    app.dependency_overrides[main.get_store] = lambda: JobStore(GEM_JOBS, {})
    return client


def test_gems_are_rarest_strong_fits_first(gem_client):
    r = gem_client.post("/api/gems", json={"profile": profile(), "pool": 5})
    body = r.json()
    assert r.status_code == 200
    # Carpenters are the rarest but not among the 5 best fits.
    codes = [m["soc_code"] for m in body["matches"]]
    assert codes == ["19-1032.00", "21-1021.00", "25-2021.00"]
    assert [m["employment"] for m in body["matches"]] == [9000, 700000, 1500000]
    assert [m["fit_rank"] for m in body["matches"]] == [3, 4, 5]
    assert body["total_jobs"] == 6


def test_gems_leave_out_jobs_without_their_own_count(gem_client):
    body = gem_client.post("/api/gems", json={"profile": profile(), "pool": 6}).json()
    codes = [m["soc_code"] for m in body["matches"]]
    assert "21-1012.00" not in codes and "27-1012.00" not in codes
    assert codes[0] == "47-2031.00"


def test_gems_respect_deal_breakers_and_top_n(gem_client):
    student = profile(deal_breakers=[{"dimension": "outdoors", "at_most": 0.25}])
    body = gem_client.post(
        "/api/gems", json={"profile": student, "pool": 6, "top_n": 2}
    ).json()
    assert [m["soc_code"] for m in body["matches"]] == ["19-1032.00", "21-1021.00"]
    assert body["filtered_out"] == 1


def test_matches_include_employment(gem_client):
    body = gem_client.post("/api/matches", json={"profile": profile()}).json()
    counts = {m["soc_code"]: m["employment"] for m in body["matches"]}
    assert counts["19-1032.00"] == 9000
    assert counts["21-1012.00"] is None  # broader BLS group
    assert counts["27-1012.00"] is None


@pytest.mark.parametrize("pool", [0, 1001])
def test_gems_reject_bad_pool(gem_client, pool):
    r = gem_client.post("/api/gems", json={"profile": profile(), "pool": pool})
    assert r.status_code == 422


# --- unexpected places ---


def block(type_, **kw):
    return SimpleNamespace(type=type_, **kw)


def search_result(*urls):
    return block(
        "web_search_tool_result",
        content=[block("web_search_result", url=u, title=f"Page {u}") for u in urls],
    )


PLACE = {
    "name": "Riot Games",
    "what": "Counselors support pro players' mental health.",
    "source_url": "https://example.com/riot",
    "source_title": "Riot wellness team",
}


class SearchClient:
    """Stands in for anthropic.Anthropic with web search: returns responses
    in order and records each request."""

    def __init__(self, *responses):
        self.calls, self.responses = [], list(responses)
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        return self.responses.pop(0)


def answer(places, *blocks, stop_reason="end_turn"):
    text = places if isinstance(places, str) else json.dumps({"places": places})
    return SimpleNamespace(
        stop_reason=stop_reason, content=[*blocks, block("text", text=text)]
    )


def use_search(*responses):
    fake = SearchClient(*responses)
    app.dependency_overrides[main.get_claude] = lambda: fake
    return fake


def post_places(client):
    return client.post("/api/places", json={"soc_code": "21-1021.00"})


def test_places_from_web_search(client):
    fake = use_search(
        answer(
            [PLACE],
            block("server_tool_use", name="web_search"),
            search_result("https://example.com/riot/", "https://example.com/zoo"),
        )
    )
    r = post_places(client)
    assert r.status_code == 200
    assert r.json() == {
        "soc_code": "21-1021.00",
        "title": "Social Workers",
        "places": [PLACE],
    }
    call = fake.calls[0]
    assert call["tools"][0]["type"].startswith("web_search")
    assert "format" not in call["output_config"]  # not combinable with citations
    assert set(json.loads(call["messages"][0]["content"])) == {
        "title",
        "description",
        "tasks",
    }


def test_places_drop_sources_that_were_not_searched(client):
    invented = {**PLACE, "name": "Made Up Co", "source_url": "https://made.up/x"}
    use_search(answer([PLACE, invented, PLACE], search_result(PLACE["source_url"])))
    assert post_places(client).json()["places"] == [PLACE]


def test_places_can_be_empty(client):
    use_search(answer([PLACE]))  # no search results at all
    r = post_places(client)
    assert r.status_code == 200 and r.json()["places"] == []


def test_places_resume_a_paused_search(client):
    paused = SimpleNamespace(
        stop_reason="pause_turn",
        content=[block("server_tool_use"), search_result(PLACE["source_url"])],
    )
    fake = use_search(paused, answer([PLACE]))
    assert post_places(client).json()["places"] == [PLACE]
    assert len(fake.calls) == 2
    assert fake.calls[1]["messages"][-1] == {
        "role": "assistant",
        "content": paused.content,
    }


def test_places_text_around_json_and_title_fallback(client):
    text = (
        "Here you go: "
        + json.dumps({"places": [{**PLACE, "source_title": ""}]})
        + " Hope it helps."
    )
    use_search(answer(text, search_result(PLACE["source_url"])))
    place = post_places(client).json()["places"][0]
    assert place["source_title"] == f"Page {PLACE['source_url']}"


@pytest.mark.parametrize(
    "response",
    [
        answer([PLACE], search_result(PLACE["source_url"]), stop_reason="refusal"),
        answer([PLACE], search_result(PLACE["source_url"]), stop_reason="max_tokens"),
        answer("no json here", search_result(PLACE["source_url"])),
        answer('{"places": "x"}', search_result(PLACE["source_url"])),
    ],
)
def test_unusable_places_are_502(client, response):
    use_search(response)
    assert post_places(client).status_code == 502


def test_places_still_paused_is_502(client):
    paused = SimpleNamespace(
        stop_reason="pause_turn", content=[block("server_tool_use")]
    )
    use_search(*[paused] * 4)
    assert post_places(client).status_code == 502


def test_place_errors(client):
    assert post_places(client).status_code == 503
    use_search(answer([]))
    r = client.post("/api/places", json={"soc_code": "00-0000.00"})
    assert r.status_code == 404
    assert client.post("/api/places", json={}).status_code == 422
