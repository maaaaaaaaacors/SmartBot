<div align="center">

<h1>
  <img src="assets/smartbot-icon.png" alt="SmartBot" width="60" valign="middle" /> SmartBot
</h1>

<p>
  <a href="https://github.com/maaaaaaaaacors/SmartBot/stargazers"><img src="https://img.shields.io/github/stars/maaaaaaaaacors/SmartBot?style=flat-square&color=10b981&label=stars" alt="GitHub stars"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-10b981?style=flat-square" alt="MIT License"></a>
  <img src="https://img.shields.io/badge/python-3.9%2B-3b82f6?style=flat-square" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/dependencies-0-22d3ee?style=flat-square" alt="Zero Dependencies">
  <img src="https://img.shields.io/badge/works_with-Claude_Code_%7C_Codex_%7C_Cursor-8b5cf6?style=flat-square" alt="Claude Code, Codex, Cursor">
</p>

<h2>Stop trusting "All done!" from AI bots.</h2>

<p>
  <strong>Open source. Zero dependencies. 100% offline.</strong><br/>
  SmartBot gives Claude Code, OpenAI Codex, Cursor, and custom bot fleets four explicit CLI guardrails and four bundled <code>SKILL.md</code> protocols—so agents must verify proof, pass past-mistake regression tests, trace impact without reading secrets, and save a SHA-256 rollback point before risky edits.
</p>

<table>
<tr>
<td align="center" width="25%"><h3>0 deps</h3>stock Python 3.9+<br><sub>No API keys, no cloud, no vector DB</sub></td>
<td align="center" width="25%"><h3>4 Skills</h3>installed in 1 command<br><sub>Claude Code · Codex · <code>.agents/skills</code></sub></td>
<td align="center" width="25%"><h3>Exit 0 / 1 / 2</h3>deterministic gates<br><sub>Built for agents, orchestrators &amp; CI</sub></td>
<td align="center" width="25%"><h3>2-pass SHA-256</h3>verified rollback<br><sub>Protects <code>.git</code> &amp; blocks symlinks</sub></td>
</tr>
</table>

<p>
  <strong><a href="#install-in-30-seconds">Install</a> · <a href="#the-problem-in-one-conversation">The Problem</a> · <a href="#features">Features</a> · <a href="#how-it-works">How It Works</a> · <a href="#exit-codes">Exit Codes</a> · <a href="#security--privacy">Security</a></strong>
</p>

<br/>

<img src="assets/smartbot-hero.png" alt="SmartBot 3D verification gate, shield, snapshot hourglass, and dependency nodes" width="900" />

</div>

---

## The Problem in One Conversation

Everyone gives AI coding agents better prompts. Almost nobody puts **deterministic verification** in front of them. Here is what happens on the exact same task:

<table>
<tr>
<th width="50%">Ordinary AI bot · "All done!" (0 proof)</th>
<th width="50%">SmartBot-equipped agent · Verified (exit 0)</th>
</tr>
<tr>
<td valign="top">

**You:** *"Update pricing, run unit tests, and **DO NOT** deploy to prod."*

**Bot:**
> All done! Everything is updated and working smoothly.

**What actually happened:**
- Worked against an outdated `v1` spec instead of `v2`
- Skipped proving the unit tests passed (`evidence: null`)
- Ignored your `DO NOT deploy` veto and touched `prod-cluster`
- Repeated a bug you already fixed yesterday
- Overwrote files with no clean rollback

</td>
<td valign="top">

**You:** *"Update pricing, run unit tests, and **DO NOT** deploy to prod."*

**SmartBot workflow:**
1. **`smartbot lessons search`** pulls yesterday's rule + regression test
2. **`smartbot impact`** maps callers while skipping `.env` &amp; API keys
3. **`smartbot snapshot create`** hashes clean files (preserving `.git`)
4. **`smartbot verify`** blocks any fake "done" reply (`exit 1`) until every part has primary-source evidence and zero vetoes are broken
5. You get **verified logs + 1-command rollback**

