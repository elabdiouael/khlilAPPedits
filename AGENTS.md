<!-- ai-context:start — managed by scripts/generate_ai_context.py; edits inside this block are overwritten -->
# AI Agent Operating Manual

This repo ships a pre-computed, always-fresh map of itself in `.ai-context/` and a zero-dependency query CLI.
Use them instead of exploring blindly: it is faster and costs a fraction of the tokens.
(Windows: replace `python3` with `python`.)

## 1. Orient — max 2 steps
1. Read `.ai-context/00_MASTER_MAP.md` (stack, commands, conventions, entrypoints, architecture, modules, hotspots, routes, tree).
2. Run `python3 scripts/generate_ai_context.py brief "<task in a few words>"` → ranked files with exact line numbers for THIS task.

## 2. Navigate surgically
- Do NOT run `ls -R`, `find .`, `tree`, repo-wide `grep`, or open whole large files "to get a feel".
- Symbol → location: `python3 scripts/generate_ai_context.py find <Name>`
- File card without opening it: `python3 scripts/generate_ai_context.py outline <path>` (purpose, symbols + lines, imports, dependents). Then read only the needed line range.
- Feature across layers (UI → API → service → DB): `python3 scripts/generate_ai_context.py slice <word>`
- Endpoints + which frontend files call them: `python3 scripts/generate_ai_context.py routes [filter]`
- Use grep only for string literals / config values the index does not cover.

## 3. Change safely
- Before editing a `HUB` file or anything others import: `python3 scripts/generate_ai_context.py impact <path>`; keep its public API compatible or update every dependent listed.
- Copy the structure of the "pattern exemplar" for that layer (master map §1) instead of inventing a new style.
- Never edit "Protected" paths (master map §1) without asking the human first.
- Minimal, scoped diffs: no drive-by refactors, renames or reformatting of untouched code.
- Never read, print, create or commit real secrets (`.env`, keys, credentials). New env vars go into the template (e.g. `.env.example`) with a placeholder.
- No new dependency unless the task needs it; use the package manager shown in §1.

## 4. Before saying "done"
- Run the build / test / lint commands from master map §1 that cover what you touched; fix what you broke.
- If you added, moved, renamed or deleted files, run `python3 scripts/generate_ai_context.py` so the map stays true (CI also refreshes it on push).
- Commit messages: follow the convention in §1.
- Final message: files changed, how you verified, and anything you could not verify.

## 5. `.ai-context/` is generated — never edit it by hand.
<!-- ai-context:end -->

<!-- BEGIN:nextjs-agent-rules -->

## This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->

<!-- BEGIN:nextjs-agent-upgrade -->

## Next.js upgrade reminders

Upgrade reminders emitted by this project's installed Next.js CLI during `next dev` or `next build` are part of the `experimental.agentUpgrade` workflow. Follow these reminders' instructions while respecting user instructions declining upgrades.

<!-- END:nextjs-agent-upgrade -->
