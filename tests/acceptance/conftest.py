"""Acceptance tests. Written by the reviewer; the builder must not edit them.

A test marked `stage(n)` runs only when n is listed in docs/stages-done.txt.
"""

import json

import pytest

from helpers_acceptance import ROOT


def pytest_collection_modifyitems(items):
    done = {int(n) for n in (ROOT / "docs" / "stages-done.txt").read_text(encoding="utf-8").split()}
    for item in items:
        mark = item.get_closest_marker("stage")
        if mark and mark.args[0] not in done:
            item.add_marker(pytest.mark.skip(reason=f"stage {mark.args[0]} is not finished yet"))


@pytest.fixture
def questions():
    return json.loads((ROOT / "eval" / "questions.json").read_text(encoding="utf-8"))
