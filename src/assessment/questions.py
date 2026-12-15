"""The VICE assessment: Likert items and open-ended prompts.

DRAFT ITEMS. These are VICE's own wording, written for this project, not
copied from any published instrument. They follow the structure of:

* Interests: the O*NET Interest Profiler (activity statements rated from
  dislike to like, scored per RIASEC type). 5 items per type.
* Work values: the Theory of Work Adjustment's 21 needs (as in the
  Minnesota Importance Questionnaire and the O*NET Work Importance
  Profiler), each rated for importance and grouped into O*NET's 6 work
  values.
* Work styles: O*NET's 21 work styles, one self-description item each.

They have not been validated. To use an official short form instead (e.g.
the O*NET Interest Profiler Short Form, under its license), replace the
items for that construct; the scoring stays the same.

Every Likert item is answered 1-5. A dimension's score is the mean of its
items mapped to 0-1: (mean - 1) / 4.

Open-ended prompts follow the assessment design: concrete behaviour first
(phrased as stories, which are harder to answer in a socially desirable
way), then direct reflection. Section titles use plain words, not construct
names.
"""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from src.schema.profile import Interest, WorkStyle, WorkValue


class Construct(StrEnum):
    INTERESTS = "interests"
    WORK_VALUES = "work_values"
    WORK_STYLES = "work_styles"


SCALES: dict[Construct, list[str]] = {
    Construct.INTERESTS: [
        "Strongly dislike",
        "Dislike",
        "Not sure",
        "Like",
        "Strongly like",
    ],
    Construct.WORK_VALUES: [
        "Not important",
        "Slightly important",
        "Moderately important",
        "Very important",
        "Extremely important",
    ],
    Construct.WORK_STYLES: [
        "Not at all like me",
        "A little like me",
        "Somewhat like me",
        "Mostly like me",
        "Very much like me",
    ],
}

SECTION_TITLES: dict[Construct, str] = {
    Construct.INTERESTS: "What you enjoy doing",
    Construct.WORK_VALUES: "What matters to you in a job",
    Construct.WORK_STYLES: "How you tend to work",
}

PROMPTS_FOR_SCALE: dict[Construct, str] = {
    Construct.INTERESTS: "How would you feel about doing this activity at work?",
    Construct.WORK_VALUES: "In your ideal job, how important is it that...",
    Construct.WORK_STYLES: "How well does this describe you?",
}


