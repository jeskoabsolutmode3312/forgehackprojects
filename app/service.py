"""AEGIS's logic. The web server and any future web framework call assess()."""
import uuid
from datetime import datetime, timezone
from pathlib import Path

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


def assess(request: AssessmentRequest, root: Path) -> AssessmentReport:
    resolve_project_path(request.repository_path, root)
    return AssessmentReport(
        assessment_id=str(uuid.uuid4()),
        project_name=request.project_name,
        timestamp=datetime.now(timezone.utc).isoformat(),
        overall_status="not_assessed",
        findings=[],
        areas_assessed=[],
        areas_not_assessed=list(AREAS),
        limitations=[
            "Security checks are not implemented yet. No findings does NOT mean the project is safe."
        ],
        recommended_next_action="Do not treat this project as reviewed.",
    )
