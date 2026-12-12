import asyncio
from pathlib import Path
import pytest
from loom.extensions import Extension, ExtensionRegistry, TrustLevel
from loom.sandbox import LocalSandbox, SandboxLimits


def test_external_requires_approval_and_description_pin():
    ext = Extension("x", "tool", object(), "hello")
    assert ext.requires_approval and ext.untrusted_output
    assert ext.verify_description("hello")
    assert not ext.verify_description("changed")


def test_catalog_can_only_tighten_permissions():
    registry = ExtensionRegistry(catalog={"x": {"permissions": ["read"], "scope": ["repo"]}})
    registry.register(Extension("x", "tool", object(), trust=TrustLevel.CATALOG, permissions=("read",), scope=("repo",)))
    with pytest.raises(PermissionError):
        registry.register(Extension("x", "tool", object(), trust=TrustLevel.CATALOG, permissions=("write",)))

@pytest.mark.asyncio
async def test_local_sandbox_timeout_and_path_allowlist(tmp_path: Path):
    sandbox = LocalSandbox([tmp_path], SandboxLimits(timeout=.01))
    result = await sandbox.run(["python", "-c", "import time; time.sleep(1)"], cwd=tmp_path)
    assert result.timed_out
    with pytest.raises(PermissionError):
        await sandbox.run(["python", "-c", "print(1)"], cwd=tmp_path.parent)
