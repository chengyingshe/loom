"""Studio import/export round-trip demonstration (no network or API keys)."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

from loom.studio import import_source
from loom.workflow import spec_hash

try:
    from examples.model_config import print_no_model_mode
except ModuleNotFoundError:
    from model_config import print_no_model_mode

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE3 = ROOT / "examples" / "03_research_workflow.py"


def main() -> int:
    """Studio has no LLM; subprocesses are forced to deterministic mode."""
    print_no_model_mode("Studio demo, no LLM")
    imported, _ = import_source(EXAMPLE3.read_text(encoding="utf-8"), name="research_report")
    if len(imported.edges) < 2:
        raise RuntimeError("Example3 did not produce enough edges to edit")
    # A Studio edit: reroute the second edge to the first node.
    imported.edges[1].target = imported.edges[0].source
    before_hash = spec_hash(imported)

    with tempfile.TemporaryDirectory(prefix="loom-studio-") as directory:
        exported = Path(directory) / "exported_workflow.py"
        exported.write_text(imported.to_source(), encoding="utf-8")
        env = {**os.environ, "LOOM_REAL_MODEL": "0", "PYTHONPATH": str(ROOT / "src")}
        subprocess.run([sys.executable, str(exported)], check=True, env=env)
        restored, _ = import_source(exported.read_text(encoding="utf-8"))

    after_hash = spec_hash(restored)
    print(f"spec_hash: {before_hash}")
    print(f"roundtrip_hash_matches: {before_hash == after_hash}")
    return 0 if before_hash == after_hash else 1


if __name__ == "__main__":
    raise SystemExit(main())
