# KGBSD-IT shared repository defaults

Organization-wide defaults for KGBSD-IT repositories. GitHub uses the files here in any repository that does not have its own:

| File | Purpose |
|---|---|
| [PULL_REQUEST_TEMPLATE.md](PULL_REQUEST_TEMPLATE.md) | Pull request description and safety checklist |
| [ISSUE_TEMPLATE/](ISSUE_TEMPLATE/) | Issue forms: work item, problem or finding, blocked on the owner. Blank issues are off. |
| [SECURITY.md](SECURITY.md) | How to report a security problem; what never goes into a repository |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How changes are made, including AI-assisted work |

Shared tooling:

| Path | Purpose |
|---|---|
| [scripts/repo_checks.py](scripts/repo_checks.py) | Required files, relative links, JSON/YAML parsing, `bash -n`, credential patterns, commit authors |
| [.github/workflows/repo-checks.yml](.github/workflows/repo-checks.yml) | Reusable workflow that runs the checks; call it as shown in [templates/caller-workflow.yml](templates/caller-workflow.yml) |
| [templates/script-header.sh](templates/script-header.sh) | Header every operational script starts with |

**This repository is public**, because GitHub only applies organization defaults from a public `.github` repository. Keep it generic: no hostnames, addresses, topology, people's details or anything else internal. Internal standards live in the organization's private documentation repository.

Run the checks locally from the root of any repository:

```sh
python3 /path/to/.github/scripts/repo_checks.py --require README.md AGENTS.md CLAUDE.md
```
