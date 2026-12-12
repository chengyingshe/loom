"""SKILL.md frontmatter loading and sandboxed script execution."""
from __future__ import annotations
from dataclasses import dataclass
import hashlib, re
from pathlib import Path
from typing import Any
from loom.sandbox import LocalSandbox, SandboxResult

@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    body: str
    source: str
    content_hash: str
    script: str | None = None

class SkillLoader:
    def __init__(self, sandbox=None): self.sandbox = sandbox or LocalSandbox()
    def load(self, path: str | Path) -> Skill:
        path = Path(path); text = path.read_text()
        metadata, body = {}, text
        if text.startswith("---"):
            _, front, body = text.split("---", 2)
            for line in front.strip().splitlines():
                if ":" in line:
                    key, value = line.split(":", 1); metadata[key.strip()] = value.strip().strip('"\'')
        script = metadata.get("script")
        return Skill(metadata.get("name", path.parent.name), metadata.get("description", ""), body.strip(),
                     str(path), hashlib.sha256(text.encode()).hexdigest(), script)
    async def run_script(self, skill: Skill, args: list[str] = ()) -> SandboxResult:
        if not skill.script: raise ValueError("skill has no script")
        return await self.sandbox.run([skill.script, *args], cwd=Path(skill.source).parent)
