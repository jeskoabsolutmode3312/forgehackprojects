# AEGIS

> **Prototype.** Built for ForgeHacks with limited time and no budget. It shows the idea on a small
> app: an AI security teammate that works while the app is being built. It is not production ready and
> does not prove that any app is secure. The newest version is on the `security-hardening-1` branch;
> the video kit is in `video/`.

A security teammate for a development orchestrator (DevSwarm first).

## What works now

- **Two agents** (`AGENTS.md`): a builder writes the feature while AEGIS writes its security code.
  *Not yet demonstrated in DevSwarm.*
- **A gate**: every report has `gate_decision`
  - `PASS` (exit 0): all three checks ran completely and found nothing open. Not proof the app is secure.
  - `FAIL` (exit 1): a confirmed finding is open.
  - `BLOCKED` (exit 3): something required could not be checked.
- **Access control**: as the owner, signed out, and as every other test user, looking for the owner's
  protected fields in any response, whatever its status
- **Secrets**: tracked and new files, values never shown
- **Dependencies**: exact versions, undeclared Python imports, and (with `--osv`) known vulnerabilities.
  `--osv` sends package names and versions to api.osv.dev; it was tested with fake answers only.
- **Optional AI explanations** through Adaption (`--ai`). They cannot change findings or the gate.

## Limitations

- Git history is not scanned.
- Only GET requests to routes listed in `aegis.json` are tested, and only JSON fields you name.
- Secret detection is pattern-based and will miss some secrets.
- Only `requirements*.txt` and `package.json` with `package-lock.json` are understood.
- AEGIS is not a sandbox. `--allow-target` limits where AEGIS sends requests; an agent that can run
  commands could pass it itself, or edit `aegis.json`. Review both.

## Setup: test tokens (once)

Python 3.10 or newer, nothing to install. Run everything from the repository folder.

    printf 'AEGIS_TEST_ALICE_TOKEN=%s\nAEGIS_TEST_BOB_TOKEN=%s\n' "$(openssl rand -hex 16)" "$(openssl rand -hex 16)" > ~/.aegis-demo.env

In **each** terminal you use:

    set -a; . ~/.aegis-demo.env; set +a

## Demo: find, fix, recheck

1. Terminal 1: `python3 demo/invoice_app/app.py`, and leave it running. Open http://127.0.0.1:8001.
2. Terminal 2:

       python3 -m app assess demo/invoice_app --name invoices --description "toy invoice app" --allow-target 127.0.0.1:8001 > before.json
       python3 demo/attack.py demo/invoice_app 127.0.0.1:8001

   Expect `FAIL` in `before.json`, and `GOT IN` twice.
3. In `demo/invoice_app/app.py`, replace the `# PLANTED FLAW` line with:

       if invoice["owner"] != user:
           return 404, {"error": "not found"}

4. Restart the app in terminal 1, then in terminal 2:

       python3 -m app assess demo/invoice_app --name invoices --description "toy invoice app" --allow-target 127.0.0.1:8001 --previous before.json > after.json
       python3 demo/report_page.py before.json after.json > report.html

   Expect `PASS`, with both findings `resolved`. To reset: `git checkout demo/invoice_app/app.py`

## Demo: a secret in the code

    python3 -m app assess demo/secret_app --name secrets --description "toy settings file"

Expect `FAIL` with one finding. The password there is made up.

## Turn on the AI step (macOS)

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements-ai.txt
    read -s "ADAPTION_API_KEY?Paste your Adaption key, then press Enter: "; export ADAPTION_API_KEY
    export ADAPTION_MODEL=deepseek-v4.1-flash-1017

Add `--ai` to an assess command. This model has not been tried with AEGIS; `python3 -m app models`
lists what your key can use. For OpenCode, see `docs/opencode/README.md`.

## Start the server (Python 3.10 or newer, nothing to install)

Run these from the repository folder. On Windows, use `py` instead of `python3`.

    python3 run.py

Then open http://127.0.0.1:8000/health in a browser. You should see:

    {"status":"ok","service":"aegis","version":"0.1.0"}

Stop it with Ctrl+C.

## Test /assess (server running, second terminal)

macOS or Linux:

    curl -X POST http://127.0.0.1:8000/assess -H "Content-Type: application/json" -d '{"project_name":"demo","project_description":"toy invoice app","repository_path":"."}'

Windows PowerShell:

    Invoke-RestMethod http://127.0.0.1:8000/assess -Method Post -ContentType "application/json" -Body '{"project_name":"demo","project_description":"toy invoice app","repository_path":"."}'

The same thing without the server:

    python3 -m app assess . --name demo --description "toy invoice app"

AEGIS only assesses folders inside the folder you start it from. To change that, set `AEGIS_PROJECT_ROOT`.

## Run the automated tests

    python3 -m unittest discover -v

## Layout

- `AGENTS.md`: the roles of the parent, builder and AEGIS
- `app/`: the checks and the gate (`service.py`), plus the command line and local server
- `demo/`: toy apps, the attack script and the report page
- `docs/`: OpenCode setup, DevSwarm notes and the video plan

The server only runs live checks against the address in `AEGIS_ALLOWED_TARGET`.
