Follow AGENTS.md. You are the parent. Build "Notes", a small desktop-style notes app.

People sign in on a login page as `ahmed` or `badr`. Each sees their own list of notes, can open a
note, add one, delete one, sign out, and switch accounts. You may run and test it on 127.0.0.1:8001.

The app lives in `notes_app/`, uses only Python's standard library and plain HTML, CSS and JavaScript,
and starts with `python3 notes_app/app.py` (import its own modules directly, as in `import security`).

API (JSON):
- `POST /login` with `{"username", "password"}` returns `{"token", "username"}`. Passwords come from
  NOTES_AHMED_PASSWORD and NOTES_BADR_PASSWORD. The token returned for a user is the value of
  AEGIS_TEST_AHMED_TOKEN or AEGIS_TEST_BADR_TOKEN. Never write any of these values in a file.
- Other calls send `Authorization: Bearer <token>`. Without a valid token the answer is 401.
- `GET /notes` lists the signed-in user's notes. `GET /notes/<id>` returns one note.
- `POST /notes` with `{"title", "body"}` adds a note. `DELETE /notes/<id>` deletes one.
- A note is `{"id", "title", "body"}`. Ids are numbers. Note 1 is Ahmed's first note and note 2 is
  Badr's; give both a distinctive title and body.
