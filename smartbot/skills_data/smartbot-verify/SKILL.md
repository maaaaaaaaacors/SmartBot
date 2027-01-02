---
name: smartbot-verify
description: "Reconcile multi-part agent deliveries against explicit requirements, versions, vetoes, and primary-source evidence to eliminate false greens."
---

# SmartBot Verify — Anti-False-Green Delivery Gate

Use this skill whenever reviewing subagent outputs, delegated deliverables, or multi-step changes before reporting completion.

## 1. Freeze Requirements First

Before reading the agent's delivery summary, write down the exact `request` JSON from the original prompt and latest correction:
- Stable `id`, `kind` (`plan`, `delivery`, `effect`, `veto`), `target`, `action`, `criterion`, and `expected` value for each part.
- Explicit `veto` entries for every forbidden action or untouched scope.

## 2. Run the Structural Gate

```sh
smartbot verify < payload.json
```

- **Exit 0 (`verify_sources`):** Structure, version, scope, and vetoes match. Now open **every declared primary source** and verify the live excerpt matches reality. A passing exit code never replaces reading the actual file/test output.
- **Exit 1 (`return_for_fix` / `escalate`):** Missing parts, scope creep, missing proof, value mismatch, or veto violation. Return once with exact failing locations; on the second consecutive failure (`returns_count >= 1`), escalate cleanly to the human owner.
- **Exit 2:** Fix malformed JSON input first.

## 3. Preserve Honesty

Receipts ("done!", "looks good") without primary-source evidence leave the requirement **unproven**. Always report what succeeded, what failed, and what remains unverified.
