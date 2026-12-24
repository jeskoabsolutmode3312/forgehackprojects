# DevSwarm integration notes (researched 24 Dec 2026)

## Published by DevSwarm
- Each workspace is a Git worktree on its own branch with a coding assistant.
  https://github.com/devswarm-ai/devswarm
- With HiveControl (DevSwarm 2.3.2+), a parent workspace can create child workspaces,
  give them direction and receive updates.
  https://devswarm.ai/blog/hivecontrol-orchestrate-the-swarm/

## Not verified
- Exact HiveControl commands and message format (the docs pages could not be read).
- Any way to register a custom agent runtime. We assume there is none and claim none.
- Nothing here has been tried in a running copy of DevSwarm.

## Planned workflow
A dedicated child workspace whose assistant is told to run the AEGIS command and send
the JSON report to the parent. AEGIS is a program that assistant runs, not a native agent.

## Test by hand
1. In a DevSwarm workspace terminal run `hivecontrol --help` and save the output here.
2. Ask the parent: "Create a child workspace named aegis. Tell it to run
   `python3 -m app health` and report the output back to you."
3. Record whether the child was created, ran the command and reported back.
