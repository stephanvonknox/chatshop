import os
import sys

# Ensure repo root is on sys.path so `from backend.app import app` works
# even when pytest chooses a different rootdir/cwd.
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)
