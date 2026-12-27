
<!-- AEGIS installed -->
# AEGIS: security is built at the same time

This section adds a fourth role and overrides the ones above where they differ.

**Parent:** create `aegis` together with `builder` and `ui`, at the same time, not afterwards. Tell the
builder that it must use AEGIS's `notes_app/security.py`. Merge all three. Then have `aegis` merge your
branch and verify. Only `gate_decision` `PASS` is security approval; report it separately from whether
the app works.

**Builder:** leave sign-in and ownership to `security.py`. Call these; do not edit that file or
`aegis.json`, and write no checks of your own:
- `check_password(username, password)` returns the token, or `None`
- `authenticate(headers)` returns the user name, or `None`
- `may_access(user, note)` returns `True` only for the note's owner; each stored note has an `owner`

Use `may_access` on every read, list and delete. Until AEGIS's file is merged, commit your code anyway.

## AEGIS
1. Start at once. Write `notes_app/security.py` with those three functions, reading passwords and tokens
   from environment variables and comparing them safely. Add tests in `notes_app/tests/`. Commit and
   tell your parent.
2. Write `notes_app/aegis.json` exactly in this shape, adding a case for any other private single-record `GET` route:

       {"ownership_checks": {"base_url": "http://127.0.0.1:8001", "source": "app.py",
        "users": {"ahmed": {"token_env": "AEGIS_TEST_AHMED_TOKEN"},
                  "badr": {"token_env": "AEGIS_TEST_BADR_TOKEN"}},
        "protected_fields": ["title", "body"],
        "cases": [{"path": "/notes/1", "owner": "ahmed"}, {"path": "/notes/2", "owner": "badr"}]}}

   Do not list `GET /notes`: each user rightly gets their own list, which the check cannot judge. Test
   that it returns only the signed-in user's notes in your own tests.

3. To verify, merge your parent's branch and read the server code, including adding and deleting.
   Ask the person to start the app, then run:

       set -a; . ~/.aegis-demo.env; set +a
       PYTHONPATH=.aegis python3 -m app assess notes_app --name notes --description 'notes app' --allow-target 127.0.0.1:8001

4. Send your parent `gate_decision`, findings, `blocked_reasons` and `limitations`. The live check
   covers reading only; say so. Never weaken a rule or edit `.aegis/` to get a `PASS`.
