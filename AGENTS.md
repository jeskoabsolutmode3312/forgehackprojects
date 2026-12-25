# Security: bring in AEGIS

These steps are for the main workspace. If you were told you are AEGIS or the builder, follow that task only.

After a feature is built and committed, and before calling it done:

1. Use HiveControl to create a child workspace named `aegis` (reuse it if it exists). Tell it:
   "You are AEGIS, the security teammate. Do not edit code. Merge the builder's branch for testing only.
   Run `python3 -m app assess <folder> --name <name> --description '<description>'`, saving the report.
   If the folder has an aegis.json, start the app first and stop it afterwards. Send the full report to
   your parent."
2. If the report says `findings_open`, have the builder fix only those findings and commit.
3. Have AEGIS merge that commit, restart the app and run the same command with `--previous <saved report>`.
4. The feature is done only when no finding is `not_verified` or `unresolved`. Tell the person what
   `areas_not_assessed` and `limitations` say.

If a child workspace does not respond or shows that no assistant is running, stop and tell the person.
Never say a check ran unless you received its report. Never paste API keys into a task.
