"""KeyCombo: dropdown with technical keys (.claude/rules/dropdown-keys.md)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
tk = pytest.importorskip("tkinter")
from aaaa_common import i18n  # noqa: E402
from aaaa_common.ui_common import KeyCombo  # noqa: E402


@pytest.fixture(scope="module")
def root():
    try:
        r = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    yield r
    r.destroy()


def test_keys_independent_of_language(root):
    old = i18n.LANG
    try:
        for lang in ("de", "en"):
            i18n.set_language(lang)
            cb = KeyCombo(root, [("Geminiden", "Geminiden"), ("Perseiden", "Perseiden")], "Geminiden")
            assert cb.key() == "Geminiden"
            assert cb.get() == ("Geminids" if lang == "en" else "Geminiden")
            assert cb.set_key("Perseiden") and cb.key() == "Perseiden"
    finally:
        i18n.set_language(old)


def test_unknown_key_and_action_list(root):
    cb = KeyCombo(root, [(16, "16 Bit"), (32, "32 Bit (Float)")], 16)
    assert cb.key() == 16
    assert not cb.set_key(8) and cb.key() is None and cb.key(16) == 16 and cb.get() == ""
    act = KeyCombo(root, [("meteor", "Meteor"), ("satellit", "Satellit")])
    assert act.key() is None and act.get() == ""
    act.set_items([("a", "A")], "a")
    assert act.keys == ["a"] and act.key() == "a"
