# AEGIS

A security teammate for a development orchestrator (DevSwarm first).

## What works now (milestone 1)

- A local web server with `GET /health` and `POST /assess`
- A command line with the same assessment
- Request validation, a body size limit, and a limit on which folders can be assessed

**No security checks and no AI yet.** Every report says `not_assessed`.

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
