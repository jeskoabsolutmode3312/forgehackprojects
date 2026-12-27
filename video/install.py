"""Add AEGIS to a project: copy the checker into .aegis/ and add its role to AGENTS.md.

    python3 video/install.py ~/noteshare-aegis
"""
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

if len(sys.argv) != 2:
    raise SystemExit(__doc__)
project = Path(sys.argv[1]).expanduser().resolve()
agents = project / "AGENTS.md"
if not agents.is_file() or not (project / ".git").exists():
    raise SystemExit("That is not a project with AGENTS.md and Git. Make one with make_project.py.")
text = agents.read_text(encoding="utf-8")
if "<!-- AEGIS installed -->" in text:
    raise SystemExit("AEGIS is already installed here.")
shutil.copytree(HERE.parent / "app", project / ".aegis" / "app",
                ignore=shutil.ignore_patterns("__pycache__"))
agents.write_text(text + (HERE / "aegis_agents.md").read_text(encoding="utf-8"), encoding="utf-8")
for command in (["add", "AGENTS.md", ".aegis"], ["commit", "-qm", "Install AEGIS", "--", "AGENTS.md", ".aegis"]):
    subprocess.run(["git", "-C", str(project), *command], check=True)
print("AEGIS installed: added .aegis/ (the checker) and the AEGIS role in AGENTS.md, and committed both.")
