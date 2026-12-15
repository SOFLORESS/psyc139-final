# VICE API contract

The API the React app uses. Implemented in `src/main.py`, tested in
`tests/test_api.py`. All bodies are JSON. Scores are always 0 to 1.

The API is stateless: nothing a student submits is stored. The browser keeps
the answers and the profile and sends the profile back for matching and
explanations.

## Errors

Every error is `{"detail": ...}` with one of these statuses:

| Status | When |
|---|---|
| 404 | Unknown SOC code, or the job is filtered out for this student |
| 422 | A body that is missing fields, has unknown fields, or has invalid values (FastAPI validation; `detail` is a list), or incomplete or invalid Likert answers (`detail` is a string) |
| 502 | Claude replied, but the reply was unusable (refusal, cut off, failed schema validation) |
| 503 | The job database or Claude is not configured or not reachable |

## GET /api/health

`200 {"status": "ok"}`. Touches neither the database nor Claude.

## GET /api/assessment

The questions, in the order they are asked.

```json
{
  "sections": [
    {
      "id": "interests | work_values | work_styles",
      "title": "What you enjoy doing",
      "prompt": "How would you feel about doing this activity at work?",
      "scale": ["5 labels, for answers 1 to 5"],
      "items": [{"id": "int_realistic_1", "text": "Build kitchen cabinets"}]
    }
  ],
  "open_prompts": [{"id": "success_story", "section": "...", "text": "..."}],
  "salary_prompt": {"section": "Pay", "text": "..."},
  "options": {"work_context": ["contact_with_others", "..."], "skills": ["active_learning", "..."]}
}
```

Three sections: interests (60 items), work values (21), work styles (21).
Seven open prompts: `success_story`, `success_reflection`, `environment`,
`deal_breakers`, `skills_story`, `skills_reflection`, `calling`.
`options` lists every work context item (18) and skill (35), for the review
page.

## POST /api/profile

Turns answers into a profile draft for the student to review.

Request:

```json
{
  "likert": {"int_realistic_1": 4, "...": 3},
  "open": {"success_story": "text", "calling": "text"},
  "min_salary": 45000
}
```

* `likert`: every item id from `/api/assessment`, each an integer 1 to 5.
  Missing or unknown ids, or values out of range: 422.
* `open`: optional; any subset of the open prompt ids. Blank answers are
  allowed.
* `min_salary`: optional, at least 0.

Response `200`:

```json
{
  "profile": "StudentProfile (below)",
  "evidence": [{"field": "work_context.teamwork", "value": 0.8, "quote": "..."}],
  "warnings": ["..."]
}
```

Claude or Voyage failing is not an error: the draft is built without that
part and a warning says what is missing. Every `quote` is an exact quote
from the student's answers.

### StudentProfile

```json
{
  "interests": {"realistic": 0.5, "investigative": 0.5, "artistic": 0.5,
                "social": 0.5, "enterprising": 0.5, "conventional": 0.5},
  "work_values": {"achievement": 0.5, "...": "6 values"},
  "work_styles": {"empathy": 0.5, "...": "21 styles"},
  "weights": {"interests": 0.17, "work_values": 0.17, "work_styles": 0.17,
              "environment": 0.17, "skills": 0.17, "calling": 0.17},
  "work_context": {"teamwork": 0.8},
  "deal_breakers": [{"dimension": "outdoors", "at_most": 0.25}],
  "min_salary": 45000,
  "skills": {"programming": 0.7},
  "calling_embedding": null
}
```

Weights are at least 0, and at least one is positive. Every other score is 0
to 1. A deal-breaker needs `at_most`, `at_least` or both.
`calling_embedding` is null or 1024 numbers. Unknown fields: 422.

## POST /api/matches

Request: `{"profile": StudentProfile, "top_n": 20}`. `top_n` is 1 to 100,
default 20.

Response `200`:

```json
{
  "matches": [
    {
      "soc_code": "21-1021.00",
      "title": "Child, Family, and School Social Workers",
      "score": 0.83,
      "terms": {"interests": 0.9, "work_values": 0.8, "work_styles": 0.7,
                "environment": null, "skills": null, "calling": 0.95},
      "notes": ["Plain-text notes on missing or estimated data"],
      "description": "...",
      "median_wage": 58000,
      "hourly_median_wage": 27.9,
      "employment": 350000,
      "fit_rank": 1
    }
  ],
  "filtered_out": 12,
  "total_jobs": 891
}
```

