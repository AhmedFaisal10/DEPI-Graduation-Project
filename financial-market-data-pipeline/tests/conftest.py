"""
conftest.py - Pytest shared fixtures
--------------------------------------
Fixtures defined here are available to all test files automatically.
"""

import pytest
import sys
from pathlib import Path

# Ensure project root is on path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
