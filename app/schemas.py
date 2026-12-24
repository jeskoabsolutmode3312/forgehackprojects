"""What AEGIS accepts and returns. No web code here."""
from dataclasses import dataclass

FIELDS = {"project_name": 200, "project_description": 4000, "repository_path": 1000}


class InvalidRequest(ValueError):
    def __init__(self, problems: list):
        super().__init__("; ".join(f"{p['field']}: {p['problem']}" for p in problems))
        self.problems = problems


@dataclass(frozen=True)
class AssessmentRequest:
    project_name: str
    project_description: str
    repository_path: str

    @classmethod
    def from_dict(cls, data: object) -> "AssessmentRequest":
        if not isinstance(data, dict):
            raise InvalidRequest([{"field": "body", "problem": "must be a JSON object"}])
        problems = []
        for name, limit in FIELDS.items():
            value = data.get(name)
            if name not in data:
                problems.append({"field": name, "problem": "is required"})
            elif not isinstance(value, str) or not value.strip():
                problems.append({"field": name, "problem": "must be a non-empty string"})
            elif len(value) > limit:
                problems.append({"field": name, "problem": f"is longer than {limit} characters"})
        for name in sorted(set(data) - set(FIELDS)):
            problems.append({"field": name[:50], "problem": "is not a known field"})
        if problems:
            raise InvalidRequest(problems)
        return cls(**data)


@dataclass(frozen=True)
class AssessmentReport:
    assessment_id: str
    project_name: str
    timestamp: str
    overall_status: str  # "not_assessed" until the security checks exist
    findings: list
    areas_assessed: list
    areas_not_assessed: list
    limitations: list
    recommended_next_action: str
