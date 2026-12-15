# Workflow

## Tasks

Every task is a GitHub issue, worked with the agent-toolkit plugin's RPAC skills, in order:

1. `/agent-toolkit:refine-ticket <issue URL>` → requirements (it fetches the ticket itself).
2. `/agent-toolkit:harden-artifact` on the requirements.
3. `/agent-toolkit:create-implementation-plan` → plan.
4. `/agent-toolkit:harden-artifact` on the plan.
5. `/agent-toolkit:split-plan-tasks` → PR-sized tasks.
6. `/agent-toolkit:execute-plan-tasks` → one task at a time, on a branch cut from an up-to-date
   `main`.
7. `/agent-toolkit:self-review` → fix the findings, commit.
8. `/agent-toolkit:handover` → PR description; the other team member reviews the PR.

Small changes (a few lines, e.g. review fixes) skip steps 1–5.

PR review comments: `/agent-toolkit:fetch-pr-review`, then `/agent-toolkit:refine-pr-review`.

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
