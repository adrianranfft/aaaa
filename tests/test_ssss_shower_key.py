"""Shower key vs. translated shower name in the SSSS window (change ssss-workflow-steps)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
pytest.importorskip("tkinter")
from aaaa_common import i18n  # noqa: E402
from ssss import meteors as M  # noqa: E402
from ssss.app_ssss import shower_key  # noqa: E402


@pytest.mark.parametrize("lang", ["de", "en"])
def test_shower_key_from_shown_and_stored_names(lang):
    old = i18n.LANG
    i18n.set_language(lang)
    try:
        for k in M.SHOWERS:
            assert shower_key(k) == k
            assert shower_key(i18n._(k)) == k                      # name shown in the list
            assert shower_key(i18n.EN.get(k, k)) == k              # stored by an English session
        assert shower_key("Geminids") == "Geminiden"
        assert shower_key("unbekannt") == "unbekannt"
    finally:
        i18n.set_language(old)


def test_shown_names_are_unique():
    names = [i18n.EN.get(k, k) for k in M.SHOWERS]
    assert len(set(names)) == len(names)
