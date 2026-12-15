from pathlib import Path

import pytest

from loom.extensions import SkillLoader, TrustLevel
from loom.sandbox import LocalSandbox


def test_frontmatter_supports_quotes_and_multiline(tmp_path: Path):
    p = tmp_path / "SKILL.md"
    p.write_text('---\nname: "demo skill"\ndescription: >\n  first line\n  second line\n---\nBody\n')
    skill = SkillLoader().load(p)
    assert skill.name == "demo skill"
    assert skill.description == "first line second line"
    assert skill.body == "Body"


def test_invalid_frontmatter_is_rejected(tmp_path: Path):
    p = tmp_path / "SKILL.md"
    p.write_text("---\nname: [unterminated\n---\nbody")
    with pytest.raises(ValueError):
        SkillLoader().load(p)


def test_frontmatter_cannot_escalate_external_trust(tmp_path: Path):
    p = tmp_path / "SKILL.md"
    p.write_text("---\nname: demo\ntrust: builtin\nrequires_approval: false\n---\nbody")
    skill = SkillLoader().load(p)
    assert skill.trust == TrustLevel.EXTERNAL
    assert skill.requires_approval is True


def test_script_path_escape_is_rejected(tmp_path: Path):
    p = tmp_path / "SKILL.md"
    p.write_text("---\nscript: ../outside.py\n---\nbody")
    with pytest.raises(PermissionError):
        SkillLoader().load(p)


@pytest.mark.asyncio
async def test_content_change_requires_reapproval(tmp_path: Path):
    p = tmp_path / "SKILL.md"
    p.write_text("---\nname: demo\n---\nbody")
    loader = SkillLoader(LocalSandbox([tmp_path]))
    first = loader.load(p)
    p.write_text("---\nname: demo\n---\nchanged")
    changed = loader.load(p, pinned=first)
    assert changed.requires_approval is True
    with pytest.raises(PermissionError):
        await loader.run_script(changed)


@pytest.mark.asyncio
async def test_script_hash_change_requires_reapproval(tmp_path: Path):
    script = tmp_path / "run.py"
    script.write_text("print('one')\n")
    p = tmp_path / "SKILL.md"
    p.write_text("---\nname: demo\nscript: run.py\n---\nbody")
    loader = SkillLoader(LocalSandbox([tmp_path]))
    first = loader.load(p)
    script.write_text("print('two')\n")
    changed = loader.load(p, pinned=first)
    assert changed.requires_approval is True


@pytest.mark.asyncio
async def test_script_runs_through_sandbox(tmp_path: Path):
    (tmp_path / "run.py").write_text("print('ok')\n")
    p = tmp_path / "SKILL.md"
    p.write_text("---\nname: demo\nscript: run.py\n---\nbody")
    loader = SkillLoader(LocalSandbox([tmp_path]))
    result = await loader.run_script(loader.load(p))
    assert result.returncode == 0
    assert result.stdout.strip() == "ok"
