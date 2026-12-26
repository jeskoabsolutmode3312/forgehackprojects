"""Command line: python -m app serve | health | assess"""
import argparse
import json
import sys
from dataclasses import asdict

from app import __version__, brain
from app.config import load_settings
from app.schemas import AssessmentRequest, InvalidRequest
from app.service import PathNotAllowed, assess


EXIT = {"PASS": 0, "FAIL": 1, "BLOCKED": 3}  # 2 means the command itself was wrong


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve", help="start the local web server")
    commands.add_parser("health", help="check that AEGIS can run")
    run = commands.add_parser("assess", help="assess a project folder")
    run.add_argument("path")
    run.add_argument("--name", required=True)
    run.add_argument("--description", required=True)
    run.add_argument("--previous", help="an earlier report (JSON) whose findings to recheck")
    run.add_argument("--ai", action="store_true", help="explain findings with Adaption (uses credits)")
    run.add_argument("--allow-target", help="approve live checks against this address, e.g. 127.0.0.1:8001")
    run.add_argument("--osv", action="store_true", help="look up known vulnerabilities at api.osv.dev")
    commands.add_parser("models", help="list Adaption's hosted models")
    args = parser.parse_args(argv)

    settings = load_settings()
    if args.command == "health":
        print(f"aegis {__version__}: ok")
        return 0
    if args.command == "models":
        try:
            print("\n".join(brain.hosted_models(brain.make_client())) or "no models returned")
        except brain.BrainError as error:
            print(f"error: {error}", file=sys.stderr)
            return 1
        return 0
    if args.command == "serve":
        from app.server import make_server

        try:
            server = make_server(settings)
        except OSError as error:
            print(f"error: cannot use port {settings.port}: {error}", file=sys.stderr)
            return 1
        print(f"AEGIS running at http://{settings.host}:{settings.port}/health  (Ctrl+C to stop)")
        print(f"It may only assess folders inside {settings.project_root}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return 0
    previous = []
    if args.previous:
        try:
            with open(args.previous, encoding="utf-8-sig") as file:
                previous = [finding["id"] for finding in json.load(file)["findings"]
                            if finding["verification_status"] != "resolved"]
        except (OSError, ValueError, KeyError, TypeError):
            print(f"error: {args.previous} is not a saved AEGIS report", file=sys.stderr)
            return 2
    try:
        request = AssessmentRequest.from_dict({
            "project_name": args.name, "project_description": args.description,
            "repository_path": args.path, "previous_finding_ids": previous, "use_ai": args.ai,
            "use_osv": args.osv,
        })
        report = assess(request, settings.project_root,
                        allowed_target=args.allow_target or settings.allowed_target)
    except (InvalidRequest, PathNotAllowed) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps(asdict(report), indent=2))
    return EXIT[report.gate_decision]


if __name__ == "__main__":
    sys.exit(main())
