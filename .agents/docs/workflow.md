# Workflow

## Tasks

Every task is a GitHub issue, worked with the
[agent-toolkit](https://github.com/eai-org/agent-toolkit#how-to-install-the-skills) RPAC
(Refine → Plan → Act → Consolidate) skills, in order. Commands are shown in the plugin form
`/agent-toolkit:<skill>`; with a non-plugin install (`install.sh`), drop the `agent-toolkit:`
prefix:

1. `/agent-toolkit:refine-ticket <issue URL>` → requirements (it fetches the ticket itself).
2. `/agent-toolkit:harden-artifact` on the requirements.
3. `/agent-toolkit:create-implementation-plan` → plan.
4. `/agent-toolkit:harden-artifact` on the plan.
5. `/agent-toolkit:split-plan-tasks` → PR-sized tasks.
6. `/agent-toolkit:execute-plan-tasks` → one task at a time, on a branch cut from an up-to-date
   `main`.
7. `/agent-toolkit:self-review` → fix the findings, commit.
8. `/agent-toolkit:handover` → PR description; the other team member reviews the PR.

Small changes (a few lines) skip steps 1–6: make the change on a branch cut from an up-to-date
`main`, then go on from step 7. Fixes for a PR under review go on that PR's branch: step 7, then
push.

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
