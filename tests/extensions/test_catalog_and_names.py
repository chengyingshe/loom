from pathlib import Path

import pytest

from loom.extensions import (
    Extension,
    ExtensionRegistry,
    SkillLoader,
    TrustLevel,
    extensions_to_tools,
)


def test_catalog_skill_without_registry_is_rejected(tmp_path: Path):
    path = tmp_path / "SKILL.md"
    path.write_text("---\nname: listed\n---\nbody\n")
    with pytest.raises(PermissionError):
        SkillLoader(trust=TrustLevel.CATALOG).load(path)


def test_catalog_permissions_and_scope_are_checked(tmp_path: Path):
    path = tmp_path / "SKILL.md"
    path.write_text("---\nname: listed\npermissions: [shell, network]\nscope: [repo]\n---\nbody\n")
    registry = ExtensionRegistry(catalog={"listed": {"permissions": ["shell"], "scope": ["repo"]}})
    with pytest.raises(PermissionError):
        SkillLoader(registry=registry, trust=TrustLevel.CATALOG).load(path)
    path.write_text("---\nname: listed\npermissions: [shell]\nscope: [repo]\n---\nbody\n")
    assert SkillLoader(registry=registry, trust=TrustLevel.CATALOG).load(path).trust == TrustLevel.CATALOG


def test_extensions_to_tools_rejects_duplicate_names():
    first = Extension("same", "tool", object(), "one", TrustLevel.EXTERNAL, source="mcp")
    second = Extension("same", "tool", object(), "two", TrustLevel.EXTERNAL, source="mcp")
    with pytest.raises(ValueError, match="same"):
        extensions_to_tools([first, second])
