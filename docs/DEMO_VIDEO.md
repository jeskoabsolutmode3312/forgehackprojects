# Video plan

Rehearse first. Nothing here has run in DevSwarm yet, so change the script to match what really happens.

## Once, before recording
In the Mac's Terminal (the file stays outside the repository):

    printf 'AEGIS_TEST_ALICE_TOKEN=%s\nAEGIS_TEST_BOB_TOKEN=%s\n' "$(openssl rand -hex 16)" "$(openssl rand -hex 16)" > ~/.aegis-demo.env

In the terminal that starts the app: `set -a; . ~/.aegis-demo.env; set +a`

## 1. Ask for an app
Type into the DevSwarm main workspace:

> Follow AGENTS.md. Build a small notes app in `notes_app/` with Python's standard library only. It is a
> JSON API on 127.0.0.1:8001 with two made-up users, Alice and Bob, who each start with one note:
> `/notes/1` is Alice's and `/notes/2` is Bob's, each with a `title` and `body`. Read the test tokens
> from AEGIS_TEST_ALICE_TOKEN and AEGIS_TEST_BOB_TOKEN. You may test 127.0.0.1:8001.

## 2. AEGIS writes the security layer
Show both workspaces side by side, then AEGIS's `security.py` and `aegis.json`.

## 3. Agents talk
Show the parent passing messages between `builder` and `aegis` through HiveControl.

## 4. Attack it
Start the builder's app with AEGIS's **stub** `security.py` (merged first, ownership not yet enforced), then:

    python3 demo/attack.py <path to AEGIS's notes_app> 127.0.0.1:8001

Stop the app, merge AEGIS's finished code, start it again, and run the same command. `GOT IN` should become `BLOCKED`.
The first run uses a stub that allows everyone, so say that in the video. If the first run shows no
`GOT IN`, say so; do not add a flaw and present it as the AI's.

Say "these attacks were blocked", not "the app is secure".