</td>
</tr>
</table>

**Same model. Same subscription. Proof instead of vibes.**

---

## Features

<table>
<tr>
<td width="46%" valign="middle">

### Catch Fake "Done!" Replies

Freeze your requirements, version, and explicit **vetoes** before reading what a bot claims it did. `smartbot verify` reconciles the contract and exits `1` on missing proof, scope creep, stale versions, or forbidden actions—returning once for fixes and escalating cleanly on a second consecutive failure.

[See broken example](examples/delivery_broken.json) · [See fixed example](examples/delivery_fixed.json) · [Skill →](smartbot/skills_data/smartbot-verify/SKILL.md)

</td>
<td width="54%">
  <img src="assets/feat-verify.png" alt="smartbot verify blocking a false green with exit code 1 and listing 6 exact discrepancies" width="100%" />
</td>
</tr>
<tr>
<td width="46%" valign="middle">

### Memory That Tests Itself

Plain `MEMORY.md` files grow noisy and bots still repeat solved mistakes. `smartbot lessons` stores versioned, append-only JSONL lessons—rejecting secrets and prompt injection before disk—and **forces an executable regression test** (`expected`, `fail_case`, `control_case`) on every severe or recurring failure.

[See sample lesson](examples/lesson_sample.json) · [Skill →](smartbot/skills_data/smartbot-lessons/SKILL.md)

</td>
<td width="54%">
  <img src="assets/feat-lessons.png" alt="smartbot lessons recording a versioned lesson and running regression checks across sessions" width="100%" />
</td>
</tr>
<tr>
<td width="46%" valign="middle">

### X-Ray Code Impact, Zero Leaked Secrets

Before editing a shared function, `smartbot impact` traces symbol definitions and call-sites across Python (via `ast`), JS/TS (scope-aware scanner), and Go (lexical scanner for named functions, methods, and call-sites). Go results are syntactic candidates, not type-checked call graphs. It runs 100% offline with zero LLM calls and automatically skips symlinks, binaries, `.env`, sensitive filenames, and quoted/unquoted credential patterns.

[Scanner source](smartbot/impact.py) · [Skill →](smartbot/skills_data/smartbot-impact/SKILL.md)

</td>
<td width="54%">
  <img src="assets/feat-impact.png" alt="smartbot impact mapping verify_delivery definition and caller while skipping secret files" width="100%" />
</td>
</tr>
<tr>
<td width="46%" valign="middle">

### One-Command SHA-256 Rollback

Before any risky refactor or bulk update, save a timestamped snapshot. On restore, SmartBot runs a **two-pass check**—validating the exact file inventory, every SHA-256 hash, and non-symlink destinations *before* writing a single byte—while leaving `.git` history completely untouched.

[Snapshot source](smartbot/snapshot.py) · [Discipline Skill →](smartbot/skills_data/smartbot-discipline/SKILL.md)

</td>
<td width="54%">
  <img src="assets/feat-snapshot.png" alt="smartbot snapshot creating a SHA-256 manifest, verifying in two passes, and restoring without touching git" width="100%" />
</td>
</tr>
<tr>
<td width="46%" valign="middle">

### Plug Into Claude Code &amp; Codex in 10 Seconds

One command copies all four correlated `SKILL.md` protocols directly into `~/.claude/skills/`, `~/.codex/skills/`, or `~/.agents/skills/`. No config hunting, no manual zip downloads, and safe by default (never overwrites unless you pass `--overwrite`).

