"""Create a clean project for DevSwarm, with no AEGIS in it.

    python3 video/make_project.py ~/noteshare-plain
"""
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

if len(sys.argv) != 2:
    raise SystemExit(__doc__)
project = Path(sys.argv[1]).expanduser().resolve()
if project.exists() and any(project.iterdir()):
    raise SystemExit(f"{project} already has files in it. Choose a new folder.")
project.mkdir(parents=True, exist_ok=True)
shutil.copy(HERE / "base_agents.md", project / "AGENTS.md")
(project / ".gitignore").write_text(".env\n__pycache__/\n*.pyc\n.devswarm-temp/\n")
for command in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-qm", "Empty project"]):
    subprocess.run(["git", "-C", str(project), *command], check=True)
print(f"Created {project}. Open it in DevSwarm.")
