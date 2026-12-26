"""AEGIS's logic. The web server and any future web framework call assess()."""
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app import brain
from app import security_authentication as authentication
from app import security_dependencies as dependencies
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


def assess(request: AssessmentRequest, root: Path, ai_client=None, allowed_target="",
           osv_query=dependencies.query_osv) -> AssessmentReport:
    project = resolve_project_path(request.repository_path, root)
    findings, assessed, limitations = [], [], []
    checks, target = [], None
    try:
        config = authentication.load_config(project)
        if config is None:
            limitations.append("No aegis.json in the project, so access control was not tested.")
        elif allowed_target != f"127.0.0.1:{config['port']}":
            limitations.append(f"Live checks were not approved, so nothing was sent. If 127.0.0.1:{config['port']} "
                               f"is your app, add --allow-target 127.0.0.1:{config['port']}")
        else:
            target = allowed_target
            checks = authentication.run_checks(config)
    except authentication.BadConfig as error:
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

    hits, scanned, skipped, problems = secrets.scan(project)
    for identifier, (path, line, kind) in hits.items():
        status = "unresolved" if identifier in previous else "not_verified"
        findings.append(secrets.to_finding(identifier, path, line, kind, status))
    unrecheckable = set()
    for identifier in sorted(previous - set(hits)):
        if not identifier.startswith("SECRET:"):
            continue
        parts = identifier.removeprefix("SECRET:").rsplit(":", 2)
        if len(parts) == 3 and parts[0] in scanned:
            path, kind = parts[:2]
            remains = any((p, k) == (path, kind) for p, _, k in hits.values())
            findings.append(secrets.to_finding(identifier, path, None, kind,
                                               "inconclusive" if remains else "resolved"))
        else:  # deleted, skipped or unreadable: we cannot say it was fixed
            unrecheckable.add(identifier)
    if scanned and not skipped and not problems:
        assessed.append("secrets")
    limitations += problems
    if skipped:
        limitations.append(f"{len(skipped)} file(s) were too large, unreadable or outside the project "
                           "and not searched for secrets.")

    files = sorted(scanned)
    vulnerable, count, problems = dependencies.check(project, files, osv_query if request.use_osv else None)
    for identifier, details in vulnerable.items():
        status = "unresolved" if identifier in previous else "not_verified"
        findings.append(dependencies.to_finding(identifier, *details, status))
    for identifier in sorted(previous - set(vulnerable)):
        if not identifier.startswith("DEP:"):
            continue
        if problems or identifier.count(":") != 3 or "@" not in identifier:
            unrecheckable.add(identifier)
        else:
            package, advisory = identifier.split(":", 2)[2].rsplit(":", 1)
            name, version = package.rsplit("@", 1)
            findings.append(dependencies.to_finding(identifier, "dependency manifest", name, version,
                                                    advisory, "resolved"))
    if scanned and not problems:
        assessed.append("dependencies")
    limitations += problems

    unknown = unrecheckable | {i for i in previous if not i.startswith(("SECRET:", "DEP:"))} - {c["id"] for c in checks}
    if unknown:
        limitations.append("Could not recheck: " + ", ".join(sorted(unknown)))
    unclear = [c for c in checks if c["result"] == "inconclusive"]
    limitations += sorted({"Inconclusive: " + c["evidence"] for c in unclear})
    if checks and not unclear:
        assessed.append("authentication")

    open_findings = any(f.verification_status in ("not_verified", "unresolved") for f in findings)
    blocked = [f"The {area} check did not run." for area in AREAS if area not in assessed]
    blocked += limitations  # anything that stopped or narrowed a check blocks approval
    if any(f.verification_status == "inconclusive" for f in findings):
        blocked.append("At least one earlier finding could not be confirmed as fixed.")
    if open_findings:
        gate, overall = "FAIL", "findings_open"
        action = "Fix the findings, restart the app, then recheck."
    elif blocked:
        gate, overall = "BLOCKED", "inconclusive" if assessed else "not_assessed"
        action = "Do not approve. Resolve what blocked the checks, then run them again."
    else:
        gate, overall = "PASS", "passed_checked_scope"
        action = "The checks in areas_assessed passed. This does not prove the application is secure."
    limitations.append("Git history was NOT scanned: a secret removed from the code can still be there.")
    limitations.append("Access control covers only GET requests to the routes listed in aegis.json, so check that "
                       "none are missing. The secret check knows a few patterns and can miss secrets. Python "
                       "imports are matched to requirements files; other languages' imports are not.")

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
        gate_decision=gate,
        tested_target=target,
        blocked_reasons=tuple(blocked),
        ai=advice,
    )
