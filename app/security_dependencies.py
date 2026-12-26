"""Dependency check: are third-party packages pinned, and do they have known problems?

Reads manifests only; installs and runs nothing. The vulnerability lookup is optional and
sends only package names and versions to https://api.osv.dev.
"""
import ast
import json
import re
import sys
import urllib.request
from pathlib import Path

from app.schemas import Finding

MAX_BYTES = 2 * 1024 * 1024
MAX_PACKAGES = 200
UNSUPPORTED = {"pyproject.toml", "Pipfile", "setup.py", "go.mod", "Cargo.toml", "pom.xml", "build.gradle",
               "Gemfile", "composer.json"}
PINNED = re.compile(r"([A-Za-z0-9._-]+)(?:\[[^\]]*\])?\s*==\s*([A-Za-z0-9.+!_-]+)\s*(?:;[^-]*)?(?:--hash=\S+\s*)*")
IMPORT_NAMES = {"yaml": "pyyaml", "pil": "pillow", "jwt": "pyjwt", "dotenv": "python-dotenv",
                "bs4": "beautifulsoup4", "sklearn": "scikit-learn", "cv2": "opencv-python"}


def _normal(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def query_osv(ecosystem: str, name: str, version: str) -> list:
    """Return the ids of known vulnerabilities. Raises if the answer is incomplete."""
    body = json.dumps({"package": {"name": name, "ecosystem": ecosystem}, "version": version}).encode()
    request = urllib.request.Request("https://api.osv.dev/v1/query", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=10) as response:
        reply = json.loads(response.read(MAX_BYTES))
    ids = [str(item["id"])[:80] for item in reply.get("vulns", [])]
    if not ids and reply.get("next_page_token"):
        raise ValueError("incomplete answer")
    return ids


def _read(file: Path) -> str:
    if file.stat().st_size > MAX_BYTES:
        raise ValueError("too large")
    return file.read_text(encoding="utf-8-sig")


def _requirements(name: str, text: str, packages: set, declared: set, problems: list):
    for line in text.replace("\\\n", " ").splitlines():
        line = re.sub(r"(^|\s)#.*", "", line).strip()
        if not line:
            continue
        found = re.match(r"[A-Za-z0-9._-]+", line)
        if found and not line.startswith("-"):
            declared.add(_normal(found[0]))
        pinned = PINNED.fullmatch(line)
        if pinned:
            packages.add(("PyPI", _normal(pinned[1]), pinned[2], name))
        else:
            problems.append(f"{name} has a line that is not an exact pinned version (name==1.2.3).")


def _node(project: Path, name: str, files: set, packages: set, problems: list):
    manifest = json.loads(_read(project / name))
    wanted = {}
    for key in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
        wanted.update(manifest.get(key) or {})
    if not wanted:
        return
    lock = Path(name).with_name("package-lock.json").as_posix()
    if lock not in files:
        problems.append(f"{name} has dependencies but no package-lock.json beside it.")
        return
    entries = json.loads(_read(project / lock)).get("packages") or {}
    missing = [item for item in wanted if f"node_modules/{item}" not in entries]
    if missing:
        problems.append(f"{lock} does not cover every dependency in {name}.")
    for key, entry in entries.items():
        if "node_modules/" not in key:
            continue
        if entry.get("link") or not isinstance(entry.get("version"), str):
            problems.append(f"{lock} has a dependency without a fixed version.")
            continue
        package = entry.get("name") or key.rsplit("node_modules/", 1)[1]
        packages.add(("npm", package, entry["version"], lock))


def _imports(project: Path, files: list, declared: set, problems: list):
    local = {part.removesuffix(".py") for name in files for part in Path(name).parts}
    local.add(project.name)
    unknown = set()
    for name in files:
        if not name.endswith(".py"):
            continue
        try:
            tree = ast.parse(_read(project / name))
        except (OSError, ValueError, SyntaxError, RecursionError):
            problems.append(f"{name} could not be read for imports.")
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and not node.level:
                names = [node.module or ""]
            else:
                continue
            for module in (n.split(".")[0] for n in names):
                if module and module not in sys.stdlib_module_names and module not in local \
                        and _normal(IMPORT_NAMES.get(module.lower(), module)) not in declared:
                    unknown.add(module)
    if unknown:
        problems.append("Imported but not listed in a requirements file: " + ", ".join(sorted(unknown)[:10]))


def check(project: Path, files: list, query=None):
    """Return (vulnerable, packages, problems). Any problem means the check is incomplete.

    vulnerable: {finding id: (manifest, package, version, vulnerability id)}
    query: called for each pinned package; None means no lookup was asked for.
    """
    packages, declared, problems = set(), set(), []
    for name in files:
        base = Path(name).name
        try:
            if re.fullmatch(r"requirements[\w.-]*\.txt", base):
                _requirements(name, _read(project / name), packages, declared, problems)
            elif base == "package.json":
                _node(project, name, set(files), packages, problems)
            elif base in UNSUPPORTED:
                problems.append(f"{name} is a dependency format AEGIS cannot check.")
        except (OSError, ValueError, TypeError, AttributeError, RecursionError):
            problems.append(f"{name} could not be read.")
    _imports(project, files, declared, problems)
    vulnerable = {}
    if packages and query is None:
        problems.append(f"{len(packages)} third-party package(s) were not checked for known vulnerabilities; "
                        "run with --osv.")
    elif len(packages) > MAX_PACKAGES:
        problems.append(f"More than {MAX_PACKAGES} packages; vulnerabilities were not checked.")
    elif packages:
        for ecosystem, name, version, manifest in sorted(packages):
            try:
                for advisory in query(ecosystem, name, version):
                    vulnerable[f"DEP:{ecosystem}:{name}@{version}:{advisory}"] = (manifest, name, version, advisory)
            except Exception as error:  # any failed lookup means we do not know
                problems.append(f"Vulnerability lookup failed ({type(error).__name__}).")
                break
    return vulnerable, len(packages), sorted(set(problems))


def to_finding(identifier: str, manifest: str, name: str, version: str, advisory: str, status: str) -> Finding:
    return Finding(
        id=identifier,
        category="dependencies",
        title=f"Known vulnerability in {name} {version}: {advisory}",
        severity="high",
        confidence="high",
        file_path=manifest,
        line_number=None,
        description="A dependency version has a published security advisory.",
        evidence=(f"{name} {version} is no longer listed with {advisory}" if status == "resolved"
                  else f"OSV lists {advisory} for {name} {version}. Whether this app is affected was not tested."),
        impact="Depends on the advisory; read it at https://osv.dev.",
        recommended_fix="Move to a version the advisory lists as fixed, then recheck.",
        verification_status=status,
    )
