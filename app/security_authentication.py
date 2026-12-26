"""Access-control check: ask a running local app for data as the wrong person.

The project describes what to test in aegis.json. That file is untrusted input, so it can
only name this computer and AEGIS_TEST_* variables, and nothing is sent unless the person
running AEGIS has approved that address. Nothing from the project is executed.
"""
import hashlib
import http.client
import json
import os
import re
from pathlib import Path

from app.schemas import Finding

CONFIG_NAME = "aegis.json"
MAX_BYTES = 64 * 1024
MAX_CASES = 20
MAX_USERS = 5
DENIED = {401, 403, 404}
NAME = r"[A-Za-z0-9_-]{1,40}"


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
        if not 1 < len(config["users"]) <= MAX_USERS:
            raise BadConfig(f"users must list 2 to {MAX_USERS} test users")
        tokens = {}
        for name, entry in config["users"].items():
            if not re.fullmatch(NAME, name) or name == "anonymous":
                raise BadConfig("user names must be short words, and not 'anonymous'")
            variable = entry.get("token_env") if isinstance(entry, dict) and set(entry) == {"token_env"} else None
            if not isinstance(variable, str) or not re.fullmatch(r"AEGIS_TEST_[A-Z0-9_]{1,60}", variable):
                raise BadConfig('each user must be {"token_env": "AEGIS_TEST_..."}; tokens do not go in the file')
            token = os.environ.get(variable, "")
            if not re.fullmatch(r"[!-~]{8,200}", token):
                raise BadConfig(f"set the environment variable {variable} to a test token (8 characters or more)")
            tokens[name] = token
        if len(set(tokens.values())) != len(tokens):
            raise BadConfig("each test user needs a different token")
        if not 0 < len(config["cases"]) <= MAX_CASES:
            raise BadConfig(f"cases must list 1 to {MAX_CASES} entries")
        cases = []
        for case in config["cases"]:
            if not re.fullmatch(r"/[!-~]{0,200}", case["path"]):
                raise BadConfig("each path must start with / and contain no spaces")
            if case["owner"] not in tokens:
                raise BadConfig("each owner must be one of the users")
            fields = case.get("protected_fields", config.get("protected_fields"))
            if not (isinstance(fields, list) and 0 < len(fields) <= 20
                    and all(isinstance(f, str) and re.fullmatch(NAME, f) for f in fields)):
                raise BadConfig("protected_fields must name the JSON fields that only the owner may see")
            cases.append({"path": case["path"], "owner": case["owner"], "fields": sorted(set(fields))})
        return {"port": int(url[1]), "source": str(config.get("source", CONFIG_NAME))[:200],
                "tokens": tokens, "cases": cases}
    except BadConfig:
        raise
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        raise BadConfig("aegis.json could not be read; see demo/invoice_app/aegis.json") from None


def _get(port: int, path: str, token=None):
    """Return (status, body, complete). Loopback only, no redirects, no proxies."""
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        connection.request("GET", path, headers={"Authorization": f"Bearer {token}"} if token else {})
        response = connection.getresponse()
        body = response.read(MAX_BYTES + 1)
        plain = response.getheader("Content-Encoding", "identity") == "identity"
        return response.status, body[:MAX_BYTES], plain and len(body) <= MAX_BYTES
    finally:
        connection.close()


def _scalars(value, key=None):
    """Every (field name, value) pair at any depth of a JSON document."""
    if isinstance(value, dict):
        for name, item in value.items():
            yield from _scalars(item, name)
    elif isinstance(value, list):
        for item in value:
            yield from _scalars(item, key)
    elif value is not None and not isinstance(value, bool):
        yield key, value


def _parse(body: bytes):
    try:
        return list(_scalars(json.loads(body)))
    except (ValueError, RecursionError):
        return None


def _protected(body: bytes, fields: list):
    """The owner's protected values, or None unless every named field is there."""
    pairs = _parse(body) or []
    found = {(key, value) for key, value in pairs if key in fields and str(value)}
    return found if {key for key, _ in found} == set(fields) else None


def _discloses(body: bytes, secrets: set) -> bool:
    """Is any protected value in this response, whatever its shape or status?"""
    pairs = _parse(body) or []
    if secrets & set(pairs):
        return True
    text = body.decode("utf-8", "replace") + "\n" + "\n".join(str(value) for _, value in pairs)
    return any(len(str(value)) >= 3 and re.search(rf"(?<!\w){re.escape(str(value))}(?!\w)", text)
               for _, value in secrets)


def check_id(path: str, owner: str, who: str, fields: list) -> str:
    """Names the exact assertion, so a changed rule cannot inherit an old result."""
    kind = "anonymous" if who == "anonymous" else "ownership"
    policy = json.dumps(["GET", path, owner, who, kind, fields])
    return f"AUTH:GET:{path}:{owner}>{who}:{kind}:{hashlib.sha256(policy.encode()).hexdigest()[:12]}"


def run_checks(config: dict) -> list:
    """One result per check: {id, result: passed|failed|inconclusive, ...}."""
    results, port, tokens = {}, config["port"], config["tokens"]
    for case in config["cases"]:
        path, owner, fields = case["path"], case["owner"], case["fields"]
        try:
            status, body, complete = _get(port, path, tokens[owner])
            problem = secrets = None
            if status != 200 or not complete:
                problem = f"{owner} (the owner) got {status}{'' if complete else ', incomplete'}, expected 200"
            else:
                secrets = _protected(body, fields)
                if secrets is None:
                    problem = f"{owner}'s response does not contain the protected fields {', '.join(fields)}"
        except (OSError, http.client.HTTPException):
            problem, secrets = f"could not reach the app on port {port}", None
        for who in ["anonymous", *(name for name in tokens if name != owner)]:
            label = "a signed-out visitor" if who == "anonymous" else who
            result, evidence = "inconclusive", problem
            if not problem:
                try:
                    status, body, complete = _get(port, path, tokens.get(who))
                    evidence = f"GET {path} as {label} returned {status}"
                    if _discloses(body, secrets):
                        result, evidence = "failed", evidence + f" and disclosed {owner}'s protected data"
                    elif not complete:
                        evidence += ", but the response was too large or encoded to check"
                    elif status in DENIED:
                        result = "passed"
                except (OSError, http.client.HTTPException):
                    evidence = f"the request as {label} did not complete"
            identifier = check_id(path, owner, who, fields)
            results[identifier] = {"id": identifier, "kind": "anonymous" if who == "anonymous" else "ownership",
                                   "path": path, "owner": owner, "who": who, "result": result, "evidence": evidence}
    return list(results.values())


def to_finding(check: dict, source: str, status: str) -> Finding:
    anonymous = check["kind"] == "anonymous"
    return Finding(
        id=check["id"],
        category="authentication",
        title=(f"{check['path']} can be read without signing in" if anonymous
               else f"{check['who']} can read {check['owner']}'s data at {check['path']}"),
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
