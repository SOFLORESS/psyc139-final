"""The shared profile schema.

Every student answer and every O*NET occupation is scored on the same
dimensions, so a student profile and a job profile can be compared directly.

Dimensions come from two O*NET content areas:

* Interests: the six RIASEC types (O*NET "Interests", scale OI, 1-7).
* Work styles: the 21 O*NET work styles (O*NET "Work Styles", scale WI, -3 to 3).
  O*NET 31.0 replaced the older Work Values with these.

All scores are stored normalized to 0.0-1.0.
"""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class Interest(StrEnum):
    REALISTIC = "realistic"
    INVESTIGATIVE = "investigative"
    ARTISTIC = "artistic"
    SOCIAL = "social"
    ENTERPRISING = "enterprising"
    CONVENTIONAL = "conventional"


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


Score = Field(ge=0.0, le=1.0)


class Interests(BaseModel):
    model_config = ConfigDict(extra="forbid")

    realistic: float = Score
    investigative: float = Score
    artistic: float = Score
    social: float = Score
    enterprising: float = Score
    conventional: float = Score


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
    work_styles: WorkStyles


class JobProfile(BaseModel):
    """An O*NET occupation described in the shared schema."""

    model_config = ConfigDict(extra="forbid")

    soc_code: str = Field(pattern=r"^\d{2}-\d{4}\.\d{2}$")
    title: str = Field(min_length=1)
    description: str = ""
    profile: Profile


# O*NET element names, as they appear in the database files, mapped to our keys.
ONET_INTEREST_NAMES: dict[str, Interest] = {i.value.title(): i for i in Interest}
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

# Ranges of the O*NET scales we use, from scales_reference.csv.
ONET_SCALES: dict[str, tuple[float, float]] = {
    "OI": (1.0, 7.0),  # Occupational Interests
    "WI": (-3.0, 3.0),  # Work Styles Impact
}


def normalize_onet(value: float, scale_id: str = "OI") -> float:
    """Map an O*NET score onto 0.0-1.0 for its scale, clamping out-of-range values."""
    low, high = ONET_SCALES[scale_id]
    scaled = (value - low) / (high - low)
    return min(1.0, max(0.0, scaled))