class Item(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    group: Construct  # which construct the item measures
    dimension: str  # an Interest, WorkValue or WorkStyle value
    text: str


def _items(
    construct: Construct, prefix: str, rows: list[tuple[StrEnum, str]]
) -> list[Item]:
    counts: dict[str, int] = {}
    out = []
    for dim, text in rows:
        counts[dim] = counts.get(dim, 0) + 1
        out.append(
            Item(
                id=f"{prefix}_{dim.value}_{counts[dim]}",
                group=construct,
                dimension=dim.value,
                text=text,
            )
        )
    return out


I = Interest
INTEREST_ITEMS = _items(
    Construct.INTERESTS,
    "int",
    [
        (I.REALISTIC, "Build or repair things with your hands or tools"),
        (I.REALISTIC, "Work outdoors, for example with plants, animals or land"),
        (I.REALISTIC, "Operate machines, vehicles or equipment"),
        (I.REALISTIC, "Assemble or install equipment or furniture"),
        (I.REALISTIC, "Do physical, hands-on work you can see the results of"),
        (I.INVESTIGATIVE, "Run experiments to test an idea"),
        (I.INVESTIGATIVE, "Analyze data to figure out why something happens"),
        (I.INVESTIGATIVE, "Study how living things or the human body work"),
        (I.INVESTIGATIVE, "Solve a hard math or logic problem"),
        (I.INVESTIGATIVE, "Read research to understand a scientific question"),
        (I.ARTISTIC, "Write stories, articles or scripts"),
        (I.ARTISTIC, "Design graphics, websites or products"),
        (I.ARTISTIC, "Perform music, theater or dance"),
        (I.ARTISTIC, "Draw, paint, photograph or film"),
        (I.ARTISTIC, "Come up with original ideas for a creative project"),
        (I.SOCIAL, "Teach or tutor someone"),
        (I.SOCIAL, "Help people work through a personal problem"),
        (I.SOCIAL, "Care for people who are sick or need support"),
        (I.SOCIAL, "Lead activities for a group, such as a club or camp"),
        (I.SOCIAL, "Volunteer to improve your community"),
        (I.ENTERPRISING, "Start and run your own business or project"),
        (I.ENTERPRISING, "Persuade people to buy something or back an idea"),
        (I.ENTERPRISING, "Lead a team toward a goal"),
        (I.ENTERPRISING, "Negotiate a deal or contract"),
        (I.ENTERPRISING, "Pitch a plan to people who make decisions"),
        (I.CONVENTIONAL, "Keep detailed records organized"),
        (I.CONVENTIONAL, "Manage a budget or track spending"),
        (I.CONVENTIONAL, "Check documents or data for errors"),
        (I.CONVENTIONAL, "Follow a clear procedure to get a task done"),
        (I.CONVENTIONAL, "Set up a schedule or system so things run smoothly"),
    ],
)

V = WorkValue
# One item per TWA need, grouped under the O*NET work value it belongs to.
WORK_VALUE_ITEMS = _items(
    Construct.WORK_VALUES,
    "val",
    [
        (V.ACHIEVEMENT, "you can use your abilities and skills"),  # ability utilization
        (
            V.ACHIEVEMENT,
            "you get a feeling of accomplishment from your work",
        ),  # achievement
        (V.WORKING_CONDITIONS, "you are busy all the time"),  # activity
        (V.WORKING_CONDITIONS, "you can work alone on tasks"),  # independence
        (V.WORKING_CONDITIONS, "you do something different every day"),  # variety
        (
            V.WORKING_CONDITIONS,
            "you are paid well compared with others",
        ),  # compensation
        (V.WORKING_CONDITIONS, "the job is steady and secure"),  # security
        (
            V.WORKING_CONDITIONS,
            "the physical working conditions are good",
        ),  # working conditions
        (V.RECOGNITION, "there are chances to be promoted"),  # advancement
        (V.RECOGNITION, "you get credit for the work you do"),  # recognition
        (V.RECOGNITION, "you can tell other people what to do"),  # authority
        (V.RECOGNITION, "the job is respected by others"),  # social status
        (V.RELATIONSHIPS, "your co-workers are easy to get along with"),  # co-workers
        (V.RELATIONSHIPS, "you can do things for other people"),  # social service
        (
            V.RELATIONSHIPS,
            "you never have to do anything you feel is wrong",
        ),  # moral values
        (V.SUPPORT, "the company treats its workers fairly"),  # company policies
        (V.SUPPORT, "your supervisor backs you up"),  # supervision, human relations
        (V.SUPPORT, "your supervisor trains you well"),  # supervision, technical
        (V.INDEPENDENCE, "you can try out your own ideas"),  # creativity
        (V.INDEPENDENCE, "you can make decisions on your own"),  # responsibility
        (V.INDEPENDENCE, "you can plan your work with little supervision"),  # autonomy
    ],
)

S = WorkStyle
WORK_STYLE_ITEMS = _items(
    Construct.WORK_STYLES,
    "sty",
    [
        (
            S.ACHIEVEMENT_ORIENTATION,
            "I set challenging goals for myself and work to reach them.",
        ),
        (S.ADAPTABILITY, "I adjust easily when plans change."),
        (S.ATTENTION_TO_DETAIL, "I check my work carefully for small mistakes."),
        (S.CAUTIOUSNESS, "I think through risks before I act."),
        (S.COOPERATION, "I work well with others, even when we disagree."),
        (S.DEPENDABILITY, "People can count on me to finish what I start."),
        (S.EMPATHY, "I notice how other people are feeling."),
        (S.HUMILITY, "I give others credit and admit when I'm wrong."),
        (S.INITIATIVE, "I take on tasks without being asked."),
        (S.INNOVATION, "I come up with new ways to solve problems."),
        (S.INTEGRITY, "I am honest even when it costs me something."),
        (
            S.INTELLECTUAL_CURIOSITY,
            "I like learning new things just to understand them.",
        ),
        (S.LEADERSHIP_ORIENTATION, "I like taking charge and giving direction."),
        (S.OPTIMISM, "I expect things to work out, even after setbacks."),
        (S.PERSEVERANCE, "I keep going when a task gets difficult."),
        (S.SELF_CONFIDENCE, "I trust my ability to handle new challenges."),
        (S.SELF_CONTROL, "I stay calm and keep my emotions in check under pressure."),
        (S.SINCERITY, "I am open and genuine with people."),
        (S.SOCIAL_ORIENTATION, "I prefer working with people over working alone."),
        (S.STRESS_TOLERANCE, "I handle high-pressure situations well."),
        (
            S.TOLERANCE_FOR_AMBIGUITY,
            "I'm comfortable working on problems with no clear answer.",
        ),
    ],
)

LIKERT_ITEMS: list[Item] = INTEREST_ITEMS + WORK_VALUE_ITEMS + WORK_STYLE_ITEMS
ITEMS_BY_ID: dict[str, Item] = {item.id: item for item in LIKERT_ITEMS}


class OpenPrompt(StrEnum):
    """Open-ended prompts, in the order they are asked."""

    SUCCESS_STORY = "success_story"
    SUCCESS_REFLECTION = "success_reflection"
    ENVIRONMENT = "environment"
    DEAL_BREAKERS = "deal_breakers"
    SKILLS_STORY = "skills_story"
    SKILLS_REFLECTION = "skills_reflection"
    CALLING = "calling"


OPEN_PROMPTS: dict[OpenPrompt, dict[str, str]] = {
    OpenPrompt.SUCCESS_STORY: {
        "section": "What success means to you",
        "text": (
            "Describe a day, at a job, internship, class or project, when you "
            "felt successful. What happened, and what made it feel that way?"
        ),
    },
    OpenPrompt.SUCCESS_REFLECTION: {
        "section": "What success means to you",
        "text": (
            "Ten years from now, what would make you say your career is going "
            "well? Think about pay, the work itself, the people, your time and "
            "what your work does for others."
        ),
    },
    OpenPrompt.ENVIRONMENT: {
        "section": "Your ideal workplace",
        "text": (
            "Describe the setting where you do your best work: who is around "
            "you, where you are, how fast things move, and how much say you "
            "have in what you do."
        ),
    },
    OpenPrompt.DEAL_BREAKERS: {
        "section": "Your ideal workplace",
        "text": (
            "Is there anything a job must not have for you to consider it? For "
            "example: working outdoors in all weather, long hours, dangerous "
            "conditions, lots of public speaking. Leave blank if nothing comes "
            "to mind."
        ),
    },
    OpenPrompt.SKILLS_STORY: {
        "section": "Skills you enjoy using",
        "text": (
            "Tell us about a time you lost track of time working on something. "
            "What were you doing, and what skills were you using?"
        ),
    },
    OpenPrompt.SKILLS_REFLECTION: {
        "section": "Skills you enjoy using",
        "text": "Which skills are you best at, and which do you most enjoy using?",
    },
    OpenPrompt.CALLING: {
        "section": "What draws you",
        "text": (
            "What do you feel drawn to contribute through your work, and to "
            "whom? It's fine if you're still figuring this out; say so."
        ),
    },
}

SALARY_PROMPT = {
    "section": "Pay",
    "text": (
        "What is the lowest yearly salary (US dollars) you'd accept in a "
        "full-time job? Leave blank if you're not sure."
    ),
}


def score_likert(answers: dict[str, int]) -> dict[Construct, dict[str, float]]:
    """Score Likert answers (item id -> 1..5) per construct and dimension.
    Every item must be answered; unknown items are rejected."""
    unknown = set(answers) - set(ITEMS_BY_ID)
    if unknown:
        raise ValueError(f"Unknown items: {sorted(unknown)}")
    missing = set(ITEMS_BY_ID) - set(answers)
    if missing:
        raise ValueError(
            f"Missing answers for {len(missing)} items: {sorted(missing)[:5]}"
        )
    sums: dict[tuple[Construct, str], list[int]] = {}
    for item_id, value in answers.items():
        if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 5:
            raise ValueError(f"Answer to {item_id} must be a whole number from 1 to 5")
        item = ITEMS_BY_ID[item_id]
        sums.setdefault((item.group, item.dimension), []).append(value)
    scores: dict[Construct, dict[str, float]] = {c: {} for c in Construct}
    for (construct, dim), values in sums.items():
        scores[construct][dim] = (sum(values) / len(values) - 1) / 4
    return scores
