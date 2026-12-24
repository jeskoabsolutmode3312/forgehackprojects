# DevSwarm integration notes (researched 24 Dec 2026)

## Published by DevSwarm
- Each workspace is a Git worktree on its own branch with a coding assistant.
  https://github.com/devswarm-ai/devswarm
- With HiveControl (DevSwarm 2.3.2+), a parent workspace can create child workspaces,
  give them direction and receive updates.
  https://devswarm.ai/blog/hivecontrol-orchestrate-the-swarm/

## Tried by the team (24 Dec 2026)
- A parent workspace created a child workspace `aegis-test` through HiveControl.
- Commands seen in the parent's terminal:
  `hivecontrol workspace message-child <name> '<task>'` and
  `hivecontrol workspace monitor -t 120`.
- Right after creation the child showed "Agent: not started".
- The team then reported the health-check test came back OK.
  Save a screenshot of the parent's final message as evidence.

## Not verified
- Any way to register a custom agent runtime. We assume there is none and claim none.

## Workflow
A dedicated child workspace whose assistant runs the AEGIS command and sends the JSON
report to the parent. AEGIS is a program that assistant runs, not a native agent.
