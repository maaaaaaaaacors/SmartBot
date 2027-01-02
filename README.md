<div align="center">

<br />

<img src="assets/smartbot-icon.png" alt="SmartBot Icon" width="92" />

<h1>SmartBot</h1>

<h3>Trust your AI. Verify every delivery.</h3>

<p>
  Stop accepting <em>"All done!"</em> without checking requirements, versions, vetoes &amp; declared sources.<br />
  Offline Python 3.9+ CLI + 4 bundled <code>SKILL.md</code> protocols for <strong>Claude Code</strong>, <strong>Codex</strong> &amp; <strong>Cursor</strong>.
</p>

<p>
  <a href="#quick-start">
    <img src="https://img.shields.io/badge/Quick_Start-Zero_Dependencies-10b981?style=for-the-badge&logo=python&logoColor=white" alt="Quick Start Zero Dependencies" />
  </a>
  &nbsp;
  <a href="#see-it-in-action">
    <img src="https://img.shields.io/badge/Watch_Walkthrough-Verify_&_Rollback-6366f1?style=for-the-badge" alt="Watch Walkthrough" />
  </a>
  &nbsp;
  <a href="GUIA-PT-BR.md">
    <img src="https://img.shields.io/badge/Português-Guia_BR-1f2937?style=for-the-badge" alt="Guia em Português" />
  </a>
</p>

<p>
  <sub>Python 3.9+ &nbsp;·&nbsp; Zero Pip Dependencies &nbsp;·&nbsp; 100% Offline &nbsp;·&nbsp; 24 Unit &amp; Security Tests &nbsp;·&nbsp; MIT License</sub>
</p>

<br />

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/hero-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="assets/hero-light.png">
  <img src="assets/hero-light.png" alt="SmartBot offline AI delivery gate and SHA-256 snapshot rollback in Light and Dark themes" width="100%" />
</picture>

</div>

<br />

---

<div align="center">

<h2 id="see-it-in-action">Catch skipped proof and violated vetoes before you ship.</h2>

<p>
  When an AI agent edits the wrong version, skips evidence, or touches a forbidden path,<br />
  <code>smartbot verify</code> blocks the delivery with <code>EXIT 1</code> — and <code>smartbot snapshot</code> keeps your files safe.
</p>

<br />

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/smartbot-live-dark.gif">
  <source media="(prefers-color-scheme: light)" srcset="assets/smartbot-live-light.gif">
  <img src="assets/smartbot-live-light.gif" alt="Walkthrough of SmartBot catching a broken delivery with exit 1, protecting .git and .env via SHA-256 snapshot, scanning AST impact, and listing primary sources on exit 0" width="900" />
</picture>

<p>
  <sub>Illustrative walkthrough based on the bundled <code>smartbot demo</code> (<code>examples/delivery_broken.json</code> &amp; <code>examples/delivery_fixed.json</code>).</sub>
</p>

</div>

<br />

---

<div align="center">

<h2>Four guardrails. Zero external dependencies.</h2>

</div>

<br />

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>✅ Delivery Contract Gate (<code>verify</code>)</h3>
      <p>Reconciles declared requirements, version, required parts, evidence fields, and explicit vetoes. Blocks mismatches with <code>EXIT 1</code> and lists the exact declared source files to open on <code>EXIT 0 (verify_sources)</code>.</p>
    </td>
    <td width="50%" valign="top">
      <h3>🛡️ Non-Destructive SHA-256 Rollback (<code>snapshot</code>)</h3>
      <p>Hashes tracked files (skipping <code>.git</code> and <code>.env</code>/secret files by default). Validates path confinement, symlinks &amp; hashes in Pass 1, then restores ONLY tracked manifest files atomically in Pass 2 — preserving root &amp; nested <code>.git</code> untouched.</p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>🧠 Versioned Lessons (<code>lessons</code>)</h3>
      <p>Append-only JSONL memory store with file locking, secret/injection text filtering, and declared fact-based self-checks (<code>expected</code> / <code>fail_case</code> / <code>control_case</code>) to prevent repeat mistakes.</p>
    </td>
    <td width="50%" valign="top">
      <h3>🔎 Local Impact Scanner (<code>impact</code>)</h3>
      <p>Traces Python (<code>ast</code>) and JS/TS definitions and call-sites completely offline, skipping symlinks, binaries, sensitive filenames, and files matching common credential patterns before indexing.</p>
    </td>
  </tr>
