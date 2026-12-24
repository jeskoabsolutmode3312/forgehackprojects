"""What AEGIS accepts and returns. No web code here."""
from dataclasses import dataclass

FIELDS = {"project_name": 200, "project_description": 4000, "repository_path": 1000}


class InvalidRequest(ValueError):
    def __init__(self, problems: list):
        super().__init__("; ".join(f"{p['field']}: {p['problem']}" for p in problems))
        self.problems = problems


@dataclass(frozen=True)
class Finding:
    id: str
    category: str
    title: str
    severity: str
    confidence: str
    file_path: str
    line_number: object  # int, or None when unknown
    description: str
    evidence: str
    impact: str
    recommended_fix: str
    verification_status: str  # not_verified, unresolved, resolved or inconclusive


@dataclass(frozen=True)
class AssessmentRequest:
    project_name: str
    project_description: str
    repository_path: str
    previous_finding_ids: tuple = ()  # ids from an earlier report, to recheck
    use_ai: bool = False  # off unless asked, so credits are never spent by surprise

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
        previous = data.get("previous_finding_ids", [])
        if not (isinstance(previous, list) and len(previous) <= 100
                and all(isinstance(i, str) and len(i) <= 300 for i in previous)):
            problems.append({"field": "previous_finding_ids", "problem": "must be a list of finding ids"})
        use_ai = data.get("use_ai", False)
        if not isinstance(use_ai, bool):
            problems.append({"field": "use_ai", "problem": "must be true or false"})
        for name in sorted(set(data) - set(FIELDS) - {"previous_finding_ids", "use_ai"}):
            problems.append({"field": name[:50], "problem": "is not a known field"})
        if problems:
            raise InvalidRequest(problems)
        return cls(**{name: data[name] for name in FIELDS}, previous_finding_ids=tuple(previous), use_ai=use_ai)


@dataclass(frozen=True)
class AssessmentReport:
    assessment_id: str
    project_name: str
    timestamp: str
    overall_status: str  # not_assessed, findings_open, inconclusive or passed_checked_scope
    findings: list
    areas_assessed: list
    areas_not_assessed: list
    limitations: list
    recommended_next_action: str
    ai: object = None  # {model, summary, advice} when the AI step ran
