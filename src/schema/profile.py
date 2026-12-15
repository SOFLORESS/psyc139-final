"""The shared profile schema.

Every student answer and every O*NET occupation is scored on the same
dimensions, so a student profile and a job profile can be compared directly.

Dimensions come from three O*NET content areas, which together cover both
sides of person-environment fit:

* Interests: the six RIASEC types (O*NET 31.0 "Career Interest Types",
  scale OI, 1-7).
* Work values: the six O*NET work values (O*NET 30.2 "Work Values", scale EX,
  1-7). These are the needs-supplies side: what the job gives the person.
  O*NET dropped Work Values in 30.3, so they come from 30.2, the last release
  that had them.
* Work styles: the 21 O*NET work styles (O*NET 31.0 "Work Styles", scale WI,
  -3 to 3). These are the demands-abilities side: what the job asks of the
  person.

Jobs also carry job-only traits that students are not scored on directly.
The AI extracts the matching preferences from open-ended answers (Bolles'
flower petals) instead:

* Work context: 18 O*NET 31.0 "Work Context" items (scale CX, 1-5, and the
  work week on scale CT, 1-3) covering the people environment, the physical
  setting, and pace and autonomy. Used for environment fit and hard filters.
* Skills: the 35 O*NET 31.0 skills ("Essential Skills" and "Transferable
  Skills", Importance scale IM, 1-5). The abilities side of fit.
* Tasks: the job's O*NET task statements, as text. Embedded for calling fit.

All scores are stored normalized to 0.0-1.0.
"""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Interest(StrEnum):
    REALISTIC = "realistic"
    INVESTIGATIVE = "investigative"
    ARTISTIC = "artistic"
    SOCIAL = "social"
    ENTERPRISING = "enterprising"
    CONVENTIONAL = "conventional"


class WorkValue(StrEnum):
    ACHIEVEMENT = "achievement"
    WORKING_CONDITIONS = "working_conditions"
    RECOGNITION = "recognition"
    RELATIONSHIPS = "relationships"
    SUPPORT = "support"
    INDEPENDENCE = "independence"


class WorkStyle(StrEnum):
    ACHIEVEMENT_ORIENTATION = "achievement_orientation"
    ADAPTABILITY = "adaptability"
    ATTENTION_TO_DETAIL = "attention_to_detail"
    CAUTIOUSNESS = "cautiousness"
    COOPERATION = "cooperation"
    DEPENDABILITY = "dependability"
    EMPATHY = "empathy"
    HUMILITY = "humility"
    INITIATIVE = "initiative"
    INNOVATION = "innovation"
    INTEGRITY = "integrity"
    INTELLECTUAL_CURIOSITY = "intellectual_curiosity"
    LEADERSHIP_ORIENTATION = "leadership_orientation"
    OPTIMISM = "optimism"
    PERSEVERANCE = "perseverance"
    SELF_CONFIDENCE = "self_confidence"
    SELF_CONTROL = "self_control"
    SINCERITY = "sincerity"
    SOCIAL_ORIENTATION = "social_orientation"
    STRESS_TOLERANCE = "stress_tolerance"
    TOLERANCE_FOR_AMBIGUITY = "tolerance_for_ambiguity"


class WorkContext(StrEnum):
    # People environment
    CONTACT_WITH_OTHERS = "contact_with_others"
    TEAMWORK = "teamwork"
    PUBLIC_CONTACT = "public_contact"
    LEADING_OTHERS = "leading_others"
    PUBLIC_SPEAKING = "public_speaking"
    CONFLICT = "conflict"
    # Physical setting
    INDOORS = "indoors"
    OUTDOORS = "outdoors"
    SITTING = "sitting"
    STANDING = "standing"
    HAZARDS = "hazards"
    # Pace, structure and autonomy
    FREEDOM_TO_DECIDE = "freedom_to_decide"
    SET_OWN_GOALS = "set_own_goals"
    REPETITION = "repetition"
    TIME_PRESSURE = "time_pressure"
    COMPETITION = "competition"
    CONSEQUENCE_OF_ERROR = "consequence_of_error"
    LONG_HOURS = "long_hours"


