"""Repo-root conftest.

Ensures the workspace root (the directory containing this file) is on
``sys.path`` regardless of how pytest is invoked:

- ``pytest`` from anywhere
- ``python -m pytest`` from anywhere
- IDE test runners that set their own ``rootdir``

This is a belt-and-suspenders companion to ``pytest.ini``'s ``pythonpath``
so that ``from superapp.app import app`` always works, even if pytest's
own path resolution misses the rootdir (which can happen when pytest is
invoked from a sub-directory of the workspace).
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
