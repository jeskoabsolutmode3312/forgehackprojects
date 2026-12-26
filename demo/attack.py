"""Show the access-control attempts one by one, against an app you approve.

python3 demo/attack.py demo/invoice_app 127.0.0.1:8001

It makes the same requests as AEGIS's check, so it shows that evidence; it is not a second opinion.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import security_authentication as authentication  # noqa: E402

LABELS = {"failed": "GOT IN ", "passed": "BLOCKED", "inconclusive": "UNCLEAR"}

if len(sys.argv) != 3:
    raise SystemExit(__doc__)
try:
    config = authentication.load_config(Path(sys.argv[1]).resolve())
except authentication.BadConfig as error:
    raise SystemExit(str(error))
if config is None or sys.argv[2] != f"127.0.0.1:{config['port']}":
    raise SystemExit("No aegis.json, or it names a different address than the one you gave.")
for check in authentication.run_checks(config):
    print(LABELS[check["result"]], check["evidence"])
