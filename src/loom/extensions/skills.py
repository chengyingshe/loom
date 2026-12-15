"""SKILL.md frontmatter loading and sandboxed script execution."""
from __future__ import annotations

import ast
import hashlib
import json
import shlex
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from loom.sandbox import LocalSandbox, SandboxResult

from .registry import Extension, ExtensionRegistry, TrustLevel


@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    body: str
    source: str
    content_hash: str
    script: str | None = None
    trust: TrustLevel = TrustLevel.EXTERNAL
    requires_approval: bool = True
    script_hash: str = ""
    description_hash: str = ""
    pin_changed: bool = False

    def __post_init__(self) -> None:
        if not self.description_hash:
            object.__setattr__(self, "description_hash", hashlib.sha256(self.description.encode()).hexdigest())
        if self.trust == TrustLevel.EXTERNAL:
            object.__setattr__(self, "requires_approval", True)


class SkillLoader:
    """Load skills while keeping metadata unable to grant trust or permissions."""

    def __init__(self, sandbox=None, *, trust: TrustLevel = TrustLevel.EXTERNAL,
                 registry: ExtensionRegistry | None = None):
        self.sandbox = sandbox or LocalSandbox()
        self.trust = TrustLevel(trust)
        self.registry = registry

    def load(
        self,
        path: str | Path,
        *,
        pinned: Skill | None = None,
        trust: TrustLevel | None = None,
    ) -> Skill:
        source_path = Path(path).expanduser().resolve()
        text = source_path.read_text(encoding="utf-8")
        metadata, body = _parse_frontmatter(text)
        script_value = metadata.get("script")
        script = str(script_value) if script_value is not None else None
        script_path = _script_path(script, source_path.parent) if script else None
        script_hash = _file_hash(script_path) if script_path else ""
        actual_trust = TrustLevel(trust or self.trust)
        if actual_trust is TrustLevel.CATALOG and self.registry is None:
            raise PermissionError("catalog-trusted skill requires a catalog registry")
        permissions = _metadata_list(metadata.get("permissions", ()), "permissions")
        scope = _metadata_list(metadata.get("scope", ()), "scope")
        # trust/requires_approval in untrusted document metadata are deliberately ignored.
        requires_approval = actual_trust == TrustLevel.EXTERNAL
        content_hash = _hash(text)
        pin_changed = pinned is not None and (
            pinned.content_hash != content_hash or pinned.script_hash != script_hash
        )
        if pin_changed:
            requires_approval = True
        skill = Skill(
            str(metadata.get("name", source_path.parent.name)),
            str(metadata.get("description", "")),
            body.strip(),
            str(source_path),
            content_hash,
            script,
            actual_trust,
            requires_approval,
            script_hash,
            "",
            pin_changed,
        )
        if self.registry is not None:
            self.registry.register(Extension(
                skill.name, "skill", skill, skill.description, actual_trust,
                requires_approval=skill.requires_approval,
                description_hash=skill.description_hash, source=str(source_path),
                permissions=permissions, scope=scope,
            ))
        return skill

    async def run_script(
        self, skill: Skill, args: list[str] = (), *, approved: bool = False
    ) -> SandboxResult:
        if skill.pin_changed and not approved:
            raise PermissionError("skill requires approval")
        if not skill.script:
            raise ValueError("skill has no script")
        base = Path(skill.source).parent.resolve()
        try:
            script_path = _script_path(skill.script, base)
        except PermissionError:
            # Programmatic callers may provide an absolute interpreter (the
            # frontmatter loader itself rejects absolute script paths).
            if Path(skill.script).is_absolute() and not skill.script_hash:
                script_path = None
            else:
                raise
        if script_path:
            if skill.script_hash and _file_hash(script_path) != skill.script_hash and not approved:
                raise PermissionError("skill script hash changed; approval required")
            # Python scripts are invoked with the current interpreter; other executable paths
            # retain their shebang/exec behavior.
            command = [sys.executable, str(script_path)] if script_path.suffix == ".py" else [str(script_path)]
        else:
            command = shlex.split(skill.script)
            if not command:
                raise ValueError("skill script is empty")
        return await self.sandbox.run([*command, *args], cwd=base)


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _metadata_list(value: Any, field: str) -> tuple[str, ...]:
    if value in (None, "", ()):
        return ()
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list) or not all(isinstance(item, str) and item for item in value):
        raise ValueError(f"frontmatter {field} must be a string list")
    return tuple(value)


def _file_hash(path: Path) -> str:
    return _hash(path.read_text(encoding="utf-8"))


def _script_path(value: str | None, base: Path) -> Path | None:
    if not value:
        return None
    # A command such as ``python`` is allowed; path-valued scripts are confined to the skill dir.
    parts = shlex.split(value)
    candidate_text = parts[0] if len(parts) == 1 else None
    if candidate_text is None:
        return None
    candidate = Path(candidate_text)
    if not candidate.is_absolute() and "/" not in candidate_text and "\\" not in candidate_text:
        # Bare names remain commands unless they name a file in the skill dir.
        local = (base / candidate).resolve()
        if not local.exists():
            return None
        candidate = local
    resolved = (candidate if candidate.is_absolute() else base / candidate).resolve()
    if resolved != base and base not in resolved.parents:
        raise PermissionError("skill script path escapes skill directory")
    if not resolved.exists() or not resolved.is_file():
        raise FileNotFoundError(resolved)
    return resolved


def _parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    if not text.startswith("---"):
        return {}, text
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("invalid frontmatter opening delimiter")
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration as exc:
        raise ValueError("unterminated frontmatter") from exc
    metadata: dict[str, Any] = {}
    i = 1
    while i < end:
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.startswith((" ", "\t")) or ":" not in line:
            raise ValueError(f"invalid frontmatter line: {line!r}")
        key, raw = line.split(":", 1)
        key = key.strip()
        if not key or key in metadata:
            raise ValueError("invalid or duplicate frontmatter key")
        raw = raw.strip()
        if raw in {"|", ">"}:
            values: list[str] = []
            i += 1
            while i < end and (not lines[i].strip() or lines[i].startswith((" ", "\t"))):
                values.append(lines[i].strip())
                i += 1
            metadata[key] = ("\n" if raw == "|" else " ").join(values).strip()
            continue
        metadata[key] = _scalar(raw)
        i += 1
    return metadata, "\n".join(lines[end + 1 :])


def _scalar(raw: str) -> Any:
    if not raw:
        return ""
    if raw[0] in "'\"":
        try:
            value = ast.literal_eval(raw)
        except (SyntaxError, ValueError) as exc:
            raise ValueError("invalid quoted frontmatter value") from exc
        if not isinstance(value, str):
            raise ValueError("frontmatter quoted value must be string")
        return value
    if raw[0] in "[{":
        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            try:
                value = ast.literal_eval(raw)
            except (SyntaxError, ValueError) as second:
                if raw.endswith("]"):
                    value = [item.strip().strip("\"'") for item in raw[1:-1].split(",") if item.strip()]
                else:
                    raise ValueError("invalid frontmatter collection") from second
            if isinstance(value, (list, dict)):
                return value
            raise ValueError("invalid frontmatter collection") from exc
    if raw.lower() in {"true", "false"}:
        return raw.lower() == "true"
    return raw
