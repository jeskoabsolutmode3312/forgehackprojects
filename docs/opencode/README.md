# OpenCode with Adaption (not yet tested by the team)

1. Run `opencode --version`.
2. Copy the matching file to `~/.config/opencode/opencode.json`: `opencode-v2.json` for 2.x,
   `opencode-v1.json` for 1.x. If you already have that file, merge the entries instead.
3. Set `ADAPTION_API_KEY` in the environment DevSwarm starts from. Never put the key in the file.
4. In OpenCode, run `/models`, choose the Adaption model, and ask it to list the files here. If it can
   list them, tool calls work.

Sources: Adaption's page (https://docs.adaptionlabs.ai/tools/opencode/) lists the base URL and model.
It documents a package name that fails on OpenCode 2.0.7
(https://github.com/anomalyco/opencode/issues/49670); the 2.x file uses the reported workaround.
The 1.x file follows OpenCode's older format and was not checked against current documentation.
