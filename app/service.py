"""AEGIS's logic. The web server and any future web framework call assess()."""
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app import brain
from app import security_authentication as authentication
from app import security_secrets as secrets
from app.schemas import AssessmentReport, AssessmentRequest

AREAS = ["authentication", "secrets", "dependencies"]


class PathNotAllowed(ValueError):
    pass


def resolve_project_path(raw: str, root: Path) -> Path:
    """Return the real folder for `raw`, refusing anything outside `root`."""
    root = root.resolve()
    try:
        path = (root / raw).resolve()
        is_folder = path.is_dir()
    except (OSError, RuntimeError, ValueError):
        raise PathNotAllowed("repository_path is not a usable path") from None
    if not path.is_relative_to(root):
        raise PathNotAllowed("repository_path must be inside the allowed project folder")
    if not is_folder:
        raise PathNotAllowed("repository_path is not an existing folder")
    return path


def assess(request: AssessmentRequest, root: Path, ai_client=None) -> AssessmentReport:
    project = resolve_project_path(request.repository_path, root)
    findings, assessed, limitations = [], [], []
    checks, bad_config = [], False
    try:
        config = authentication.load_config(project)
        if config is None:
            limitations.append("No aegis.json in the project, so access control was not tested.")
        else:
            checks = authentication.run_checks(config)
    except authentication.BadConfig as error:
        config, bad_config = None, True
        limitations.append(str(error))

    previous = set(request.previous_finding_ids)
    for check in checks:
        if check["result"] == "failed":
            status = "unresolved" if check["id"] in previous else "not_verified"
        elif check["id"] in previous:
            status = "resolved" if check["result"] == "passed" else "inconclusive"
        else:
            continue
        findings.append(authentication.to_finding(check, config["source"], status))

    hits, scanned, skipped = secrets.scan(project)
    for identifier, (path, line, kind) in hits.items():
        status = "unresolved" if identifier in previous else "not_verified"
        findings.append(secrets.to_finding(identifier, path, line, kind, status))
    unrecheckable = set()
    for identifier in sorted(previous - set(hits)):
        if not identifier.startswith("SECRET:"):
            continue
        path, _, kind = identifier.removeprefix("SECRET:").rpartition(":")
        if path in scanned:
            findings.append(secrets.to_finding(identifier, path, None, kind.split("#")[0], "resolved"))
        else:  # deleted, skipped or unreadable: we cannot say it was fixed
            unrecheckable.add(identifier)
    if scanned:
        assessed.append("secrets")
    if skipped:
        limitations.append(f"{len(skipped)} file(s) were too large or unreadable and not searched for secrets.")

    unknown = unrecheckable | {i for i in previous if not i.startswith("SECRET:")} - {c["id"] for c in checks}
    if unknown:
        limitations.append("Could not recheck: " + ", ".join(sorted(unknown)))
    unclear = [c for c in checks if c["result"] == "inconclusive"]
    limitations += sorted({"Inconclusive: " + c["evidence"] for c in unclear})
    if checks and len(unclear) < len(checks):
        assessed.append("authentication")

    if any(f.verification_status in ("not_verified", "unresolved") for f in findings):
        overall, action = "findings_open", "Assign a builder to fix the findings, restart the app, then recheck."
    elif unclear or unknown:
        overall, action = "inconclusive", "Fix what stopped the checks, then run them again."
    elif checks or (scanned and not bad_config):
        overall, action = "passed_checked_scope", "Only the checks in areas_assessed passed. Review the rest separately."
    else:
        overall, action = "not_assessed", "Do not treat this project as reviewed."
    limitations.append("Access control covers only routes in aegis.json. The secret check knows a few patterns, "
                       "skips .env files and Git history, and can miss secrets. Dependencies are not checked.")

    advice = None
    if request.use_ai and findings:
        try:
            advice = brain.explain(request.project_description, findings, ai_client)
        except brain.BrainError as error:
            limitations.append(f"AI explanation unavailable: {error}. The findings above do not depend on it.")

    return AssessmentReport(
        assessment_id=str(uuid.uuid4()),
        project_name=request.project_name,
        timestamp=datetime.now(timezone.utc).isoformat(),
        overall_status=overall,
        findings=findings,
        areas_assessed=assessed,
        areas_not_assessed=[area for area in AREAS if area not in assessed],
        limitations=limitations,
        recommended_next_action=action,
        ai=advice,
    )
