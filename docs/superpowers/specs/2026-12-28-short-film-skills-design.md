# Design: `script-writer` and `short-film` skills

Status: approved 2026-12-28. They will be run in claude.ai chat.

## Intent
The user makes short films with AI video tools. They give a general outline, maybe
with references, and want a partner that takes it from idea to finished video:
creative, proactive, honest about risk and cost, and a strict editor.

## Goals
- `script-writer`: everything except making the video, including revising and auditing
  an existing script or cut.
- `short-film`: the whole flow, using `script-writer` for writing and editing.

## Non-goals and anti-goals
- No long-form work. No video platform, API client or new code of our own.
- Failure: spends credits unasked, changes approved material, drifts in character or
  continuity, shows work with visible defects it could have caught, or assumes a tool
  that is not connected.

## Rules (both skills)
- Approved shots and ideas do not change unless the user asks.
- Each character, place and key object has one fixed description, reused in every prompt.
- Work in the language the user writes in.
- `script-writer` never generates pictures or video and never spends credits.

## `script-writer` flow
1. Take the outline and references. References are read as far as the session allows
   (images viewed; video described scene by scene when a tool such as VideoDB can);
   say plainly what could not be read.
2. Ask a couple of questions to confirm the idea: only ones whose answers change the story.
3. Brainstorm from mood and outline: at least three paths, differing in style and story,
   taking initiative to add depth. At least one is bolder and comes with a safe fallback.
   Stop for approval.
4. Short outline. It covers transitions between beats (continuity and consistency),
   whether the story is doable, what is risky or costly (especially reaching the final
   scene), and likely glitches with how to avoid them.
5. Shot table: time, what we see, sound or music, and a generation prompt per shot.
   Plus a free broad-stroke sketch per shot (simple drawing or diagram made by the
   agent) showing composition, not finish.
6. Editor pass: flag issues and how to fix each. Also usable on its own for an audit.

## `short-film` flow
1. Run `script-writer` steps 1 to 6.
2. See which video tools are connected and what each can actually do (generate, edit,
   review). If more than one, recommend a way to split the work and say why. One
   coordinator runs the job; add a separate reviewer agent for the final edit when
   subagents are available. Agree the plan and estimated cost with the user.
3. Make reference pictures and storyboard images, then clips, then the edit. Before any
   paid call, state the price and get a yes.
4. Before showing a result, inspect it (frames or scene description) for visible defects
   and default look or settings (for example watermarks, default titles, music, voices,
   captions, aspect ratio, template styling). Fix them first; a paid fix needs a yes too.
   Say what could not be checked.
5. Final edit as a demanding editor: continuity, pacing, sound, glitches. List each
   issue with a fix.
6. Keep the outline, shot table, approvals and asset links in one project file, so work
   can resume after a break.

If no tool can generate video, stop after the script and say what to connect.

## Approaches
1. Two linked skills (chosen). Writing rules live in one place; both must be installed.
2. One skill with two modes. Less to install; long, and script requests load production.
3. Two independent skills. Each stands alone; duplicated rules drift.

## Builder's choices and constraints
- `skills/script-writer/SKILL.md` and `skills/short-film/SKILL.md`. Each is uploaded to
  claude.ai as its own zip, so `short-film` refers to `script-writer` by skill name, not by
  file path, and says to stop and ask for it if it is not installed.
- `python scripts/validate.py` must pass.
- They ship with this repository's plugin, beside the Council skills. Add a README row.
- Exact wording, project file layout and question choice are left to the builder.

## Calls made after review (check these)
- One yes may cover a named batch with a credit ceiling, retries included. Ask again before
  exceeding it or when the price changes.
- Building and testing the skills spends no credits: tests stop before the first paid call,
  so production steps ship untried until the first real film.
- The project file and finished assets must not live only in temporary storage: save them to
  a connected drive, or send them to the user.
