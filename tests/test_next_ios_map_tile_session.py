# SPDX-License-Identifier: 0BSD
import json
from pathlib import Path
import shutil
import subprocess


def test_actual_map_script_keeps_only_own_tile_session():
    node = shutil.which("node")
    assert node, "The native script regression requires Node"
    script = Path(__file__).parents[1] / "ios/NextRuntimeProbe/test-map-tile-access.cjs"
    result = subprocess.run([node, str(script)], check=True, text=True, capture_output=True, timeout=30)
    assert json.loads(result.stdout) == {"ok": True, "passed_cases": 15, "network_used": False}
