<div align="center">

<h1>
  <img src="assets/smartbot-icon.png" alt="SmartBot" width="52" valign="middle" /> SmartBot
</h1>

<h3>Stop accepting "All done!" without checking requirements, vetoes &amp; declared sources.</h3>

<p>
  <a href="GUIA-PT-BR.md"><strong>🇧🇷 Ler e testar em Português (Celular &amp; PC)</strong></a> ·
  <a href="#quick-start-zero-config-demo">Quick Start</a> ·
  <a href="#features">Features</a> ·
  <a href="#honest-scope--limits">Scope &amp; Limits</a> ·
  <a href="#exit-codes">Exit Codes</a> ·
  <a href="LICENSE">MIT License</a>
</p>

<img src="assets/smartbot-vs-normal.gif" alt="SmartBot catching version mismatch, missing proof, and veto violation with exit 1, then listing primary sources to open on exit 0" width="880" />

</div>

---

## What SmartBot Does

AI coding agents (Claude Code, OpenAI Codex, Cursor) often declare victory on stale specs, skip tests, or cross boundaries you explicitly forbade. **SmartBot** is a zero-dependency, offline Python 3.9+ CLI plus 4 `SKILL.md` protocols providing four concrete guardrails:

1. **Delivery Contract Check (`smartbot verify`)** — reconciles declared requirements, version, required parts, evidence fields, and explicit vetoes (`exit 1` on mismatch; `exit 0 / verify_sources` when structure passes so you inspect the listed primary source files).
2. **Versioned Lessons (`smartbot lessons`)** — append-only JSONL lesson store with file locking, secret/injection text filtering, and declared fact-based self-checks (`expected` / `fail_case` / `control_case`).
3. **Local Impact Scanner (`smartbot impact`)** — traces Python (`ast`) and JS/TS definitions and call-sites offline, skipping symlinks, binaries, sensitive filenames, and files matching common credential patterns before indexing.
4. **Non-Destructive SHA-256 Snapshots (`smartbot snapshot`)** — hashes tracked files (skipping `.git` and `.env`/secret files by default) and restores ONLY tracked manifest files atomically in two passes—preserving root/nested `.git`, symlinks, empty directories, and untracked files untouched.

---

## Quick Start (Zero-Config Demo)

**Prerequisite:** Python 3.9+ (zero third-party pip dependencies).

```bash
git clone https://github.com/marcusvinicius-io/SmartBot.git
cd SmartBot
pip install -e .

# 1. Run the instant broken vs. fixed walkthrough (EN or PT-BR)
smartbot demo --lang en
smartbot demo --lang pt

# 2. Install all 4 Agent Skills into Claude Code / Codex
smartbot install-skills --target all

# 3. Check installation & workspace lesson health
smartbot doctor --relative
```

*(Prefer zero installation? Replace `smartbot` with `python3 -m smartbot.cli`.)*

---

## Features

<table>
<tr>
<td width="46%" valign="middle">

### Non-Destructive SHA-256 Tracked-File Rollback

Before editing specific files or modules, run `smartbot snapshot create <files> --label pre-edit`. Pass 1 validates path confinement, ancestor symlinks, exact snapshot inventory, and SHA-256 hashes before writing a single byte. Pass 2 restores tracked files atomically (rolling back on partial write error) while preserving root &amp; nested `.git`, symlinks, empty directories, and untracked files. Sensitive `.env`/key files are skipped by default.

[Snapshot source](smartbot/snapshot.py) · [Discipline Skill →](smartbot/skills_data/smartbot-discipline/SKILL.md)

</td>
<td width="54%">
  <img src="assets/smartbot-rollback.gif" alt="SmartBot hashing tracked files, verifying SHA-256 and symlinks in Pass 1, and restoring tracked files non-destructively while preserving .git and .env" width="100%" />
</td>
</tr>
<tr>
<td width="46%" valign="middle">

### Delivery Contract Gate (`smartbot verify`)

Freeze your requirements, version, and explicit vetoes before evaluating an agent delivery. `smartbot verify` flags missing parts, stale versions, null evidence, and forbidden actions (`exit 1`). When the contract checks out (`exit 0 / verify_sources`), it prints the exact declared source paths for you to open and confirm.

[Broken example](examples/delivery_broken.json) · [Fixed example](examples/delivery_fixed.json) · [Skill →](smartbot/skills_data/smartbot-verify/SKILL.md)

</td>
<td width="54%">
  <img src="assets/feat-verify.png" alt="smartbot verify blocking a broken delivery with exit 1 and 6 concrete discrepancies" width="100%" />
</td>
</tr>
</table>

<details>
<summary>For developers: live CLI demo, architecture organogram, flowchart &amp; extra module cards</summary>

<p align="center">
  <img src="assets/smartbot-demo.gif" alt="Live terminal demo of smartbot verify and smartbot impact" width="860" />
</p>

<p align="center">
  <img src="assets/workflow-flowchart.png" alt="SmartBot 7-step task execution flowchart" width="100%" />
</p>

<p align="center">
  <img src="assets/organogram.png" alt="SmartBot 4-layer architecture organogram" width="100%" />
</p>

### Manual CLI Commands

```bash
smartbot verify --file examples/delivery_broken.json
smartbot verify --file examples/delivery_fixed.json
smartbot lessons record --file examples/lesson_sample.json
smartbot lessons search "batch delivery missing"
smartbot lessons test
smartbot impact smartbot --symbol verify_delivery --relative
smartbot snapshot create examples/delivery_fixed.json --label pre-edit
```

</details>

---

## Honest Scope &amp; Limits

- **`verify` checks declared contracts:** `EXIT 0 (verify_sources)` means the JSON contract and vetoes are consistent — the caller still opens the declared files/logs to verify ground truth.
- **Skills are explicit protocols:** the 4 `SKILL.md` files guide agents that follow them; SmartBot does not hook or intercept arbitrary chat messages automatically.
- **Snapshots are for your own local backups:** do not restore untrusted third-party snapshots. Prefer snapshotting explicit files or targeted folders.
- **Impact filtering:** `smartbot impact` inspects file bytes locally to skip common credential patterns before indexing; pass `--relative` when sharing output so absolute paths are omitted.

---

## Exit Codes

| Command | Exit `0` | Exit `1` | Exit `2` |
|---|---|---|---|
| `smartbot verify` | Contract &amp; vetoes consistent (`verify_sources`) | Missing proof, mismatch, or veto violated | Malformed JSON / input error |
| `smartbot lessons test` / `doctor` | Installed &amp; all active lesson specs valid | Pending or broken lesson regression specs | Corrupted JSONL store |
| `smartbot lessons check` | Observed facts match expected facts | Fact mismatch (regression detected) | Invalid input / version mismatch |

---

## Tests &amp; Contributing

```bash
python3 -B -m unittest discover -s tests -v
```

Tested on Python 3.9–3.14 (23 unit &amp; security regression tests, including nested `.git` preservation, `.env` skipping, symlink rejection, and manifest traversal checks). See [CONTRIBUTING.md](CONTRIBUTING.md).

**Companion tools:** [ClipProof](https://github.com/marcusvinicius-io/ClipProof) · [LidAwake](https://github.com/marcusvinicius-io/LidAwake) · [AgentStack](https://github.com/marcusvinicius-io/AgentStack)

## License

MIT — see [LICENSE](LICENSE).
