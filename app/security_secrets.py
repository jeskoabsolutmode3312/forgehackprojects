"""Secret check: look for keys and passwords written into the code.

Reads text files only and runs nothing. A secret's value is never put in a report.
"""
import os
import re
from pathlib import Path

from app.schemas import Finding

SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", "dist", "build"}
SUFFIXES = {".py", ".js", ".jsx", ".ts", ".tsx", ".json", ".yaml", ".yml", ".toml", ".ini", ".sh",
            ".java", ".go", ".rb", ".php", ".pem", ".key"}
MAX_BYTES = 256 * 1024
MAX_FILES = 2000

PATTERNS = [
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github-token", re.compile(r"\b(?:ghp_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{40,})")),
    ("private-key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("api-key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}")),
]
# A quoted value assigned to a name such as API_KEY, password or client_secret.
ASSIGNMENT = re.compile(
    r"""(?i)\b([a-z0-9_]*(?:api_?key|secret|password|passwd|token))["']?\s*[:=]\s*["']([^"'\s),;:\]}][^"'\s]{7,})["']""")
PLACEHOLDER = re.compile(r"(?i)example|changeme|your[_-]|xxxx|\*\*\*|^<|\$\{|^fake")


def scan(project: Path):
    """Return (hits, scanned_files, skipped_files). Paths are relative to the project."""
    hits, scanned, skipped = {}, set(), set()
    for folder, dirs, names in os.walk(project):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(names):
            file = Path(folder, name)
            if file.suffix.lower() not in SUFFIXES or file.is_symlink():
                continue
            relative = file.relative_to(project).as_posix()
            try:
                if len(scanned) >= MAX_FILES or file.stat().st_size > MAX_BYTES:
                    skipped.add(relative)
                    continue
                text = file.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                skipped.add(relative)
                continue
            scanned.add(relative)
            seen = {}
            for number, line in enumerate(text.splitlines(), 1):
                kinds = [kind for kind, pattern in PATTERNS if pattern.search(line)]
                if not kinds:
                    kinds = [m[1] for m in ASSIGNMENT.finditer(line) if not PLACEHOLDER.search(m[2])]
                for kind in kinds:
                    seen[kind] = seen.get(kind, 0) + 1
                    # Not the line number, so that moving a secret does not look like fixing it.
                    hits[f"SECRET:{relative}:{kind}#{seen[kind]}"] = (relative, number, kind)
    return hits, scanned, skipped


def to_finding(identifier: str, path: str, line, kind: str, status: str) -> Finding:
    where = f"{path} line {line}" if line else path
    return Finding(
        id=identifier,
        category="secrets",
        title=f"Secret written into the code: {kind} in {path}",
        severity="high",
        confidence="medium",
        file_path=path,
        line_number=line,
        description="A key or password appears directly in a source file.",
        evidence=(f"{where} no longer matches" if status == "resolved"
                  else f"{where} matches {kind}; value hidden. Whether it works was not tested."),
        impact="Anyone who can read the code can use this secret.",
        recommended_fix="Read it from an environment variable, and replace the secret: "
                        "removing it from the code does not remove it from Git history.",
        verification_status=status,
    )
