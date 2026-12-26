"""Settings, read from environment variables."""
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    project_root: Path  # AEGIS may only assess folders inside this one
    allowed_target: str = ""  # the one address live checks may use, e.g. 127.0.0.1:8001


def load_settings() -> Settings:
    return Settings(
        host="127.0.0.1",  # local only: AEGIS has no login of its own
        port=8000,
        project_root=Path(os.getenv("AEGIS_PROJECT_ROOT") or Path.cwd()).resolve(),
        allowed_target=os.getenv("AEGIS_ALLOWED_TARGET", ""),
    )
