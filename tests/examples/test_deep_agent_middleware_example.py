import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_example_08_prints_compaction_and_offload_evidence():
    env = {**os.environ, "PYTHONPATH": f"{ROOT / 'src'}:{ROOT}", "LOOM_REAL_MODEL": "0"}
    proc = subprocess.run(
        [sys.executable, str(ROOT / "examples" / "08_deep_agent_middleware.py")],
        check=False, capture_output=True, text=True, env=env, timeout=60,
    )
    assert proc.returncode == 0, proc.stderr
    assert "compression_before" in proc.stdout
    assert "compression_after" in proc.stdout
    assert "protected_retained True" in proc.stdout
    assert "offload_readback_equal True" in proc.stdout
