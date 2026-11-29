#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pytest>=8"]
# ///
"""Run the test suite in an environment uv builds on demand.

Usage: uv run plugins/mobile-optimizer/tests/run_tests.py [pytest arguments]
"""

import sys
from pathlib import Path

import pytest

sys.exit(pytest.main([str(Path(__file__).resolve().parent), "-q", *sys.argv[1:]]))
