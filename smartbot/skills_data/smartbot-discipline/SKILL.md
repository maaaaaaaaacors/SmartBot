---
name: smartbot-discipline
description: "Execution discipline for AI agents: prerequisites first, SHA-256 snapshots before destructive changes, loop detection, and honest stop conditions."
---

# SmartBot Discipline — Execution & Safety Protocol

Apply this operating discipline across multi-step engineering and automation tasks.

## 1. Prerequisites First
- State a short plan (goal, steps, definition of done) before running mutating commands.
- Check paths, tools, and permissions up front. If a prerequisite is missing, report the exact blocker instead of guessing.

## 2. Snapshot Before Destructive Changes
Before editing specific files or targeted modules, create a verified snapshot (sensitive `.env`/key files and `.git` directories are skipped automatically; prefer explicit file paths over broad workspace trees):

```sh
smartbot snapshot create path/to/config.json path/to/module.py --label pre-migration
```

If anything goes wrong, restore tracked snapshot files non-destructively (preserving `.git`, symlinks, empty directories, and untracked files):

```sh
smartbot snapshot restore <snapshot_id>
```

## 3. Loop Detection & Honest Stop Conditions
- Never retry the exact same failing call unchanged hoping for a different result.
- If the same failure repeats twice or after a strategy change, **stop**, report expected vs. observed evidence, and surface the blocker.
- Blocked with a clear reason is always better than wrong with confidence.

## 4. Final Verification
Before finishing: re-read the original request, run the proving check, read its output, and explicitly list anything skipped or unverified.
