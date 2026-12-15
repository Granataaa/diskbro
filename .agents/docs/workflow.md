# Workflow

## Tasks

Every task is a GitHub issue, worked with the agent-toolkit plugin's RPAC skills, in order:

1. `/agent-toolkit:fetch-ticket`, then `/agent-toolkit:refine-ticket` → requirements.
2. `/agent-toolkit:create-implementation-plan` → plan.
3. Execute the plan.
4. `/agent-toolkit:handover` → PR description.

Consolidate: a lesson worth keeping goes into these docs or a skill (`/agent-toolkit:self-improve`).

## Branches and commits

- Branch from `main`, named `type/description` with a conventional-commit type: `feat/login`,
  `docs/api-contract`.
- Every commit message is a conventional commit: `type: description`.

## Pull requests

- PRs merge only with a merge commit (squash and rebase are disabled), so every branch commit
  stays in `main`'s history. The merge commit takes the PR title, so the title is a conventional
  commit too.
- The other team member reviews before merge.
- A branch behind `main` is updated with a rebase, never a merge: a `Merge branch 'main' into …`
  commit is not a conventional commit and would land in `main`.
  `git fetch && git rebase origin/main && git push --force-with-lease`, or "Update with rebase" on
  GitHub.
