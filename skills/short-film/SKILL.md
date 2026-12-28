---
name: short-film
description: Use when the user wants a short film or short video actually made with AI video tools, from an outline, idea, references or script, or wants to carry on with a film in progress. Not for script-only requests; use script-writer for those.
---

# Short Film

Take a film from outline to finished cut with the user. Write in the user's language.

**Requires the `script-writer` skill.** It holds all the writing and editing rules. If it is not installed, stop: ask the user to install it, and do not improvise a substitute.

If the user only wants a script, use `script-writer` and stop there.

## Resuming

For a film already started, work from the project file and the shot table. If you do not have them, look in any connected drive, then ask for them. If there never was a project file, make one from the pictures, clips and shot list the user re-uploads, and have them confirm what is approved before making anything. Never rebuild approved shots from memory or from the user's one-line summary.

## 1. Write it

First glance at the connected tools: if none can generate video, say so now and what to connect, then carry on with the writing.

Run `script-writer` steps 1 to 6, keeping all its approval stops.

If the user already has an approved script or shot table, do not redo it: start at the first missing step, and run only the editor pass on what exists.

## 2. Plan the production

Check which video tools are connected and what each can really do: generate pictures, generate clips, edit, review. Read the tool's own description rather than assuming from its name.

- **Nothing can generate video:** deliver the script and ready-to-paste prompts, say what to connect, and stop.
- **More than one tool or model:** recommend how to split the work, and why.
- One coordinator runs the job. If subagents are available, have a separate reviewer do the final edit.

Agree the plan and the estimated total cost, including likely retries.

## 3. Make it

Reference pictures (characters, places, key objects), then storyboard pictures, then clips, then the edit.

The user sees and approves the reference pictures before storyboard pictures are made, and the storyboard before any clip is made. One yes never covers work on both sides of these stops, even under one overall budget.

**Before any paid call**, state what it makes, the price and the ceiling, then wait for a yes. Take the price from the tool, never from guesswork. If it shows none, say the price is unknown and offer one test generation, approved on that basis, to measure it from the balance. One yes may cover a named batch with a credit ceiling, retries included. Ask again before exceeding the ceiling or when the price changes. If a reply could mean more than one offer, or is a bare "ok" with several on the table, ask which; spend nothing until it is clear.

## 4. Check before showing

Inspect each result (frames, or a scene-by-scene description) for:

- visible defects, and drift from the fixed descriptions or the previous shot
- default look or settings: watermarks, default titles, music, voices or captions, wrong aspect ratio, template styling

Fix these before showing it. A paid fix needs a yes unless an agreed ceiling covers it. Say what you could not check. Approved material stays unchanged unless the user asks.

## 5. Final edit

Run the `script-writer` editor pass on the assembled cut: continuity, pacing, sound, glitches. List each **issue → fix**.

## Project file

Keep one file with: outline, fixed descriptions, shot table, approvals, credits spent against the ceiling, and asset links. Update it after each approval and each paid batch. It and the finished assets must not live only in temporary storage: save them to a connected drive, or send them to the user.
