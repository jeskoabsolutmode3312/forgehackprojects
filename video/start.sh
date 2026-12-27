#!/bin/bash
# Run from a project folder: bash ~/forgehackprojects/video/start.sh
# Loads the demo values, stops whatever holds port 8001, resets the notes and starts the app.
[ -f notes_app/app.py ] || { echo "No notes_app/app.py here. cd into the project copy first."; exit 1; }
[ -f ~/.aegis-demo.env ] || { echo "Missing ~/.aegis-demo.env"; exit 1; }
set -a; . ~/.aegis-demo.env; set +a
old=$(lsof -ti tcp:8001 -sTCP:LISTEN 2>/dev/null)
[ -n "$old" ] && kill $old && sleep 1
rm -f notes_app/data/notes.json
exec python3 notes_app/app.py