</table>

<br />

---

<div align="center">

<h2 id="features">Built for everyday reliability across Claude Code, Codex &amp; Cursor.</h2>

<br />

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/modes-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="assets/modes-light.png">
  <img src="assets/modes-light.png" alt="SmartBot delivery gate, SHA-256 rollback, and lessons plus impact scanner in Light and Dark themes" width="100%" />
</picture>

</div>

<br />

---

<div align="center">

<h2 id="quick-start">Quick Start (Zero-Config Demo)</h2>

<p><strong>Prerequisite:</strong> Python 3.9+ (zero third-party pip dependencies).</p>

</div>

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

<br />

---

<h2 id="honest-scope--limits">Honest Scope &amp; Limits</h2>

> [!NOTE]
> - **`verify` checks declared contracts:** `EXIT 0 (verify_sources)` means the JSON contract and vetoes are consistent — the caller still opens the declared files/logs to verify ground truth.
> - **Skills are explicit protocols:** the 4 `SKILL.md` files guide agents that follow them; SmartBot does not hook or intercept arbitrary chat messages automatically.
> - **Snapshots are for your own local backups:** do not restore untrusted third-party snapshots. Prefer snapshotting explicit files or targeted folders.
> - **Impact filtering:** `smartbot impact` inspects file bytes locally to skip common credential patterns before indexing; pass `--relative` when sharing output so absolute paths are omitted.

<br />

---

<details>
<summary><strong>For Developers — Exit Codes, CLI Reference, Diagrams &amp; Tests</strong></summary>

<br />

### Exit Codes

| Command | Exit `0` | Exit `1` | Exit `2` |
|---|---|---|---|
| `smartbot verify` | Contract &amp; vetoes consistent (`verify_sources`) | Missing proof, mismatch, or veto violated | Malformed JSON / input error |
| `smartbot lessons test` / `doctor` | Installed &amp; all active lesson specs valid | Pending or broken lesson regression specs | Corrupted JSONL store |
| `smartbot lessons check` | Observed facts match expected facts | Fact mismatch (regression detected) | Invalid input / version mismatch |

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

### Live Terminal Demo &amp; Architecture Diagrams

<p align="center">
  <img src="assets/smartbot-demo.gif" alt="Live terminal demo of smartbot verify and smartbot impact" width="860" />
</p>

<p align="center">
  <img src="assets/workflow-flowchart.png" alt="SmartBot 7-step task execution flowchart" width="100%" />
</p>

<p align="center">
  <img src="assets/organogram.png" alt="SmartBot 4-layer architecture organogram" width="100%" />
</p>

### Running Tests Locally

```bash
python3 -B -m unittest discover -s tests -v
```

Tested on Python 3.9–3.14 (24 unit &amp; security regression tests, including nested `.git` preservation, `.env` skipping, symlink rejection, and manifest traversal checks). See [CONTRIBUTING.md](CONTRIBUTING.md).

</details>

<br />

---

<div align="center">
  <p><strong>MIT License</strong> — see <a href="LICENSE">LICENSE</a></p>
  <p><sub>More free open-source tools by <a href="https://github.com/marcusvinicius-io">marcusvinicius-io</a>: <a href="https://github.com/marcusvinicius-io/LidAwake">LidAwake</a> &nbsp;·&nbsp; <a href="https://github.com/marcusvinicius-io/ClipProof">ClipProof</a> &nbsp;·&nbsp; <a href="https://github.com/marcusvinicius-io/AgentStack">AgentStack</a></sub></p>
</div>