class Skill(StrEnum):
    # Essential skills
    ACTIVE_LEARNING = "active_learning"
    ACTIVE_LISTENING = "active_listening"
    CRITICAL_THINKING = "critical_thinking"
    LEARNING_STRATEGIES = "learning_strategies"
    MATHEMATICS = "mathematics"
    MONITORING = "monitoring"
    READING_COMPREHENSION = "reading_comprehension"
    SCIENCE = "science"
    SPEAKING = "speaking"
    WRITING = "writing"
    # Transferable skills
    COMPLEX_PROBLEM_SOLVING = "complex_problem_solving"
    COORDINATION = "coordination"
    EQUIPMENT_MAINTENANCE = "equipment_maintenance"
    EQUIPMENT_SELECTION = "equipment_selection"
    INSTALLATION = "installation"
    INSTRUCTING = "instructing"
    JUDGMENT_AND_DECISION_MAKING = "judgment_and_decision_making"
    MANAGEMENT_OF_FINANCIAL_RESOURCES = "management_of_financial_resources"
    MANAGEMENT_OF_MATERIAL_RESOURCES = "management_of_material_resources"
    MANAGEMENT_OF_PERSONNEL_RESOURCES = "management_of_personnel_resources"
    NEGOTIATION = "negotiation"
    OPERATION_AND_CONTROL = "operation_and_control"
    OPERATIONS_ANALYSIS = "operations_analysis"
    OPERATIONS_MONITORING = "operations_monitoring"
    PERSUASION = "persuasion"
    PROGRAMMING = "programming"
    QUALITY_CONTROL_ANALYSIS = "quality_control_analysis"
    REPAIRING = "repairing"
    SERVICE_ORIENTATION = "service_orientation"
    SOCIAL_PERCEPTIVENESS = "social_perceptiveness"
    SYSTEMS_ANALYSIS = "systems_analysis"
    SYSTEMS_EVALUATION = "systems_evaluation"
    TECHNOLOGY_DESIGN = "technology_design"
    TIME_MANAGEMENT = "time_management"
    TROUBLESHOOTING = "troubleshooting"


Score = Field(ge=0.0, le=1.0)


class Interests(BaseModel):
    model_config = ConfigDict(extra="forbid")

    realistic: float = Score
    investigative: float = Score
    artistic: float = Score
    social: float = Score
    enterprising: float = Score
    conventional: float = Score


class WorkValues(BaseModel):
    model_config = ConfigDict(extra="forbid")

    achievement: float = Score
    working_conditions: float = Score
    recognition: float = Score
    relationships: float = Score
    support: float = Score
    independence: float = Score


class WorkStyles(BaseModel):
    model_config = ConfigDict(extra="forbid")

    achievement_orientation: float = Score
    adaptability: float = Score
    attention_to_detail: float = Score
    cautiousness: float = Score
    cooperation: float = Score
    dependability: float = Score
    empathy: float = Score
    humility: float = Score
    initiative: float = Score
    innovation: float = Score
    integrity: float = Score
    intellectual_curiosity: float = Score
    leadership_orientation: float = Score
    optimism: float = Score
    perseverance: float = Score
    self_confidence: float = Score
    self_control: float = Score
    sincerity: float = Score
    social_orientation: float = Score
    stress_tolerance: float = Score
    tolerance_for_ambiguity: float = Score


class Profile(BaseModel):
    """Scores on every dimension. Shared by students and jobs."""

    model_config = ConfigDict(extra="forbid")

    interests: Interests
    work_values: WorkValues
    work_styles: WorkStyles


class WorkContextScores(BaseModel):
    """How much of each work context the job has (0 = none, 1 = constant)."""

    model_config = ConfigDict(extra="forbid")

    contact_with_others: float = Score
    teamwork: float = Score
    public_contact: float = Score
    leading_others: float = Score
    public_speaking: float = Score
    conflict: float = Score
    indoors: float = Score
    outdoors: float = Score
    sitting: float = Score
    standing: float = Score
    hazards: float = Score
    freedom_to_decide: float = Score
    set_own_goals: float = Score
    repetition: float = Score
    time_pressure: float = Score
    competition: float = Score
    consequence_of_error: float = Score
    long_hours: float = Score


class Skills(BaseModel):
    """How important each skill is to the job (0 = not, 1 = extremely)."""

    model_config = ConfigDict(extra="forbid")

    active_learning: float = Score
    active_listening: float = Score
    critical_thinking: float = Score
    learning_strategies: float = Score
    mathematics: float = Score
    monitoring: float = Score
    reading_comprehension: float = Score
    science: float = Score
    speaking: float = Score
    writing: float = Score
    complex_problem_solving: float = Score
    coordination: float = Score
    equipment_maintenance: float = Score
    equipment_selection: float = Score
    installation: float = Score
    instructing: float = Score
    judgment_and_decision_making: float = Score
    management_of_financial_resources: float = Score
    management_of_material_resources: float = Score
    management_of_personnel_resources: float = Score
    negotiation: float = Score
    operation_and_control: float = Score
    operations_analysis: float = Score
    operations_monitoring: float = Score
    persuasion: float = Score
    programming: float = Score
    quality_control_analysis: float = Score
    repairing: float = Score
    service_orientation: float = Score
    social_perceptiveness: float = Score
    systems_analysis: float = Score
    systems_evaluation: float = Score
    technology_design: float = Score
    time_management: float = Score
    troubleshooting: float = Score


