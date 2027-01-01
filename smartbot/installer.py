"""Install SmartBot Agent Skills into Claude Code, Codex, or custom directories."""

from __future__ import annotations

from pathlib import Path
import shutil

SKILLS_SRC = Path(__file__).resolve().parent / "skills_data"

TARGET_DIRS = {
    "claude": Path.home() / ".claude" / "skills",
    "codex": Path.home() / ".codex" / "skills",
    "agents": Path.home() / ".agents" / "skills",
}


def available_skills() -> list[str]:
    if not SKILLS_SRC.is_dir():
        return []
    return sorted(p.name for p in SKILLS_SRC.iterdir() if (p / "SKILL.md").is_file())


def install_skills(target: str = "claude", custom_dir: Path | None = None, overwrite: bool = False) -> dict[str, list[str]]:
    """Copy bundled SmartBot SKILL.md folders into the chosen agent skill directory."""
    if custom_dir is not None:
        destinations = [custom_dir]
    elif target == "all":
        destinations = list(TARGET_DIRS.values())
    elif target in TARGET_DIRS:
        destinations = [TARGET_DIRS[target]]
    else:
        raise ValueError(f"unknown target '{target}'; choose claude, codex, agents, or all")

    installed: list[str] = []
    skipped: list[str] = []
    for dest_root in destinations:
        dest_root.mkdir(parents=True, exist_ok=True)
        for skill_name in available_skills():
            src_dir = SKILLS_SRC / skill_name
            dst_dir = dest_root / skill_name
            if dst_dir.exists():
                if not overwrite:
                    skipped.append(str(dst_dir))
                    continue
                shutil.rmtree(dst_dir)
            shutil.copytree(src_dir, dst_dir)
            installed.append(str(dst_dir))
    return {"installed": installed, "skipped": skipped}
