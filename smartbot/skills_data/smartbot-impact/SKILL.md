---
name: smartbot-impact
description: "Map cross-module symbol definitions and call-sites safely (skipping secrets and symlinks) before editing shared code or debugging regressions."
---

# SmartBot Impact — Secret-Safe Dependency Tracing

Use this skill before refactoring shared contracts, changing behavior that crosses modules, or diagnosing a regression.

## 1. Map Before Editing

Run a local, secret-safe impact scan before modifying any shared function or class:

```sh
smartbot impact ./src --symbol verify_delivery
```

- Inspect every file listed in `affected_files` and every caller in `edges`.
- Remember static scans can miss dynamic dispatch or string-based imports: treat an empty result as "no static edge found", never as proof of zero callers.

## 2. Verify After Editing

1. Re-run `smartbot impact` after the change to verify no broken or orphaned call-sites remain.
2. Run the test suite covering both the modified module and its callers.
3. Combine with `smartbot-verify` and `smartbot-lessons` when closing a regression fix.
