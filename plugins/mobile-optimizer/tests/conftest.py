"""Shared fixtures: every test writes its reports to a temporary home."""

import pytest

from mobopt import runlog


@pytest.fixture(autouse=True)
def optimizer_home(tmp_path, monkeypatch):
    home = tmp_path / "optimizer-home"
    monkeypatch.setenv(runlog.HOME_VARIABLE, str(home))
    runlog.run_directory.cache_clear()
    yield home
    runlog.run_directory.cache_clear()