Best match first. A term is null when it was not scored for that job (no
data, or no student preference). `filtered_out` counts jobs removed by a
deal-breaker or the salary floor. Wages are null when BLS has none.
`employment` is the number of US workers in the job (BLS OEWS), or null when
BLS has no count of its own for it (none, or only for a broader BLS group).
`fit_rank` is the job's place in the student's full fit ranking (1 = best
fit among the jobs that passed the filters).

## POST /api/gems

Hidden gems: strong fits that few people work in. A second view of the same
ranking as `/api/matches` (same scores, deal-breakers and salary floor).

Request: `{"profile": StudentProfile, "top_n": 20, "pool": 100}`. `top_n`
is 1 to 100 (default 20); `pool` is 1 to 1000 (default 100).

Response `200`: the same shape as `/api/matches`. `matches` are taken from
the student's `pool` best matches, leaving out jobs whose `employment` is
null, and sorted by `employment`, fewest workers first (ties: better fit
first). So these are the rarest jobs among the student's strong fits, not
the best fits among rare jobs; `fit_rank` shows where each sits in the fit
ranking.

## POST /api/explanations

Request: `{"profile": StudentProfile, "soc_code": "21-1021.00"}`.

Response `200`:

```json
{
  "soc_code": "21-1021.00",
  "title": "Child, Family, and School Social Workers",
  "summary": "One or two sentences.",
  "strengths": [{"term": "interests", "text": "..."}],
  "concerns": [{"term": "work_values", "text": "..."}]
}
```

At most 3 strengths and 3 concerns. Each names a term that was scored for
this job. Claude sees only the scores, never the student's written answers.
Unknown SOC code or filtered-out job: 404. Claude not configured: 503.
Unusable reply: 502.

## POST /api/outreach

Drafts two coffee-chat messages the student can send to someone who works
in a matched job: a LinkedIn connection-request note (free accounts cannot
message people they are not connected to) and a longer message for email,
an alumni network, or LinkedIn once the person accepts. The student edits
and sends them themselves.

Request:

```json
{
  "profile": "StudentProfile",
  "soc_code": "21-1021.00",
  "school": "Harvey Mudd College",
  "explanation": "an Explanation from /api/explanations for the same job"
}
```

`school` (up to 100 characters) and `explanation` are optional. An
explanation for a different SOC code: 422.

Response `200`:

```json
{
  "soc_code": "21-1021.00",
  "title": "Child, Family, and School Social Workers",
  "connection_note": "Hi [Name], ...",
  "message": "Hi [Name], ..."
}
```

Both are plain text. `connection_note` is at most 200 characters (LinkedIn's
limit for free accounts); `message` is at most 1500. Anything Claude does not
know (names, personal details) is a `[bracketed placeholder]`. Claude sees
the same scores as for explanations, plus the school and explanation if
given; never the student's written answers. Errors are the same as for
`/api/explanations`.

Finding people is not an API call: the app links to LinkedIn's own people
search for the job title (and the school, if given). VICE never looks up,
stores or sends anyone's data.

## POST /api/associations

Claude suggests professional associations for one job, as a way to meet
people in the field.

Request: `{"soc_code": "21-1021.00"}`.

Response `200`:

```json
{
  "soc_code": "21-1021.00",
  "title": "Child, Family, and School Social Workers",
  "associations": [
    {"name": "National Association of Social Workers", "why": "One sentence."}
  ]
}
```

One to 3 associations, no duplicate names. Each has a `name` (up to 150
characters) and a `why` (up to 300); there are no URLs. These are AI
suggestions: the app labels them so, links each name to a web search, and
links to CareerOneStop's association finder as a verified source. Claude
sees only the job's title, description and tasks. Unknown SOC code: 404.
Claude not configured: 503. Unusable reply: 502.

## POST /api/places

Unexpected places: real employers or settings where people do this job that
a student might not expect, found by Claude with Anthropic's web search
tool. Runs only when the student asks, since each search costs money.

Request: `{"soc_code": "21-1021.00"}`.

Response `200`:

```json
{
  "soc_code": "21-1021.00",
  "title": "Child, Family, and School Social Workers",
  "places": [
    {
      "name": "Employer or setting",
      "what": "One sentence on the job there.",
      "source_url": "https://...",
      "source_title": "The page's title"
    }
  ]
}
```

Zero to 4 places, no duplicate names. Every `source_url` is a page that
came back from Claude's web search for this request; places citing any
other URL are dropped. Claude sees only the job's title, description and
tasks. Unknown SOC code: 404. Claude not configured: 503. Unusable reply,
or a search that does not finish: 502.

## GET /

The built React app (`frontend/dist`), when it exists.
