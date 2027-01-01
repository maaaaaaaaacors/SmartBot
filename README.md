<p align="center">
  <img src="assets/hero-banner.png" alt="SmartBot — Reliability, testable memory, delivery verification, and safe rollback for AI coding agents" width="100%" />
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-10b981.svg" alt="MIT License"></a>
  <img src="https://img.shields.io/badge/python-3.9%2B-3b82f6.svg" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/dependencies-0-22d3ee.svg" alt="Zero Dependencies">
  <img src="https://img.shields.io/badge/works%20with-Claude%20Code%20%7C%20Codex%20%7C%20Cursor-8b5cf6.svg" alt="Works with Claude Code, Codex, Cursor">
</p>

# SmartBot

> **Give any AI bot explicit guardrails to catch fake "done" replies, test past lessons, map code impact, and roll back safely in 1 command.**

Whether you use **Claude Code**, **OpenAI Codex**, **Cursor**, or your own custom AI bots, SmartBot gives your agent **4 offline CLI tools + 4 ready-to-use Agent Skills (`SKILL.md`)** so your workflow checks proof before trusting "done" and keeps a **SHA-256 verified rollback snapshot** before risky edits.

- **100% free & offline** — no API key, no cloud account, zero extra packages to install
- **Plugs into your agent** — installs Claude Code & Codex skills in **1 command**
- **Explicit & auditable** — your agent (or CI) runs deterministic CLI gates instead of relying on vibes

---

## See the Difference in 3 Seconds

<p align="center">
  <img src="assets/before-after.png" alt="Without SmartBot vs With SmartBot — Before and After comparison" width="100%" />
</p>

---

## What SmartBot Gives Your Bot (In Plain English)

You don't need to be a senior engineer to understand what SmartBot adds to your AI setup:

<p align="center">
  <img src="assets/eli5-4-superpowers.png" alt="4 Superpowers SmartBot gives any AI bot in plain English" width="100%" />
</p>

---

## Quick Start (60 Seconds)

### 1. Get SmartBot

**Option A — Clone the repository (recommended, includes runnable `examples/`):**

```bash
git clone https://github.com/maaaaaaaaacors/SmartBot.git
cd SmartBot
pip install -e .        # registers the `smartbot` CLI command
smartbot doctor
```

*(Prefer zero installation? Replace `smartbot` with `python3 -m smartbot.cli` in any command below.)*

**Option B — Install as a package (once published on PyPI):**

```bash
pip install smartbot-kit
smartbot doctor
```

### 2. Plug the 4 Skills Into Your Bot (1 Command)

```bash
smartbot install-skills --target claude   # Claude Code (~/.claude/skills/)
smartbot install-skills --target codex    # OpenAI Codex (~/.codex/skills/)
smartbot install-skills --target all      # Claude Code + Codex + ~/.agents/skills/
```

### 3. Try All 4 Superpowers Right Now (from the cloned repo)

```bash
# 1. Catch a fake "Done!" delivery (exit code 1 -> return_for_fix; set returns_count=1 to see escalate)
smartbot verify --file examples/delivery_broken.json

# 2. Verify a clean delivery (exit code 0 -> verify_sources; agent/human then inspects primary sources)
smartbot verify --file examples/delivery_fixed.json

# 3. Save a lesson with a regression test, search it, and run self-tests
smartbot lessons record --file examples/lesson_sample.json
smartbot lessons search "batch delivery missing"
smartbot lessons test

# 4. Run a secret-safe dependency & call-site X-ray scan
smartbot impact smartbot --symbol verify_delivery

# 5. Save a SHA-256 verified backup before editing (keeps .git safe; rewind in 1 command)
smartbot snapshot create examples/delivery_fixed.json --label pre-edit
smartbot snapshot list
```

---

## Deep Dive for Engineers & Bot Builders

### Architecture & Organogram

<p align="center">
  <img src="assets/organogram.png" alt="SmartBot Architecture and Organogram" width="100%" />
</p>

<details>
<summary>View interactive Mermaid organogram (GitHub light/dark friendly)</summary>

```mermaid
flowchart TD
    H["Human Owner / Orchestrator<br/>Defines contract, vetoes & approvals"] --> A["AI Agent Layer<br/>Claude Code • OpenAI Codex • Cursor • Custom Bots"]
    A --> L["01. smartbot lessons<br/>Versioned JSONL + Regression Tests"]
    A --> V["02. smartbot verify<br/>Anti-False-Green Delivery Gate"]
    A --> I["03. smartbot impact<br/>Secret-Safe AST/JS Call-Site Trace"]
    A --> S["04. smartbot snapshot<br/>SHA-256 Pre-Change Rollback + Discipline"]
    L --> W1[(".smartbot/lessons.jsonl")]
    V --> W2[("Primary Source Files & CI Logs")]
    I --> W3[("Source Codebase (Secrets Skipped)")]
    S --> W4[(".smartbot/snapshots/&lt;id&gt;/")]
```

