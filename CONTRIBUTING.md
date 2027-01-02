# Contributing to SmartBot

Contributions are welcome — especially bug fixes, regression tests, language adapters for `smartbot impact`, and new verification rules.

## Philosophy

1. **Zero runtime dependencies.** SmartBot must run on stock Python 3.9+ without `pip install` bloat.
2. **Test every fix.** A bug fix should include a failing regression test that passes after your change.
3. **Keep diffs surgical.** One issue = one focused pull request.
4. **Never log or persist secrets.** All sanitizers and file filters must fail closed.

## Local Setup

```bash
git clone https://github.com/marcusvinicius-io/SmartBot.git
cd SmartBot
python3 -m unittest discover -s tests -v
```

## Good First Contributions

- Add Go or Rust call-site scanning to `smartbot/impact.py`
- Add Markdown report export (`--format md`) to `smartbot verify`
- Add a Claude Code / Codex hook script that automatically runs `smartbot lessons search` on session start
- Add `smartbot snapshot prune --keep N` retention management
