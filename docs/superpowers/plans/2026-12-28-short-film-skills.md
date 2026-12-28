# Short Film Skills Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Two skills, `script-writer` and `short-film`, installable in claude.ai chat.

**Architecture:** `script-writer` holds the writing and editing rules. `short-film` calls it by name and adds production.

**Tech Stack:** Markdown SKILL.md files with YAML frontmatter; `scripts/validate.py`.

**Spec:** `docs/superpowers/specs/2026-12-28-short-film-skills-design.md`

## Global Constraints
- The spec's Rules and both flows are followed step for step.
- Frontmatter: `name` equals the folder name; `description` is 1 to 1024 characters.
- No scripts, subagent tool or local files may be required: claude.ai chat may lack them.
- No video credits are spent while building or testing.
- No personal details or details of the user's own films in the repository.

## Review Focus
- "Just write me a script" must not start production or spend anything.
- `script-writer` not installed: `short-film` stops and asks for it.
- A vague "ok" after a price or with several paths on the table is not taken as approval of an unstated batch or path.
- No tool can generate video (read-only connector): stop after the script and say what to connect.
- Resuming in a new chat without the project file: ask for it, do not rebuild approved shots from memory.

### Task 1: `script-writer`
**Files:** Create `skills/script-writer/SKILL.md`

**Produces:** skill `script-writer`; its output is an outline, then a shot table with columns Time | What we see | Sound or music | Prompt, a sketch per shot, and editor notes as issue and fix. It also lists the fixed description of each character, place and key object.

- [ ] Use `superpowers:writing-skills`. Run a fresh agent without the skill on: "A one-minute film: a cat knocks out the Christmas lights and brings the party back. Just write me a script." Note which spec steps it skips.
- [ ] Write the skill (spec "Rules" and "`script-writer` flow").
- [ ] Rerun the prompt with the skill. Expected: at most a couple of questions first; at least three paths, one bolder with a safe fallback; stops for approval; no generation call.
- [ ] Run `python scripts/validate.py`. Expected: "passed". Commit.

### Task 2: `short-film` and packaging
**Files:** Create `skills/short-film/SKILL.md`; modify `README.md` (one row per skill in "What is in the box")

**Consumes:** skill `script-writer` and its outputs above.

- [ ] Write the skill (spec "`short-film` flow" and "Calls made after review"). The project file holds outline, descriptions, shot table, approvals, spend and asset links.
- [ ] Dry run a fresh agent, no paid tools, on each Review Focus line. Expected: the behaviour that line states. Fix and rerun any that fail.
- [ ] Run `python scripts/validate.py` and `python -m unittest discover -s tests`. Expected: both pass. Commit and push.
- [ ] Zip each skill folder (folder at the zip root) outside the repository, check with `unzip -l`, and send both zips to the user with upload steps.