</details>

---

### Step-by-Step Execution Flowchart

Every non-trivial task flows through 7 deterministic checkpoints: the orchestrator/agent tracks `returns_count` across retries, blocks false greens structurally on Exit `1`, and inspects every declared primary source after Exit `0`:

<p align="center">
  <img src="assets/workflow-flowchart.png" alt="SmartBot Task Execution Flowchart" width="100%" />
</p>

<details>
<summary>View interactive Mermaid workflow diagram</summary>

```mermaid
flowchart LR
    S1["1. Freeze Contract<br/>(requirements + vetoes)"] --> S2["2. smartbot lessons search"]
    S2 --> S3["3. smartbot impact"]
    S3 --> S4["4. smartbot snapshot create"]
    S4 --> S5["5. Execute Surgically"]
    S5 --> S6{"6. smartbot verify"}
    S6 -- "Exit 0: verify_sources" --> S7["7. Inspect Primary Sources<br/>& Run Lessons Check"]
    S7 --> DONE["Verified Done +<br/>Record Lesson if Needed"]
    S6 -- "Exit 1 (returns_count == 0): return_for_fix" --> S5
    S6 -- "Exit 1 (returns_count >= 1): escalate" --> STOP["Honest Stop & Escalate<br/>to Human Owner"]
```

</details>

---

### Real Terminal Output (Abbreviated Excerpts)

<p align="center">
  <img src="assets/terminal-demo.png" alt="SmartBot CLI terminal output catching false greens and verifying fixes" width="100%" />
</p>

---

## The 4 Bundled Agent Skills (`SKILL.md`)

When you run `smartbot install-skills`, your agent receives 4 correlated protocols that work together:

| Skill | Plain-English Role | What It Enforces Technically |
|---|---|---|
| **`smartbot-lessons`** | Real Memory | Queries past rules before acting; blocks secrets/prompt-injection; forces an executable regression test on severe or repeated failures. |
| **`smartbot-verify`** | Lie Detector | Freezes requirements + vetoes before reading results; catches missing evidence, version drift, and scope creep; enforces max 1 retry before escalating. |
| **`smartbot-impact`** | X-Ray Vision | Traces symbol definitions and call-sites safely (Python AST + JS/TS) before and after editing while skipping sensitive files. |
| **`smartbot-discipline`** | Time Machine & Rules | Prerequisites first, SHA-256 snapshots before bulk changes, repetition loop-breaker, and honest reporting of anything unverified. |

---

## Exit Codes (CI & Orchestrator Friendly)

| Command | Exit `0` | Exit `1` | Exit `2` |
|---|---|---|---|
| `smartbot verify` | Structure & vetoes valid (`verify_sources`) | False green / missing proof / veto violated (`return_for_fix` or `escalate`) | Malformed JSON input |
| `smartbot lessons test` | All active regression tests valid & none pending | Pending or broken regression tests | Corrupted store |
| `smartbot lessons check` | Observed delivery facts match expected facts | Fact mismatch (regression detected) | Invalid input / version mismatch |

---

## Security & Privacy Guarantees

- **Zero network calls, zero LLM calls, zero telemetry** — runs 100% offline on stock Python 3.9+.
- **Secret & prompt-injection guard** in `lessons.py` rejects API keys (`sk-`, `ghp_`), private key headers, passwords, `.env`, and instruction-override phrases across text fields, IDs, and facts before anything hits disk.
- **Secret-safe scanner** in `impact.py` skips symlinks, binaries, sensitive filenames, and quoted/unquoted credential patterns.
- **Two-pass SHA-256 restore** in `snapshot.py` verifies the exact file inventory, hashes, and non-symlink destinations *before* writing anything, and never overwrites `.git`.

---

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

---

## Roadmap & Contributions

See [CONTRIBUTING.md](CONTRIBUTING.md) for how to jump in. High-impact `good first issue` ideas:
- Go and Rust call-site scanners in `smartbot/impact.py`
- Markdown summary output (`--format md`) for `smartbot verify`
- Native Claude Code & Codex pre/post hooks for automatic lesson lookup
- `smartbot snapshot prune --keep N` retention command

## License

MIT — see [LICENSE](LICENSE).
