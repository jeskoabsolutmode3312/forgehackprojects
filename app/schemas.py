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
    use_osv: bool = False  # sends package names and versions to api.osv.dev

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
        if not (isinstance(previous, list) and len(previous) <= 500
                and all(isinstance(i, str) and len(i) <= 300 for i in previous)):
            problems.append({"field": "previous_finding_ids", "problem": "must be a list of finding ids"})
        flags = {name: data.get(name, False) for name in ("use_ai", "use_osv")}
        for name, value in flags.items():
            if not isinstance(value, bool):
                problems.append({"field": name, "problem": "must be true or false"})
        for name in sorted(set(data) - set(FIELDS) - {"previous_finding_ids", *flags}):
            problems.append({"field": name[:50], "problem": "is not a known field"})
        if problems:
            raise InvalidRequest(problems)
        return cls(**{name: data[name] for name in FIELDS}, previous_finding_ids=tuple(previous), **flags)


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
    gate_decision: str = "BLOCKED"  # PASS, FAIL or BLOCKED; only PASS is approval
    blocked_reasons: tuple = ()
    tested_target: object = None  # the address live checks ran against
    ai: object = None  # {model, summary, advice} when the AI step ran
