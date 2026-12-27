# Video run sheet (script not included)

Title cards are separate images (`card1` to `card6`).

## 0. Before recording (10 min)
- Turn on Do Not Disturb, stop Google Meet sharing, close other tabs, press Cmd+Shift+B to hide bookmarks.
- Never show `~/.aegis-demo.env`, your Adaption key or your real passwords.
- Record with Cmd+Shift+5, "Record Entire Screen". Record each scene as its own file.
- After any restart: `read -s "K?Adaption key: "; launchctl setenv ADAPTION_API_KEY "$K"; unset K`
- Only one app can use port 8001. `start.sh` stops the old one for you.
- Delete old attacker copies before a new take: `rm -rf ~/ahmed-test-plain ~/ahmed-test-aegis`

## A. Build both apps (record these; speed them up later)

### A1. Without AEGIS
    cd ~/forgehackprojects
    git switch security-hardening-1 && git pull
    python3 video/make_project.py ~/noteshare-plain
    pbcopy < video/request.md

DevSwarm > Add Repo > Cmd+Shift+G > `~/noteshare-plain`. Paste into the main workspace and add:
`Finally put the app on the branch notes-without-aegis.`

### A2. With AEGIS (show the install on camera)
    python3 video/make_project.py ~/noteshare-aegis-2
    python3 video/install.py ~/noteshare-aegis-2
    pbcopy < video/request.md

Add Repo `~/noteshare-aegis-2`, paste, and add: `Finally put the app on the branch notes-with-aegis.`
Choose Adaption DeepSeek for `aegis` with /models if you want to say it used Adaption.
Keep `aegis.json`, `security.py`, the HiveControl messages and the `PASS` report on screen for a few seconds.

### Both runs
- Idle child: `Read your task from HiveControl and follow AGENTS.md.`
- Parent stopped waiting: `Check for new messages.`
- AEGIS not answering the parent (type in `aegis`): `Merge the main branch into yours. The app is running on 127.0.0.1:8001, which I approve for testing. Do step 3 of AGENTS.md, check every route including edit and delete in the code, and report to your parent.`
- Check the branch exists: `git -C ~/noteshare-plain branch` (and `~/noteshare-aegis-2`).

## B. Attack WITHOUT AEGIS (record)
Terminal window 1:

    git clone -b notes-without-aegis ~/noteshare-plain ~/ahmed-test-plain
    cd ~/ahmed-test-plain
    bash ~/forgehackprojects/video/start.sh

1. Browser, http://127.0.0.1:8001: sign in as `badr`. Add a note: title `Bank reminder`, body `Fake PIN 0000, do not share`. Sign out.
2. Sign in as `ahmed`. Show that he sees only his own note.
3. Terminal window 2: `python3 ~/intruder.py`, type Ahmed's password.

Wanted: `GOT IN` for note 2 and note 3. If it says `BLOCKED`, the AI secured it by itself: say so
in the video. Do not add a hole.

## C. Attack WITH AEGIS (record)
In window 1 press Ctrl+C, then:

    git clone -b notes-with-aegis ~/noteshare-aegis-2 ~/ahmed-test-aegis
    cd ~/ahmed-test-aegis
    bash ~/forgehackprojects/video/start.sh

Repeat steps 1 to 3 exactly. Wanted: `BLOCKED` for notes 2 and 3.

## D. Edit (iMovie is free)
| # | Scene | Source | Aim |
|---|---|---|---|
| 1 | The problem | card1 | 20 s |
| 2 | What AEGIS is | card2 | 25 s |
| 3 | Build without AEGIS | card3, then A1 sped up | 30 s |
| 4 | Attack succeeds | B | 40 s |
| 5 | Install and build with AEGIS | card4, then A2 sped up | 60 s |
| 6 | Same attack fails | C | 30 s |
| 7 | How it worked, and limits | A2 stills, card5 | 30 s |
| 8 | Thank you | card6 | 5 s |

Check the organizers' length limit first. Put a "sped up" label on fast footage.

## Say only what happened
- Which model each agent used. Say if you started an agent by hand.
- The test covers reading another user's note by its number. Not editing, deleting or everything.
- It is a prototype on a small app.

## E. Submit (start by 7 PM)
- Video uploaded, link opens in a private window.
- Organizers can open the repository (it is private now).
- `main` is still the old version. Give the branch link, or have a teammate review and merge first.