SocCode = Field(pattern=r"^\d{2}-\d{4}\.\d{2}$")


class RelatedJob(BaseModel):
    """An occupation that a job's missing data was estimated from."""

    model_config = ConfigDict(extra="forbid")

    soc_code: str = SocCode
    title: str = Field(min_length=1)


class Wages(BaseModel):
    """A job's US wages from the BLS Occupational Employment and Wage
    Statistics (OEWS) national file, in dollars a year. Values BLS does not
    publish are None. Some occupations are only paid by the hour (actors,
    dancers): they have hourly_median and no annual figures.
    """

    model_config = ConfigDict(extra="forbid")

    year: int = Field(ge=1997)
    bls_code: str = Field(pattern=r"^\d{2}-\d{4}$")
    bls_title: str = Field(min_length=1)
    broader_group: bool = False  # True: wages are for the BLS group, not this job
    employment: int | None = Field(default=None, ge=0)
    mean: float | None = Field(default=None, ge=0)
    pct10: float | None = Field(default=None, ge=0)
    pct25: float | None = Field(default=None, ge=0)
    median: float | None = Field(default=None, ge=0)
    pct75: float | None = Field(default=None, ge=0)
    pct90: float | None = Field(default=None, ge=0)
    hourly_median: float | None = Field(default=None, ge=0)


class JobTraits(Profile):
    """A job's scores. Same dimensions as Profile, but work values may be
    missing: O*NET 30.2 has none for some newer occupations (e.g. Software
    Developers). The import then estimates them from O*NET's most related
    occupations that have values, and lists those in
    work_values_estimated_from. If none has values either, work values stay
    missing and matching should use interests and work styles only.

    Work context and skills are job-only, and optional for the same reason:
    O*NET has no rating for some occupations. Matching skips a term the job
    has no data for. Wages come from BLS, not O*NET, and are used only as a
    salary filter.
    """

    work_values: WorkValues | None = None
    work_values_estimated_from: list[RelatedJob] = []
    work_context: WorkContextScores | None = None
    skills: Skills | None = None
    wages: Wages | None = None

    @model_validator(mode="after")
    def _estimate_needs_values(self) -> "JobTraits":
        if self.work_values_estimated_from and self.work_values is None:
            raise ValueError("work_values_estimated_from needs work_values")
        return self


class JobProfile(BaseModel):
    """An O*NET occupation described in the shared schema."""

    model_config = ConfigDict(extra="forbid")

    soc_code: str = SocCode
    title: str = Field(min_length=1)
    description: str = ""
    tasks: list[str] = []
    profile: JobTraits

    def data_notes(self) -> list[str]:
        """Plain-text confidence notes for a match: which O*NET data this job
        lacks or has only as an estimate. Empty when its data is complete."""
        traits, notes = self.profile, []
        if traits.work_values is None:
            notes.append(
                "No work values data for this job, so values fit is not scored."
            )
        elif traits.work_values_estimated_from:
            names = ", ".join(r.title for r in traits.work_values_estimated_from)
            notes.append(
                f"Work values for this job are estimated from related jobs: {names}."
            )
        if traits.work_context is None:
            notes.append(
                "No work environment data for this job, so environment fit is not scored."
            )
        if traits.skills is None:
            notes.append("No skills data for this job, so skills fit is not scored.")
        if not self.tasks:
            notes.append("No task descriptions for this job.")
        wages = traits.wages
        if wages is None or wages.median is None:
            notes.append("No yearly wage data for this job.")
        elif wages.broader_group:
            notes.append(
                f"Wages are for the broader BLS group {wages.bls_title!r} "
                "(BLS does not report this job separately)."
            )
        return notes

    def embedding_text(self) -> str:
        return job_text(self.title, self.description, self.tasks)


def job_text(title: str, description: str, tasks: list[str]) -> str:
    """The text embedded for calling fit: title, description, then one task per line."""
    head = f"{title}: {description}" if description else title
    return "\n".join([head, *tasks])


