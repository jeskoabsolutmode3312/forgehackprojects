"""Access-control check: ask a running local app for data as the wrong person.

The project describes what to test in aegis.json. That file is untrusted input, so it
can only point at this computer, and nothing from the project is executed.
"""
import http.client
import json
import re
from pathlib import Path

from app.schemas import Finding

CONFIG_NAME = "aegis.json"
MAX_BYTES = 64 * 1024
MAX_CASES = 20
DENIED = {401, 403, 404}


class BadConfig(ValueError):
    pass


def load_config(project: Path):
    """Return the ownership_checks settings, or None if the project has none."""
    file = project / CONFIG_NAME
    if not file.exists():
        return None
    try:
        if not file.resolve().is_relative_to(project) or file.stat().st_size > MAX_BYTES:
            raise BadConfig("aegis.json is too large or points outside the project")
        config = json.loads(file.read_text(encoding="utf-8"))["ownership_checks"]
        url = re.fullmatch(r"http://127\.0\.0\.1:([0-9]{1,5})", config["base_url"])
        if not url or not 0 < int(url[1]) < 65536:
            raise BadConfig("base_url must look like http://127.0.0.1:8001")
        users, cases = config["users"], config["cases"]
        if not 0 < len(cases) <= MAX_CASES:
            raise BadConfig(f"cases must list 1 to {MAX_CASES} entries")
        for case in cases:
            if not re.fullmatch(r"/[!-~]{0,200}", case["path"]):
                raise BadConfig("each path must start with / and contain no spaces")
            if case["owner"] == case["other"]:
                raise BadConfig("owner and other must be different users")
            for name in (case["owner"], case["other"]):
                if not re.fullmatch(r"[!-~]{1,200}", users[name]):
                    raise BadConfig("tokens must be plain text without spaces")
        return {
            "port": int(url[1]),
            "source": str(config.get("source", CONFIG_NAME))[:200],
            "users": users,
            "cases": cases,
        }
    except BadConfig:
        raise
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        raise BadConfig("aegis.json could not be read; see demo/invoice_app/aegis.json") from None


def _get(port: int, path: str, token=None):
    # Always connects to this computer, never follows redirects, ignores proxies.
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        connection.request("GET", path, headers={"Authorization": f"Bearer {token}"} if token else {})
        response = connection.getresponse()
        return response.status, response.read(MAX_BYTES)
    finally:
        connection.close()


def run_checks(config: dict) -> list:
    """One result per check: {id, result: passed|failed|inconclusive, ...}."""
    results = []
    for case in config["cases"]:
        path, owner, other = case["path"], case["owner"], case["other"]
        port, users = config["port"], config["users"]
        try:
            owner_status, owner_body = _get(port, path, users[owner])
            attempts = {
                "anonymous": _get(port, path),
                "ownership": _get(port, path, users[other]),
            }
        except (OSError, http.client.HTTPException):
            owner_status, owner_body, attempts = None, b"", {"anonymous": None, "ownership": None}
        for kind, attempt in attempts.items():
            who = "a signed-out visitor" if kind == "anonymous" else other
            if attempt is None:
                result, evidence = "inconclusive", f"could not reach the app on port {port}"
            elif owner_status != 200:
                # Without a working owner request, a refusal proves nothing.
                result, evidence = "inconclusive", f"{owner} (the owner) got {owner_status}, expected 200"
            else:
                status, body = attempt
                evidence = f"GET {path} as {who} returned {status}"
                if status in DENIED:
                    result = "passed"
                elif status == 200 and body == owner_body:
                    result = "failed"
                    evidence += f" with the same content {owner} receives"
                else:
                    result = "inconclusive"
            results.append({
                "id": f"AUTH-{kind}:{path}", "kind": kind, "path": path, "owner": owner,
                "result": result, "evidence": evidence,
            })
    return results


def to_finding(check: dict, source: str, status: str) -> Finding:
    anonymous = check["kind"] == "anonymous"
    return Finding(
        id=check["id"],
        category="authentication",
        title=(f"{check['path']} can be read without signing in" if anonymous
               else f"Another user can read {check['owner']}'s data at {check['path']}"),
        severity="high",
        confidence="high" if status != "inconclusive" else "low",
        file_path=source,
        line_number=None,
        description="Signed-out access to protected data." if anonymous
        else "The app checks who you are, but not whether the record is yours.",
        evidence=check["evidence"],
        impact="Private records can be read by people who should not see them.",
        recommended_fix="Require a valid sign-in on this route." if anonymous
        else "Before returning the record, check that its owner is the signed-in user; otherwise return 403 or 404.",
        verification_status=status,
    )
