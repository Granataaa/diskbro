# Agent setup

How this repo is set up for coding agents, and how to hook yours in.

Skill commands use the agent-toolkit plugin form; see [Workflow](workflow.md#tasks) for how to
install it and the prefix-free form.

## Layout

- `AGENTS.md` — the entry file every agent loads: commands, hard rules, and links to the docs
  below. Keep it lean; anything not needed in every session goes in a linked doc.
- `.agents/docs/` — agent-facing docs, each linked from `AGENTS.md` with a "read when…" hook.
  Add a doc only when it has content; link it the same way (plain markdown link, never an
  `@path` import, which would load it in every session).
- `.agents/skills/<name>/` — shared skills, one folder each, linked from `.claude/skills/` (see
  below).
- `.agents/plans/` — task planning files, gitignored.

## Adding a skill

Put it in `.agents/skills/<name>/`, then link it for Claude Code and commit both:

```sh
mkdir -p .claude/skills && ln -s ../../.agents/skills/<name> .claude/skills/<name>
```

A Claude-only skill can live directly in `.claude/skills/<name>/`.

## Pointing to code to copy

When a doc or skill says to copy existing code, say in which cases that code works, and check it
against the next tasks that will follow that doc or skill.

## Hooking up an agent

- **Claude Code** (v2.1.277+) reads `AGENTS.md` itself. A `CLAUDE.md`, `.claude/CLAUDE.md` or
  `CLAUDE.local.md` in the repo or a parent folder makes it read that file *instead*: start yours
  with the line `@AGENTS.md`, or set **Project instructions** to `claude-md-and-agents-md`.
  `CLAUDE.local.md` is gitignored, so this hazard is invisible to the rest of the team.
- **Any other agent**: point it at `AGENTS.md` through its own entry file (an include if it
  supports one, else a copy kept in sync), or run `/agent-toolkit:agentify-project` to wire it,
  and record the recipe here.

## Windows

Skill links are symlinks: enable Developer Mode and clone with `git clone -c core.symlinks=true`,
or they check out as plain text files.

## Checking a new doc's hook

After adding or moving a doc, give a fresh session a task that needs it and check it opens the
doc. If it doesn't, sharpen the "read when…" hook (`/agent-toolkit:self-improve`).
