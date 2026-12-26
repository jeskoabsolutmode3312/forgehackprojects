# AEGIS handoff (written Sat 26 Dec 2026, 18:10 Asia/Dubai)

For a person or coding agent with no earlier context. **Deadline: Sun 27 Dec 2026, 9 PM Dubai** (ForgeHacks).

## The project
AEGIS is an AI security teammate under a development orchestrator (DevSwarm, HiveControl, OpenCode,
model from Adaption). Two agents build in parallel: the **builder** writes features, **AEGIS writes the
security code** on its own branch and verifies the combined app with the checker in `app/`.
Older descriptions saying AEGIS never edits code are obsolete. Budget: $0.

Rules: standard library only for the core; never commit or print keys or tokens; do not invent
HiveControl commands or APIs; do not describe untested things as working; **do not merge into `main`
until a teammate has reviewed**.

## Repository state
- URL: https://github.com/jeskoabsolutmode3312/forgehackprojects (private; the old
  `ramanarajagopalc-design` URL redirects)
- Branch: `security-hardening`. Last code commit: `ea9c4132c0120d0a5bcac54a5aa9596f9d6ef68c`; this
  document is committed on top of it (`git log -1`).
- `main`: `9ba2b00`, untouched.
- Tests: `python3 -m unittest discover` ran 39 tests, all passing, on a fresh clone (Linux, Python 3.13).

## Implemented
| Feature | Files |
|---|---|
| `gate_decision` PASS / FAIL / BLOCKED, exit codes 0 / 1 / 3 (2 = bad command) | `app/service.py`, `app/schemas.py`, `app/__main__.py` |
| Test tokens from `AEGIS_TEST_*` variables only | `app/security_authentication.py`, `demo/invoice_app/aegis.json`, `.env.example` |
| Live checks only on a loopback address approved by `--allow-target` or `AEGIS_ALLOWED_TARGET` | same, `app/config.py`, `app/server.py` |
| Access checks: owner, anonymous, all other users; protected JSON fields; oversize is inconclusive; stable ids | `app/security_authentication.py` |
| Secret scan of tracked and new files, values never reported | `app/security_secrets.py`, `app/files.py` |
| Dependency check: pinned versions, undeclared Python imports, optional `--osv` lookup | `app/security_dependencies.py` |
| Optional AI explanation that cannot change findings or the gate | `app/brain.py` |
| Local server `/health`, `/assess` | `app/server.py`, `run.py` |
| Toy apps, attack script, HTML report | `demo/` |
| Roles for parent, builder, AEGIS (instructions only) | `AGENTS.md` |
| OpenCode config examples, video plan | `docs/opencode/`, `docs/DEMO_VIDEO.md` |

Tests are in `tests/`.

## Incomplete or unverified
- **DevSwarm/HiveControl:** the two-agent flow has never run. Earlier, the team only ran a simpler
  checker-only loop, typing tasks directly into child workspaces (their report). Child-to-child
  messaging is unverified, so `AGENTS.md` has the parent relay.
- **Adaption `deepseek-v4.1-flash-1017`:** never called, neither by OpenCode nor by `--ai`. An earlier
  `--ai` run by the team with `qwen3.5-397b` worked, before this branch.
- **Parallel development demo:** not rehearsed, not recorded.
- **Mac:** this branch has not run on macOS.
- **`--osv`:** tested with fake answers only.
- **Submission:** video, write-up and organizer access to the private repo are not done.

## Known limits and problems
- **Video plan flaw:** `docs/DEMO_VIDEO.md` attacks the builder's app *before* AEGIS's code is merged,
  but a builder app that imports `security.py` cannot start without it. Likely fix: AEGIS first commits a
  stub interface (real sign-in, ownership check that allows everyone), the builder merges it, and the
  video says it is a stub.
- `aegis.json` is written by an agent: missing routes are not detected. A person should read it.
- `--allow-target` is not a sandbox; an agent that runs commands can pass it itself.
- Git history is not scanned; only GET and JSON are tested; secret patterns miss things.
- Assessing the whole repo gives FAIL (planted password in `demo/secret_app`) and also lists blocked
  reasons (no root `aegis.json`; `requirements-ai.txt` is not pinned). Assess the app folder instead.
- Run `python3 -m app ...` from the repo root; the assessed app must be inside it.

## Mac setup
Needs Python 3.10 or newer (`python3 --version`; the one bundled with macOS may be older, which
breaks the dependency check) and Git access to the repo. No packages to install.

In the existing clone:

    cd forgehackprojects
    git status

If `demo/invoice_app/app.py` shows as modified from an earlier demo, run
`git checkout demo/invoice_app/app.py`. Then:

    git fetch
    git switch security-hardening
    git pull --ff-only
    python3 --version
    python3 -m unittest discover

Create test tokens once, then load them in **every** terminal used:

    printf 'AEGIS_TEST_ALICE_TOKEN=%s\nAEGIS_TEST_BOB_TOKEN=%s\n' "$(openssl rand -hex 16)" "$(openssl rand -hex 16)" > ~/.aegis-demo.env
    set -a; . ~/.aegis-demo.env; set +a

Then follow "Demo: find, fix, recheck" in `README.md`.

## OpenCode compatibility warning
Adaption's page (https://docs.adaptionlabs.ai/tools/opencode/) documents the provider package
`@opencode/ai/providers/openai-compatible/responses`. An issue reports that it fails on OpenCode 2.0.7
with "Cannot find package '@opencode/ai'" (https://github.com/anomalyco/opencode/issues/49670); the
reported workaround, `.../openai/responses`, is in `docs/opencode/opencode-v2.json`. Neither config file
has been run. The 1.x file was written from memory.

**Next test:** on the recording Mac run `opencode --version`, copy the matching file from
`docs/opencode/` (see its README), set `ADAPTION_API_KEY`, pick the model with `/models`, and ask
OpenCode to list the files in the folder. Success means the model answers and the file tool runs.

## Update, 18:38 Dubai
On Eashan's Mac (reported with screenshots): all 39 tests pass; OpenCode 2.3.0 with the v2 config reads
files using Adaption's DeepSeek model; DevSwarm created a child from `security-hardening`, and
`message-parent` / `read-messages` carried "hello" back. Asim's Mac is not needed. Tasks 1 and 2 below
are done; the real two-agent build (task 3) has not run.

## Next three tasks, in order
1. **OpenCode + Adaption smoke test** (above). Fix the config file and its README to match the result.
2. **Fix the stub-interface problem** in `AGENTS.md` and `docs/DEMO_VIDEO.md` (small text change).
3. **Rehearse the two-agent flow in DevSwarm** with the prompt in `docs/DEMO_VIDEO.md`. Correct
   `AGENTS.md` to match what really happens, then record. If it cannot be made to work in time, record the
   invoice demo and say plainly that the two-agent flow is designed but not demonstrated.
