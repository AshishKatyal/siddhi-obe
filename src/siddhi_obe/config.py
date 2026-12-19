"""All settings in one place. Every value has a default that follows common NBA practice; change any of them."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class Config:
    # A student "attains" a CO in a component if they score at least this % of the marks mapped to that CO.
    target_percent: float = 60.0

    # Attainment level from the % of students who reached the target: {level: minimum % of students}.
    # Default: level 3 if >= 70% of students, level 2 if >= 60%, level 1 if >= 50%, else 0.
    level_thresholds: dict[int, float] = field(default_factory=lambda: {3: 70.0, 2: 60.0, 1: 50.0})

    # Assessment names that count as the external (end-semester / university) exam; everything else is internal.
    external_assessments: tuple[str, ...] = ("ESE", "SEE", "END SEM", "ENDSEM", "EXTERNAL", "UNIVERSITY")

    # Weights inside direct attainment (must add up to 1).
    internal_weight: float = 0.4
    external_weight: float = 0.6

    # Weights of direct and indirect (course exit survey) attainment (must add up to 1).
    # If no survey is given, direct attainment is used alone.
    direct_weight: float = 0.8
    indirect_weight: float = 0.2

    # Course exit survey rating scale, e.g. 1-5. Average rating is converted linearly to the 0-3 level scale.
    survey_scale_max: float = 5.0

    # A CO counts as "attained" if its final level is at least this.
    co_target_level: float = 2.0

    # Blank marks: True = count as 0, False = treat as absent and leave the student out of that item.
    blank_as_zero: bool = False

    # Decimal places in reports.
    decimals: int = 2

    def validate(self) -> None:
        problems = []
        if not 0 < self.target_percent <= 100:
            problems.append("target_percent must be between 0 and 100")
        if abs(self.internal_weight + self.external_weight - 1) > 1e-6:
            problems.append("internal_weight + external_weight must equal 1")
        if abs(self.direct_weight + self.indirect_weight - 1) > 1e-6:
            problems.append("direct_weight + indirect_weight must equal 1")
        levels = sorted(self.level_thresholds.items(), reverse=True)
        if any(b[1] > a[1] for a, b in zip(levels, levels[1:])):
            problems.append("higher levels must need an equal or higher % of students")
        if self.survey_scale_max <= 0:
            problems.append("survey_scale_max must be positive")
        if problems:
            raise ValueError("Invalid settings: " + "; ".join(problems))

    def level_for(self, percent_students: float) -> int:
        for level, minimum in sorted(self.level_thresholds.items(), reverse=True):
            if percent_students >= minimum:
                return level
        return 0

    def to_dict(self) -> dict:
        d = asdict(self)
        d["level_thresholds"] = {str(k): v for k, v in self.level_thresholds.items()}
        d["external_assessments"] = list(self.external_assessments)
        return d
