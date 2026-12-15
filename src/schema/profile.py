"""The shared profile schema.

Every student answer and every O*NET occupation is scored on the same
dimensions, so a student profile and a job profile can be compared directly.

Dimensions come from two O*NET content areas:

* Interests: the six RIASEC types (O*NET "Interests", scale OI, 1-7).
* Work values: the six O*NET work values (O*NET "Work Values", scale EX, 1-7).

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


class WorkValue(StrEnum):
    ACHIEVEMENT = "achievement"
    WORKING_CONDITIONS = "working_conditions"
    RECOGNITION = "recognition"
    RELATIONSHIPS = "relationships"
    SUPPORT = "support"
    INDEPENDENCE = "independence"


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


class Profile(BaseModel):
    """Scores on every dimension. Shared by students and jobs."""

    model_config = ConfigDict(extra="forbid")

    interests: Interests
    work_values: WorkValues


class JobProfile(BaseModel):
    """An O*NET occupation described in the shared schema."""

    model_config = ConfigDict(extra="forbid")

    soc_code: str = Field(pattern=r"^\d{2}-\d{4}\.\d{2}$")
    title: str = Field(min_length=1)
    description: str = ""
    profile: Profile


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

ONET_SCALE_MIN = 1.0
ONET_SCALE_MAX = 7.0


def normalize_onet(value: float) -> float:
    """Map an O*NET 1-7 score onto 0.0-1.0, clamping out-of-range values."""
    scaled = (value - ONET_SCALE_MIN) / (ONET_SCALE_MAX - ONET_SCALE_MIN)
    return min(1.0, max(0.0, scaled))