[Installer source](smartbot/installer.py) · [Install guide →](#install-in-30-seconds)

</td>
<td width="54%">
  <img src="assets/feat-skills.png" alt="smartbot install-skills installing all 4 SmartBot SKILL.md files into Claude Code and Codex" width="100%" />
</td>
</tr>
</table>

---

## Install in 30 Seconds

### 1. Clone and install (includes runnable `examples/`)

```bash
git clone https://github.com/maaaaaaaaacors/SmartBot.git
cd SmartBot
pip install -e .
smartbot doctor
```

*(Want zero installation? Replace `smartbot` with `python3 -m smartbot.cli` in any command below.)*

### 2. Install the 4 Agent Skills

```bash
smartbot install-skills --target claude   # ~/.claude/skills/
smartbot install-skills --target codex    # ~/.codex/skills/
smartbot install-skills --target all      # Claude Code + Codex + ~/.agents/skills/
```

### 3. Run all four guardrails right now

```bash
# 1. Catch a fake "Done!" delivery (exit 1 -> return_for_fix; set returns_count=1 for escalate)
smartbot verify --file examples/delivery_broken.json

# 2. Verify a clean delivery (exit 0 -> verify_sources; inspect declared primary sources next)
smartbot verify --file examples/delivery_fixed.json

# 3. Record a lesson with a regression test, search it, and run self-tests
smartbot lessons record --file examples/lesson_sample.json
smartbot lessons search "batch delivery missing"
smartbot lessons test

# 4. Run a secret-safe impact trace across your codebase
smartbot impact smartbot --symbol verify_delivery

# 5. Create a SHA-256 verified snapshot before editing (and roll back anytime)
smartbot snapshot create examples/delivery_fixed.json --label pre-edit
smartbot snapshot list
```

---

## How It Works

### Step-by-Step Lifecycle

Every non-trivial task passes through seven deterministic checkpoints—from freezing the contract to inspecting primary sources and converting verified failures into regression tests:

<p align="center">
  <img src="assets/workflow-flowchart.png" alt="SmartBot 7-step task execution flowchart with Exit 0 and Exit 1 branches" width="100%" />
</p>

### Architecture &amp; Organogram

<p align="center">
  <img src="assets/organogram.png" alt="SmartBot 4-layer architecture organogram" width="100%" />
</p>

<details>
<summary>View interactive Mermaid diagrams (GitHub light/dark friendly)</summary>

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
    S6 -- "Exit 1 (returns_count >= 1): escalate" --> STOP["Honest Stop & Escalate"]
```

</details>

---

## Exit Codes

Every gate returns predictable exit codes for subagent orchestrators, shell scripts, and CI pipelines:

| Command | Exit `0` | Exit `1` | Exit `2` |
|---|---|---|---|
| `smartbot verify` | Structure &amp; vetoes valid (`verify_sources`) | False green / missing proof / veto violated (`return_for_fix` or `escalate`) | Malformed JSON input |
| `smartbot lessons test` | All active regression tests valid &amp; none pending | Pending or broken regression tests | Corrupted store |
| `smartbot lessons check` | Observed delivery facts match expected facts | Fact mismatch (regression detected) | Invalid input / version mismatch |

---

## Security &amp; Privacy

- **100% offline, zero telemetry:** no network requests, no LLM calls, no third-party runtime dependencies.
- **Secret &amp; prompt-injection guard (`lessons.py`):** blocks API key patterns (`sk-`, `ghp_`), private key headers, passwords, `.env`, and instruction-override text across descriptions, topic/incident IDs, and facts.
- **Secret-safe scanner (`impact.py`):** skips symlinks, binaries, sensitive filenames, and quoted or unquoted credential patterns.
- **Two-pass SHA-256 restore (`snapshot.py`):** checks exact file inventory, every file hash, and non-symlink destinations before modifying a single file—and never touches `.git`.

---

## Tests &amp; Contributing

```bash
python3 -B -m unittest discover -s tests -v
```

Tested on Python 3.9–3.14 (21 unit &amp; regression tests). Want to contribute? Check our open [`good first issue`](https://github.com/maaaaaaaaacors/SmartBot/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22) tickets and [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT — see [LICENSE](LICENSE).
