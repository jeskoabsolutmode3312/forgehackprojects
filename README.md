# AEGIS

A security teammate for a development orchestrator (DevSwarm first).

## What works now (milestone 2)

- A local web server (`GET /health`, `POST /assess`) and a command line
- An access-control check: it asks a running local app for data as the wrong person
- Rechecking earlier findings: `resolved`, `unresolved` or `inconclusive`
- A toy invoice app with a planted flaw

**Not yet:** AI reasoning, secret and dependency checks. Only routes listed in a project's
`aegis.json` are tested.

## Demo: find, fix, recheck

Use two terminals, both in the repository folder. On Windows use `py` instead of `python3`.

1. Terminal 1, start the toy app and leave it running:

       python3 demo/invoice_app/app.py

2. Terminal 2, assess it and save the report:

       python3 -m app assess demo/invoice_app --name invoices --description "toy invoice app" > before.json
       cat before.json

   Expect `findings_open`: Bob can read Alice's invoice, and Alice can read Bob's.

3. Fix it, as the builder. In `demo/invoice_app/app.py`, replace the `# PLANTED FLAW` line with:

       if invoice["owner"] != user:
           return 404, {"error": "not found"}

   Keep it indented like the lines around it.

4. In terminal 1, press Ctrl+C and start the app again. The old code runs until you do.

5. Terminal 2, recheck:

       python3 -m app assess demo/invoice_app --name invoices --description "toy invoice app" --previous before.json

   Expect `passed_checked_scope` with both findings `resolved`.

To reset the demo: `git checkout demo/invoice_app/app.py`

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

- `app/server.py`: web layer only (standard library; can be swapped for FastAPI later)
- `app/service.py`, `app/schemas.py`: AEGIS logic and data shapes
- `app/security_authentication.py`: the access-control check
- `demo/invoice_app/`: toy app and its `aegis.json`
