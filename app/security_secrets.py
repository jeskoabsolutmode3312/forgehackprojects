"""Secret check: look for keys and passwords written into the code.

Reads text files only and runs nothing. A secret's value is never put in a report, and
finding ids are built from the line with the value removed.
"""
import hashlib
import json
import re
from pathlib import Path

from app.files import list_files
from app.schemas import Finding

MAX_BYTES = 512 * 1024
MAX_FILES = 3000
BINARY = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".zip", ".gz", ".woff", ".woff2",
          ".ttf", ".mp4", ".mov", ".mp3", ".pyc"}
CONFIG_SUFFIXES = {".yaml", ".yml", ".env", ".ini", ".toml", ".cfg", ".conf", ".properties", ".sh"}

PATTERNS = [
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github-token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{40,})")),
    ("private-key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("api-key", re.compile(r"\b(?:sk-[A-Za-z0-9_-]{20,}|sk_live_[A-Za-z0-9]{16,}|AIza[0-9A-Za-z_-]{35})")),
    ("slack-token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{20,}")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("password-in-url", re.compile(r"\b[a-z][a-z0-9+.-]*://[^/\s:@\"']+:([^/\s@\"'$<{]{6,})@")),
]
NAMES = r"(?:api_?key|secret|secret_?key|access_?key|private_?key|password|passwd|token)"
# A quoted value given to a name such as API_KEY, password or client_secret.
QUOTED = re.compile(rf"""(?i)\b([a-z0-9_-]*{NAMES})["']?\s*[:=]\s*["']([^"'\s),;:\]}}][^"'\s]{{7,}})["']""")
# The same without quotes, only in configuration files, where that is normal.
BARE = re.compile(rf"""(?i)^\s*(?:export\s+|ENV\s+|-\s+)?([a-z0-9_.-]*{NAMES})\s*[:=]\s*([^\s"'#(]{{8,}})\s*(?:#.*)?$""")
# Only a value that is entirely a stand-in is ignored.
PLACEHOLDER = re.compile(r"(?i)__[a-z0-9_]+__|\{env:[a-z0-9_]+\}|<.*>|\$.*|\{\{.*\}\}|%s.*|x+|\*+|change[-_]?me|your[-_][a-z0-9_-]*|"
                         r"example[-_]?(?:key|token|secret|password|value)?|placeholder|redacted|dummy[-_]?value")


def _line_hits(line: str, is_config: bool):
    """Return [(kind, secret value)] for one line."""
    found = [(kind, m[m.lastindex or 0]) for kind, pattern in PATTERNS for m in pattern.finditer(line)]
    if found:
        return found
    matches = list(QUOTED.finditer(line))
    if not matches and is_config:
        matches = list(BARE.finditer(line))
    return [(m[1], m[2]) for m in matches if not PLACEHOLDER.fullmatch(m[2])]


def _nested_json(value, path=(), inside=False):
    """Strings held anywhere below a key named like a credential, e.g. {"tokens": {"alice": ".."}}."""
    if isinstance(value, dict):
        for key, item in value.items():
            named = re.fullmatch(rf"(?i)[a-z0-9_-]*{NAMES}s?", key)
            yield from _nested_json(item, (*path, key), inside or bool(named))
    elif isinstance(value, list):
        for item in value:
            yield from _nested_json(item, path, inside)
    elif inside and isinstance(value, str) and len(value) >= 8 and not PLACEHOLDER.fullmatch(value):
        yield path, value


def scan(project: Path):
    """Return (hits, scanned_files, skipped_files, problems)."""
    hits, scanned = {}, set()
    files, skipped, problems = list_files(project)
    for relative in files:
        file = project / relative
        if file.suffix.lower() in BINARY:
            continue
        try:
            if len(scanned) >= MAX_FILES or file.stat().st_size > MAX_BYTES:
                skipped.add(relative)
                continue
            text = file.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            skipped.add(relative)
            continue
        scanned.add(relative)
        is_config = file.suffix.lower() in CONFIG_SUFFIXES or file.name.startswith((".env", "Dockerfile"))
        found, values = [], set()  # found: (line, kind, context without the value)
        for number, line in enumerate(text.splitlines(), 1):
            matches = _line_hits(line, is_config)
            context = line.strip()
            for _, value in matches:
                context = context.replace(value, "*")
                values.add(value)
            found += [(number, kind, context) for kind, _ in matches]
        if file.suffix.lower() == ".json":
            try:
                for path, value in _nested_json(json.loads(text)):
                    if value not in values:
                        found.append((None, str(path[-1]), ".".join(path)))
            except (ValueError, RecursionError):
                pass  # the line patterns above still ran
        seen = {}
        for number, kind, context in found:
            mark = hashlib.sha256(context.encode()).hexdigest()[:10]
            seen[kind, mark] = seen.get((kind, mark), 0) + 1
            hits[f"SECRET:{relative}:{kind}:{mark}#{seen[kind, mark]}"] = (relative, number, kind)
    return hits, scanned, skipped, problems


def to_finding(identifier: str, path: str, line, kind: str, status: str) -> Finding:
    where = f"{path} line {line}" if line else path
    evidence = f"{where} matches {kind}; value hidden. Whether it works was not tested."
    if status == "resolved":
        evidence = f"{path} no longer contains a {kind} match"
    elif status == "inconclusive":
        evidence = f"{path} changed, but still contains another {kind} match"
    return Finding(
        id=identifier,
        category="secrets",
        title=f"Secret written into the code: {kind} in {path}",
        severity="high",
        confidence="medium",
        file_path=path,
        line_number=line,
        description="A key or password appears directly in a file.",
        evidence=evidence,
        impact="Anyone who can read the code can use this secret.",
        recommended_fix="Read it from an environment variable, and replace the secret: "
                        "removing it from the code does not remove it from Git history.",
        verification_status=status,
    )
