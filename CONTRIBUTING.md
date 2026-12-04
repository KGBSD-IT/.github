# Contributing

1. **Branch and pull request.** All changes go through a pull request; nothing is pushed straight to `main`. One branch per task.
2. **Describe validation honestly.** State what was checked and the actual result. A check that was skipped is a limitation, not a pass.
3. **Live changes need approval first.** Changes to running systems, and anything destructive, are approved by the owner before they happen and are described in the pull request.
4. **Checks.** Repositories run the shared checks in [scripts/repo_checks.py](scripts/repo_checks.py) on every pull request. Run them locally before pushing.
5. **Scripts** start from [templates/script-header.sh](templates/script-header.sh).

## AI-assisted work

AI agents work under the organization's agent operating model:

- Agents commit under the account owner's identity and add an `Agent: <name>` trailer to every commit.
- Agents open pull requests and do not merge them unless the owner explicitly says to.
- When the next step needs the owner (an approval, credentials, physical access or a judgement call), the agent prepares everything around it and opens a **Blocked** issue with the exact steps.
- Each repository's `AGENTS.md` and `CLAUDE.md` give its local rules.