# O*NET element names, as they appear in the database files, mapped to our keys.
ONET_INTEREST_NAMES: dict[str, Interest] = {i.value.title(): i for i in Interest}
ONET_WORK_VALUE_NAMES: dict[str, WorkValue] = {
    "Achievement": WorkValue.ACHIEVEMENT,
    "Working Conditions": WorkValue.WORKING_CONDITIONS,
    "Recognition": WorkValue.RECOGNITION,
    "Relationships": WorkValue.RELATIONSHIPS,
    "Support": WorkValue.SUPPORT,
    "Independence": WorkValue.INDEPENDENCE,
}
ONET_WORK_STYLE_NAMES: dict[str, WorkStyle] = {
    "Achievement Orientation": WorkStyle.ACHIEVEMENT_ORIENTATION,
    "Adaptability": WorkStyle.ADAPTABILITY,
    "Attention to Detail": WorkStyle.ATTENTION_TO_DETAIL,
    "Cautiousness": WorkStyle.CAUTIOUSNESS,
    "Cooperation": WorkStyle.COOPERATION,
    "Dependability": WorkStyle.DEPENDABILITY,
    "Empathy": WorkStyle.EMPATHY,
    "Humility": WorkStyle.HUMILITY,
    "Initiative": WorkStyle.INITIATIVE,
    "Innovation": WorkStyle.INNOVATION,
    "Integrity": WorkStyle.INTEGRITY,
    "Intellectual Curiosity": WorkStyle.INTELLECTUAL_CURIOSITY,
    "Leadership Orientation": WorkStyle.LEADERSHIP_ORIENTATION,
    "Optimism": WorkStyle.OPTIMISM,
    "Perseverance": WorkStyle.PERSEVERANCE,
    "Self-Confidence": WorkStyle.SELF_CONFIDENCE,
    "Self-Control": WorkStyle.SELF_CONTROL,
    "Sincerity": WorkStyle.SINCERITY,
    "Social Orientation": WorkStyle.SOCIAL_ORIENTATION,
    "Stress Tolerance": WorkStyle.STRESS_TOLERANCE,
    "Tolerance for Ambiguity": WorkStyle.TOLERANCE_FOR_AMBIGUITY,
}

ONET_WORK_CONTEXT_NAMES: dict[str, WorkContext] = {
    "Contact With Others": WorkContext.CONTACT_WITH_OTHERS,
    "Work With or Contribute to a Work Group or Team": WorkContext.TEAMWORK,
    "Deal With External Customers or the Public in General": WorkContext.PUBLIC_CONTACT,
    "Coordinate or Lead Others in Accomplishing Work Activities": WorkContext.LEADING_OTHERS,
    "Public Speaking": WorkContext.PUBLIC_SPEAKING,
    "Conflict Situations": WorkContext.CONFLICT,
    "Indoors, Environmentally Controlled": WorkContext.INDOORS,
    "Outdoors, Exposed to All Weather Conditions": WorkContext.OUTDOORS,
    "Spend Time Sitting": WorkContext.SITTING,
    "Spend Time Standing": WorkContext.STANDING,
    "Exposed to Hazardous Conditions": WorkContext.HAZARDS,
    "Freedom to Make Decisions": WorkContext.FREEDOM_TO_DECIDE,
    "Determine Tasks, Priorities and Goals": WorkContext.SET_OWN_GOALS,
    "Importance of Repeating Same Tasks": WorkContext.REPETITION,
    "Time Pressure": WorkContext.TIME_PRESSURE,
    "Level of Competition": WorkContext.COMPETITION,
    "Consequence of Error": WorkContext.CONSEQUENCE_OF_ERROR,
    "Duration of Typical Work Week": WorkContext.LONG_HOURS,  # scale CT
}
# O*NET writes skills in title case with lowercase "and"/"of".
ONET_SKILL_NAMES: dict[str, Skill] = {
    " ".join(
        w if w in ("and", "of") else w.capitalize() for w in skill.value.split("_")
    ): skill
    for skill in Skill
}

# Ranges of the O*NET scales we use, from scales_reference.csv.
ONET_SCALES: dict[str, tuple[float, float]] = {
    "OI": (1.0, 7.0),  # Occupational Interests
    "EX": (1.0, 7.0),  # Work Values Extent
    "WI": (-3.0, 3.0),  # Work Styles Impact
    "CX": (1.0, 5.0),  # Work Context
    "CT": (1.0, 3.0),  # Work Context, work week: <40, 40, >40 hours
    "IM": (1.0, 5.0),  # Skills Importance
}


def normalize_onet(value: float, scale_id: str = "OI") -> float:
    """Map an O*NET score onto 0.0-1.0 for its scale, clamping out-of-range values."""
    low, high = ONET_SCALES[scale_id]
    scaled = (value - low) / (high - low)
    return min(1.0, max(0.0, scaled))
