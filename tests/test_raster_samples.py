#!/usr/bin/env python3
"""Every ```python recipe in a published AGENTS.md or README.md must run and print.

The raster collections (COGs) cannot be queried with DuckDB, so their documented
recipes are Python and rasterio rather than SQL, and `test_queries.py`, which
only runs ```sql fences, never sees them. This gate is the same contract for
them: a recipe that does not run is worse than no recipe.

The recipes read the public URLs under public_base. Before the data is
uploaded, or whenever MARITIME_QUERY_REMOTE is not set, the public prefix is
rewritten to the local staging tree (data_dir), so the same text is tested
before and after publishing.

Mark a fence that should not be run with an HTML comment on the line before it:
<!-- no-test -->.

Each fence runs in its own interpreter, with PROJ pointed at rasterio's own
database (marcommon.rasterio_env), because a conda GDAL install exports a
PROJ_DATA that the rasterio wheel's newer PROJ refuses to open.

Run: python3 tests/test_raster_samples.py
"""
from __future__ import annotations

import importlib.util
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from marcommon import rasterio_env  # noqa: E402
from publish import load_config  # noqa: E402

config = load_config()
BASE = ROOT / config["publish_dir"]
PUBLIC = config["public_base"].rstrip("/")
DATA = (ROOT / config.get("data_dir", "staging/publish")).resolve()

FENCE = re.compile(r"(<!--\s*(no-test)\s*-->\s*\n)?```python\n(.*?)```", re.S)

remote = os.environ.get("MARITIME_QUERY_REMOTE") == "1"
if os.environ.get("CI_LIGHT") == "1" and not remote:
    print("skip: CI_LIGHT is set and MARITIME_QUERY_REMOTE is not; no rasters to sample")
    raise SystemExit(0)

if importlib.util.find_spec("rasterio") is None:
    print("error  rasterio is not installed: pip install rasterio")
    raise SystemExit(1)

errors: list[str] = []
ran = 0
env = rasterio_env()
for doc in sorted(BASE.rglob("*.md")):
    text = doc.read_text()
    for match in FENCE.finditer(text):
        if match.group(2) == "no-test":
            continue
        code = match.group(3)
        if not remote:
            code = code.replace(PUBLIC, DATA.as_posix())
        missing = [p for p in re.findall(r'"(' + re.escape(DATA.as_posix()) + r'[^"]*)"', code)
                   if not Path(p).exists()]
        if missing:
            print(f"skip: {doc.relative_to(ROOT)}: not built yet ({Path(missing[0]).name})")
            continue
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as fh:
            fh.write(code)
            script = fh.name
        try:
            proc = subprocess.run([sys.executable, script], capture_output=True, text=True,
                                  env=env, timeout=900)
            ran += 1
            if proc.returncode != 0:
                errors.append(f"{doc.relative_to(ROOT)}: recipe failed:\n"
                              f"{proc.stderr.strip()[-1500:]}\n--- recipe ---\n{code.strip()[:400]}")
            elif not proc.stdout.strip():
                errors.append(f"{doc.relative_to(ROOT)}: recipe printed nothing:\n"
                              f"{code.strip()[:400]}")
        except subprocess.TimeoutExpired:
            errors.append(f"{doc.relative_to(ROOT)}: recipe timed out:\n{code.strip()[:400]}")
        finally:
            os.unlink(script)

if errors:
    print("\n\n".join(f"error  {e}" for e in errors))
    raise SystemExit(1)
print(f"OK: {ran} documented Python recipe{'' if ran == 1 else 's'} ran and printed output "
      f"({'live bucket' if remote else 'local staging'})")
