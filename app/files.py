"""Which files of a project the static checks read. Nothing from the project is run."""
import os
import subprocess
from pathlib import Path

SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", "dist", "build"}
ENV_TEMPLATES = (".example", ".sample", ".template")


def is_local_env(name: str) -> bool:
    return (name == ".env" or name.startswith(".env.")) and not name.endswith(ENV_TEMPLATES)


def _git(project: Path, *arguments):
    # fsmonitor is switched off because a repository's own settings could make it run a program.
    result = subprocess.run(["git", "-C", str(project), "-c", "core.fsmonitor=false", "ls-files", "-z", *arguments],
                            capture_output=True, timeout=30, check=True)
    return [name for name in result.stdout.decode("utf-8", "surrogateescape").split("\0") if name]


def list_files(project: Path):
    """Return (files, skipped, problems). Paths are relative to the project.

    In a Git repository: every tracked file, plus new files Git does not ignore. A committed
    .env is read; an untracked one is left alone.
    """
    problems = []
    try:
        tracked = set(_git(project, "--cached"))
        new = set(_git(project, "--others", "--exclude-standard"))
    except (OSError, subprocess.SubprocessError):
        if any((folder / ".git").exists() for folder in (project, *project.parents)):
            problems.append("Git could not list the project's files.")
        tracked, new = set(), set()
        for folder, dirs, names in os.walk(project):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            new.update(Path(folder, name).relative_to(project).as_posix() for name in names)
    new = {name for name in new
           if not SKIP_DIRS & set(Path(name).parts[:-1]) and not is_local_env(Path(name).name)}
    files, skipped = [], set()
    for name in sorted(tracked | new):
        file = project / name
        if file.is_symlink():
            if not file.resolve().is_relative_to(project):
                skipped.add(name)
        elif file.is_dir():  # a submodule or nested repository
            skipped.add(name)
        elif file.is_file():
            files.append(name)
    return files, skipped, problems
