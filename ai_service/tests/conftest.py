"""Engineering stack tests."""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# The CAD kernel suite imports the repository-level ``cad_kernel`` package.
_repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _repo_root not in sys.path:
    sys.path.insert(0, _repo_root)
