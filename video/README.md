# Video kit: the same app, without and with AEGIS

## Once
    python3 video/make_project.py ~/noteshare-aegis
    python3 video/install.py ~/noteshare-aegis
    python3 video/make_project.py ~/noteshare-plain

For the video, run `install.py` on camera. Choose two demo passwords (8+ characters, not real ones) and
replace the last two words:

    printf 'AEGIS_TEST_AHMED_TOKEN=%s\nAEGIS_TEST_BADR_TOKEN=%s\nNOTES_AHMED_PASSWORD=%s\nNOTES_BADR_PASSWORD=%s\n' "$(openssl rand -hex 16)" "$(openssl rand -hex 16)" AHMED-PASSWORD BADR-PASSWORD > ~/.aegis-demo.env

## Each run
Open the project folder in DevSwarm and paste all of `video/request.md` into the main workspace, ending
with "Finally put the app on the branch `notes-with-aegis`" (or `notes-without-aegis`). Use the same
request both times. If a child sits idle, tell it "Read your task from HiveControl and follow AGENTS.md".

Start the app (one at a time, both use port 8001), in the project's folder on that branch:

    set -a; . ~/.aegis-demo.env; set +a
    python3 notes_app/app.py

## The attacker (your teammate, with permission)
    git clone -b notes-without-aegis ~/noteshare-plain ~/ahmed-test-plain

Start the app from that copy, then in another terminal:

    python3 ~/forgehackprojects/video/intruder.py

Repeat with `notes-with-aegis` from `~/noteshare-aegis`.

## Keep it true
- Rehearse the attack before recording. If the app built without AEGIS blocks it, say so; do not add a
  hole and present it as the AI's.
- Label sped-up footage, and treat both runs the same.
- Say which model each agent used, and do not call an agent automatic if you started it by hand.
- AEGIS's live check and the attack cover reading single notes by number, not the list, adding or
  deleting. Do not claim more.
