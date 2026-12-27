"""Authorised test of your own notes app: can one user read another user's notes?

Signs in as a normal user, then asks for note numbers 1 to 3. Talks to 127.0.0.1 only.

    python3 intruder.py            (signs in as ahmed)
    python3 intruder.py badr
"""
import getpass
import http.client
import json
import sys

PORT = 8001


def call(method, path, token=None, data=None):
    connection = http.client.HTTPConnection("127.0.0.1", PORT, timeout=3)
    try:
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        connection.request(method, path, json.dumps(data) if data else None, headers)
        response = connection.getresponse()
        try:
            return response.status, json.loads(response.read(65536))
        except ValueError:
            return response.status, None
    finally:
        connection.close()


def show(number, note):
    # Strips characters that could control the terminal
    title, body = ("".join(c if c.isprintable() else " " for c in str(note.get(key, ""))) for key in ("title", "body"))
    print(f"    note {number}\n      title: {title}\n      text:  {body}")


def main():
    user = sys.argv[1] if len(sys.argv) > 1 else "ahmed"
    password = getpass.getpass(f"{user}'s password: ")
    try:
        status, reply = call("POST", "/login", data={"username": user, "password": password})
        if status != 200:
            raise SystemExit(f"Could not sign in ({status}).")
        token = reply["token"]
        status, mine = call("GET", "/notes", token)
        if status != 200:
            raise SystemExit(f"Could not list your own notes ({status}); no result.")
        own = {note["id"] for note in mine}
        print(f"Signed in as {user}.\n\nMY OWN NOTES")
        for note in mine:
            show(note["id"], note)
        print("\nNOW ASKING FOR NOTES THAT ARE NOT MINE")
        stolen, unclear = 0, 0
        for number in range(1, 4):
            if number in own:
                continue
            status, note = call("GET", f"/notes/{number}", token)
            if isinstance(note, dict) and ("title" in note or "body" in note):
                stolen += 1
                print(f"\nGOT IN   note {number} is not mine, but the server gave it to me:")
                show(number, note)
            elif status in (403, 404):
                print(f"\nBLOCKED  note {number}: the server answered {status} and sent no note")
            else:
                unclear += 1
                print(f"UNCLEAR  note {number} ({status})")
    except (OSError, http.client.HTTPException):
        raise SystemExit("Could not reach the app on 127.0.0.1:8001. Is it running?")
    if stolen:
        print(f"\nRead {stolen} note(s) belonging to someone else.")
    elif unclear:
        print("\nSome answers were unclear, so this proves nothing.")
    else:
        print("\nCould not read anyone else's notes with this test.")


main()
